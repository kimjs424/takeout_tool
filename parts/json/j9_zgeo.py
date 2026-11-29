# [parts/json/j9_zgeo.py] ⏱ 9시간 어긋남: 사진이 국내인지 해외인지 확인 → 국내는 낮인 쪽을 자동 결정, 해외만 사람이 선택
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
#
# 위치를 아는 방법 (믿을 만한 순서)
#   ① 사진 자신의 GPS: 구글 json 의 geoDataExif/geoData, 없으면 사진 파일 안 EXIF GPS
#   ② GPS 가 없으면 '같은 날짜'의 다른 사진 GPS: 그날 위치를 아는 사진이 모두 국내면 국내, 모두 해외면 해외, 섞이면 사람이 판단
# 판정 규칙
#   · 해외(또는 국내·해외가 섞임) → 무조건 '직접 확인 필요'
#   · 국내 → json 시각과 수정일 중 '낮'(그 달 일출 30분 뒤 ~ 일몰 30분 전)인 쪽이 딱 하나면 그쪽을 추천(= [추천대로 처리]로 결정됨)
#             둘 다 낮이거나 둘 다 낮이 아니면 기존 점수 판정, 사진이 밤 사진으로 보이면 점수 판정
#   · 위치를 모르면 기존 판정 그대로
# 폴더 연도로 이미 가려진 경우(연도가 한쪽만 맞음)는 국내에서도 그 판정을 먼저 따릅니다.
GAP9_GEO_FILE = BASE / "takeout_date_geo.json"      # 위치 확인 결과 {경로: [위도, 경도] | 0(GPS 없음)}
KR_BOX = (33.0, 38.7, 124.5, 131.95)                # 위도 최소·최대, 경도 최소·최대 (대한민국 근처, 울릉·독도·제주 포함)
_G9G = dict(geo=None, idx=None, sig=None)


def g9_geo():
    if _G9G["geo"] is None:
        _G9G["geo"] = _g9_load(GAP9_GEO_FILE)
    return _G9G["geo"]


def _in_kr(lat, lon):
    if not (KR_BOX[0] <= lat <= KR_BOX[1] and KR_BOX[2] <= lon <= KR_BOX[3]):
        return False
    return not (lat < 34.8 and lon > 129.1)          # 쓰시마·후쿠오카 쪽은 해외


def _json_geo(jp):
    try:
        d = json.loads(Path(jp).read_text(encoding="utf-8"))
    except Exception:
        return None
    for k in ("geoDataExif", "geoData"):
        g = d.get(k) or {}
        try:
            la, lo = float(g.get("latitude", 0)), float(g.get("longitude", 0))
        except (TypeError, ValueError):
            continue
        if (la or lo) and -90 <= la <= 90 and -180 <= lo <= 180:
            return [la, lo]
    return None


def _exif_geo(p):
    ext = os.path.splitext(p)[1].lower()
    if Image is None or not (ext in EXIF_EXT or (ext in HEIC_EXT and HEIF_OK)):
        return None
    try:
        with Image.open(p) as im:
            g = im.getexif().get_ifd(0x8825)
        if not g or 2 not in g or 4 not in g:
            return None
        dms = lambda v: float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
        la, lo = dms(g[2]), dms(g[4])
        if str(g.get(1, "N")).upper().startswith("S"):
            la = -la
        if str(g.get(3, "E")).upper().startswith("W"):
            lo = -lo
        return [la, lo] if (la or lo) else None
    except Exception:
        return None


def _geo_read(r, with_exif):
    """사진 한 장의 위치 읽기: [위도, 경도] 또는 0"""
    g = _json_geo(r["jp"]) if r.get("jp") else None
    if not g and with_exif:
        g = _exif_geo(r["p"])
    return g or 0


def _geo_index():
    """날짜 → [국내 사진 수, 해외 사진 수]  (GPS 를 아는 사진만, 이 폴더 확인 결과 기준)"""
    geo = g9_geo()
    sig = (id(DATE["rows"]), len(DATE["rows"]), len(geo))
    if _G9G["sig"] == sig and _G9G["idx"] is not None:
        return _G9G["idx"]
    idx = defaultdict(lambda: [0, 0])
    for r in DATE["rows"]:
        g = geo.get(r["p"])
        if not g:
            continue
        k = 0 if _in_kr(g[0], g[1]) else 1
        days = set()
        if r["t"] is not None:
            days.add(datetime.fromtimestamp(r["t"]).date())
        if r["m"] is not None and _g9(r):
            days.add(datetime.fromtimestamp(r["m"]).date())
        for dd in days:
            idx[dd][k] += 1
    _G9G["idx"], _G9G["sig"] = idx, sig
    return idx


def g9_loc(r):
    """dict(kind='kr'|'abroad'|'mixed', why=글자) 또는 None(모름)"""
    g = g9_geo().get(r["p"])
    if g:
        return dict(kind="kr" if _in_kr(g[0], g[1]) else "abroad", why="사진 GPS")
    idx = _geo_index()
    kr = ab = 0
    for dd in {datetime.fromtimestamp(x).date() for x in (r["t"], r["m"]) if x is not None}:
        a = idx.get(dd)
        if a:
            kr, ab = kr + a[0], ab + a[1]
    if kr and not ab:
        return dict(kind="kr", why=f"같은 날 사진 {kr}장이 국내(GPS)")
    if ab and not kr:
        return dict(kind="abroad", why=f"같은 날 사진 {ab}장이 해외(GPS)")
    if kr and ab:
        return dict(kind="mixed", why=f"같은 날 국내 {kr}장·해외 {ab}장이 섞여 있음")
    return None


_g9_judge_base = g9_judge


def g9_judge(r, q0=22, q1=7):
    j = _g9_judge_base(r, q0, q1)
    loc = g9_loc(r)
    j["geo"] = loc
    if not loc:
        return j
    if loc["kind"] == "abroad":
        j["pick"], j["rule"] = "human", "해외 사진 → 사람이 선택"
        return j
    if loc["kind"] == "mixed":
        j["pick"], j["rule"] = "human", "같은 날 국내·해외 사진이 섞여 있어 사람이 선택"
        return j
    # ---- 국내
    if str(j["rule"]).startswith("폴더(") and j["pick"] in ("json", "file", "human"):
        return j                                     # 폴더 연도로 이미 가려진 경우는 그 판정 우선
    dj, df = _phase(r["t"]) == "낮", _phase(r["m"]) == "낮"
    fmt = lambda ts: datetime.fromtimestamp(ts).strftime("%H:%M")
    if j["img"] == "밤":
        j["rule"] = "국내 · 사진이 밤 사진 같아 점수로 판단 (" + j["rule"] + ")"
    elif dj != df:
        j["pick"] = "json" if dj else "file"
        j["rule"] = ("국내 · 낮인 쪽 결정: json " + fmt(r["t"])) if dj else ("국내 · 낮인 쪽 결정: 수정일 " + fmt(r["m"]))
    else:
        j["rule"] = "국내 · json·수정일이 둘 다 " + ("낮" if dj else "낮이 아님") + " → " + j["rule"]
    return j


_g_date_gap9_base = g_date_gap9


def g_date_gap9(qs):
    d = _g_date_gap9_base(qs)
    geo = g9_geo()
    c = dict(kr=0, abroad=0, unk=0, checked=0)
    for r in g9_rows():
        if r["p"] in geo:
            c["checked"] += 1
        loc = g9_loc(r)
        c["unk" if not loc else ("kr" if loc["kind"] == "kr" else "abroad")] += 1       # 섞임은 해외 쪽(직접 확인 필요)으로 셈
    d["geo"] = c
    return d


# ------------------------------------------------------------ 사진 분석 + 위치 확인 (백그라운드)
def p_date_gap9_scan(body):
    g9r = g9_rows()
    tod, geo = g9_tod(), g9_geo()
    a = [r for r in g9r if r["p"] not in tod]
    b = [r for r in g9r if r["p"] not in geo]
    bset = {r["p"] for r in g9r}
    c = [r for r in DATE["rows"] if r.get("jp") and r["p"] not in geo and r["p"] not in bset]    # 같은 날 사진의 위치(주변 추정용)
    if not (a or b or c):
        return dict(ok=True, msg="이미 모두 분석했습니다.")
    if not job_begin("date-gap9", "사진 낮/밤·촬영 장소 확인 확인 중", total=len(a) + len(b) + len(c)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        done = 0
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                jobs = [(ex.submit(tod_analyze, r["p"]), "t", r["p"]) for r in a]
                jobs += [(ex.submit(_geo_read, r, True), "g", r["p"]) for r in b]
                jobs += [(ex.submit(_geo_read, r, False), "g", r["p"]) for r in c]
                fut = {f: (k, p) for f, k, p in jobs}
                for fu in concurrent.futures.as_completed(fut):
                    k, p = fut[fu]
                    try:
                        v = fu.result()
                    except Exception:
                        v = ["모름", "분석 실패"] if k == "t" else 0
                    (tod if k == "t" else geo)[p] = v
                    done += 1
                    if done % 50 == 0 or done == len(fut):
                        job_set(done=done)
                    if done % 2000 == 0:
                        _g9_save(GAP9_TOD_FILE, tod)
                        _g9_save(GAP9_GEO_FILE, geo)
            _g9_save(GAP9_TOD_FILE, tod)
            _g9_save(GAP9_GEO_FILE, geo)
            _G9G["sig"] = None
            job_end(msg=f"사진 {len(a):,}장 낮/밤 분석 · 위치 {len(b) + len(c):,}장 확인 완료")
        except Exception as e:
            _g9_save(GAP9_TOD_FILE, tod)
            _g9_save(GAP9_GEO_FILE, geo)
            job_end(error=str(e))

    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True)
