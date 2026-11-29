# [parts/json/j6_gap9.py] 촬영 날짜(json)와 파일 날짜가 '정확히 9시간' 차이 나는 사진 — 어느 쪽이 맞는지 가려서 결정
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
#
# 구글 Takeout 은 시간대 정보가 없는 사진을 UTC 로 간주하는 경우가 있어, json 촬영시각과 파일 날짜가 9시간 어긋납니다.
# 어느 쪽이 맞는지는 사진마다 다르므로 ① 사진 속 하늘·불빛(낮/밤) ② 그 날짜의 일출·일몰 ③ 사람이 잘 찍지 않는 시간대
# 를 점수로 합쳐 추천하고, 애매하면 '직접 확인 필요'으로 남깁니다.
import concurrent.futures

GAP9_SEC = 9 * 3600
GAP9_SLACK = 120                      # 9시간에서 이 초 이내로 벗어나면 9시간 어긋남으로 봄
GAP9_FILE = BASE / "takeout_date_gap9.json"       # 결정한 결과 {경로: 'json'|'file'}
GAP9_TOD_FILE = BASE / "takeout_date_tod.json"    # 사진 분석 결과 {경로: [낮/밤/모름, 이유]}
GAP9_FIX_FILE = BASE / "takeout_date_jsonfix.json"  # json 촬영시각을 고친 기록 {사진경로: {jp, bak, old, new}}
GAP9_BAK_DIR = BASE / "takeout_json_backup"       # 고치기 전 json 원본 복사본
GAP9_THRESH = 2.0                     # 두 후보의 점수 차이가 이 이상이어야 자동 추천
# 월별 대략의 일출·일몰(한국 중부 기준, 시각을 소수로)
SUN = {1: (7.6, 17.5), 2: (7.3, 18.0), 3: (6.7, 18.5), 4: (6.0, 19.0), 5: (5.4, 19.4), 6: (5.2, 19.8),
       7: (5.4, 19.7), 8: (5.8, 19.2), 9: (6.2, 18.6), 10: (6.6, 18.0), 11: (7.1, 17.4), 12: (7.5, 17.2)}
_G9 = dict(dec=None, tod=None, fix=None)
_G9_LOCK = threading.Lock()


def _g9_load(path):
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _g9_save(path, data):
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except Exception:
        pass


def g9_dec():
    if _G9["dec"] is None:
        _G9["dec"] = _g9_load(GAP9_FILE)
    return _G9["dec"]


def g9_tod():
    if _G9["tod"] is None:
        _G9["tod"] = _g9_load(GAP9_TOD_FILE)
    return _G9["tod"]


def g9_fix():
    if _G9["fix"] is None:
        _G9["fix"] = _g9_load(GAP9_FIX_FILE)
    return _G9["fix"]


def _fix_json(r):
    """사진의 구글 json 촬영시각(photoTakenTime)을 파일 날짜로 고침. 원본 json 은 백업 폴더에 복사. 성공하면 True"""
    jp = r.get("jp") or ""
    if not jp or not os.path.isfile(jp):
        return False
    new = int(round(r["m"]))
    d = json.loads(Path(jp).read_text(encoding="utf-8"))
    old = int(d["photoTakenTime"]["timestamp"])
    GAP9_BAK_DIR.mkdir(exist_ok=True)
    bak = GAP9_BAK_DIR / (uuid.uuid4().hex[:8] + "_" + os.path.basename(jp))
    shutil.copy2(jp, bak)
    d["photoTakenTime"]["timestamp"] = str(new)
    if "formatted" in d["photoTakenTime"]:
        d["photoTakenTime"]["formatted"] = datetime.utcfromtimestamp(new).strftime("%b %d, %Y, %I:%M:%S %p UTC").replace(" 0", " ")
    tmp = Path(jp + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(jp)
    g9_fix()[r["p"]] = dict(jp=jp, bak=str(bak), old=old, new=new)
    r["t"] = float(new)
    r["dm"] = abs(r["m"] - r["t"]) > DATE["tol"]
    r["dc"] = bool(r["c"] is not None and abs(r["c"] - r["t"]) > DATE["tol"])
    return True


def p_date_gap9_unfix(body):
    """고친 json 촬영시각을 모두 원래대로 (백업한 json 을 되돌려 놓음)"""
    fx = g9_fix()
    byp = {r["p"]: r for r in DATE["rows"]}
    ok = fail = 0
    for p, f in list(fx.items()):
        try:
            shutil.copy2(f["bak"], f["jp"])
            r = byp.get(p)
            if r:
                r["t"] = float(f["old"])
                r["dm"] = abs(r["m"] - r["t"]) > DATE["tol"]
                r["dc"] = bool(r["c"] is not None and abs(r["c"] - r["t"]) > DATE["tol"])
            del fx[p]
            ok += 1
        except Exception:
            fail += 1
    _g9_save(GAP9_FIX_FILE, fx)
    return dict(ok=True, restored=ok, failed=fail)


def _g9(r):
    """json 촬영시각과 파일 수정시각이 정확히 9시간 어긋남인 줄인가"""
    t, m = r.get("t"), r.get("m")
    return t is not None and m is not None and abs(abs(m - t) - GAP9_SEC) <= GAP9_SLACK


# ------------------------------------------------------------ 사진으로 낮/밤 가늠 (참고용)
def tod_analyze(p):
    """사진 한 장을 보고 ('낮'|'밤'|'모름', 이유). 하늘이 보이면 낮, 어둡고 불빛이 있으면 밤, 그 밖(실내 등)은 모름."""
    ext = os.path.splitext(p)[1].lower()
    if ext in _DVID:
        return ["모름", "영상은 판단하지 않음"]
    if Image is None or (ext in HEIC_EXT and not HEIF_OK):
        return ["모름", "사진을 열 수 없음"]
    try:
        im = Image.open(p)
        try:
            im.draft("RGB", (192, 192))
        except Exception:
            pass
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((96, 96))
        w, h = im.size
        px = list(im.getdata())
    except Exception:
        return ["모름", "사진을 열 수 없음"]
    if not px or h < 8:
        return ["모름", "사진이 너무 작음"]
    lum = [0.299 * r + 0.587 * g + 0.114 * b for r, g, b in px]
    mean = sum(lum) / len(lum)
    top_h = max(1, int(h * 0.45))
    top_n = top_h * w
    top = range(top_n)
    sky = sum(1 for i in top if px[i][2] > px[i][0] + 12 and px[i][2] >= px[i][1] - 5 and lum[i] > 110
              and max(px[i]) - min(px[i]) >= 25)
    dark = sum(1 for i in top if lum[i] < 55)
    lights = sum(1 for i in range(int(len(px) * 0.7)) if lum[i] > 215) / len(px)
    top_mean = sum(lum[i] for i in top) / top_n
    if sky / top_n >= 0.22 and mean > 80:
        return ["낮", f"하늘이 보임 (위쪽 {sky * 100 // top_n}%)"]
    if dark / top_n >= 0.75 and mean < 80:
        if 0.0015 <= lights <= 0.06:
            return ["밤", "어둡고 불빛이 보임"]
        if mean < 45:
            return ["밤", "전체가 매우 어두움"]
    if top_mean < 35 and mean < 60:
        return ["밤", "어두운 사진"]
    return ["모름", "실내이거나 하늘이 안 보여 판단 어려움"]


def _phase(ts):
    """그 날짜(월)의 일출·일몰 기준으로 '낮' | '밤' | '박명'(해뜨기·해지기 전후)"""
    d = datetime.fromtimestamp(ts)
    hh = d.hour + d.minute / 60
    rise, sset = SUN[d.month]
    if rise + 0.5 <= hh <= sset - 0.5:
        return "낮"
    if hh >= sset + 0.7 or hh <= rise - 0.7:
        return "밤"
    return "박명"


def _cand_score(ts, img, q0, q1):
    ph = _phase(ts)
    hh = datetime.fromtimestamp(ts).hour
    s = 0.0
    if img == "낮":
        s += 2 if ph == "낮" else (0 if ph == "박명" else -3)
    elif img == "밤":
        s += 2 if ph == "밤" else (0 if ph == "박명" else -3)
    quiet = (hh >= q0 or hh < q1) if q0 > q1 else (q0 <= hh < q1)
    if quiet:
        s -= 2
    elif 9 <= hh < 19:
        s += 1
    return s, ph, quiet


def g9_judge(r, q0=22, q1=7):
    """한 줄의 판정 → dict(pick='json'|'file'|'human', img, why, pj, pf)"""
    an = g9_tod().get(r["p"])
    img = an[0] if an else "모름"
    sj, pj, qj = _cand_score(r["t"], img, q0, q1)
    sf, pf, qf = _cand_score(r["m"], img, q0, q1)
    d = sj - sf
    pick = "json" if d >= GAP9_THRESH else ("file" if d <= -GAP9_THRESH else "human")
    rule = "사진·시간대 점수"
    fy = _fy(r)
    if fy:                                    # 1차: 폴더 연도 / 2차: 수정일 기준 (같은 날일 때만 시간대를 참고)
        okj, okf = _yr(r["t"]) == fy, _yr(r["m"]) == fy
        if okj and not okf:
            pick, rule = "json", f"폴더({fy}년)와 json 연도만 일치"
        elif okf and not okj:
            pick, rule = "file", f"폴더({fy}년)와 수정일 연도만 일치"
        elif not okj and not okf:
            pick, rule = "human", f"폴더({fy}년)와 둘 다 연도가 다름"
        elif datetime.fromtimestamp(r["t"]).date() != datetime.fromtimestamp(r["m"]).date():
            pick, rule = "file", "연도는 같고 날짜가 달라 수정일 기준"
        else:
            rule = "같은 날 → 시간대 참고"
    return dict(pick=pick, rule=rule, img=img, imgwhy=(an[1] if an else "아직 분석 안 함"), analyzed=bool(an),
                pj=pj + ("·잘 안 찍는 시간" if qj else ""), pf=pf + ("·잘 안 찍는 시간" if qf else ""))


def _q(qs):
    try:
        q0, q1 = int(qs.get("q0", ["22"])[0]), int(qs.get("q1", ["7"])[0])
    except (TypeError, ValueError):
        q0, q1 = 22, 7
    return max(0, min(24, q0)) % 24, max(0, min(24, q1)) % 24


def g9_rows():
    return [r for r in DATE["rows"] if _g9(r)]


def g_date_gap9(qs):
    q0, q1 = _q(qs)
    f, pg, n = qs.get("g", ["all"])[0], int(qs.get("p", ["0"])[0]), int(qs.get("n", ["40"])[0])
    dec = g9_dec()
    rows = g9_rows()
    cnt = dict(total=len(rows), json=0, file=0, human=0, done=0, analyzed=0)
    sel = []
    for r in rows:
        j = g9_judge(r, q0, q1)
        d = dec.get(r["p"])
        cnt["analyzed"] += 1 if j["analyzed"] else 0
        if d:
            cnt["done"] += 1
        else:
            cnt[j["pick"]] += 1
        key = "done" if d else j["pick"]
        if f == "all" or f == key:
            sel.append(dict(p=r["p"], t=r["t"], s=r["s"], m=r["m"], c=r["c"], dec=d, j=j, hasjson=bool(r.get("jp"))))
    return dict(rows=sel[pg * n:(pg + 1) * n], total=len(sel), counts=cnt, q0=q0, q1=q1, nfix=len(g9_fix()))


# ------------------------------------------------------------ 사진 분석(백그라운드)
def p_date_gap9_scan(body):
    rows = [r for r in g9_rows() if r["p"] not in g9_tod()]
    if not rows:
        return dict(ok=True, msg="이미 모두 분석했습니다.")
    if not job_begin("date-gap9", "사진이 낮인지 밤인지 보는 중", total=len(rows)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        tod = g9_tod()
        done = 0
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                futs = {ex.submit(tod_analyze, r["p"]): r["p"] for r in rows}
                for fu in concurrent.futures.as_completed(futs):
                    try:
                        tod[futs[fu]] = fu.result()
                    except Exception:
                        tod[futs[fu]] = ["모름", "분석 실패"]
                    done += 1
                    if done % 50 == 0 or done == len(rows):
                        job_set(done=done)
                    if done % 1000 == 0:
                        _g9_save(GAP9_TOD_FILE, tod)
            _g9_save(GAP9_TOD_FILE, tod)
            job_end(msg=f"사진 {done:,}장 분석 완료")
        except Exception as e:
            _g9_save(GAP9_TOD_FILE, tod)
            job_end(error=str(e))

    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True)


# ------------------------------------------------------------ 결정(+ 파일 날짜 맞추기)
def _g9_apply_rows(rows, want_m, want_c, b):
    """json 시각으로 결정한 줄의 파일 날짜를 촬영 시각으로 맞춤 (되돌릴 수 있게 기록)"""
    fmt = lambda t: "-" if t is None else datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")
    ok = fail = 0
    for r in rows:
        set_m = want_m
        set_c = want_c and r["c"] is not None
        try:
            _set_times(r["p"], r["t"] if set_c else None, r["t"] if set_m else None)
            e = b.rec("날짜 변경", r["p"], "", msg="9시간 어긋남 · json 시각으로 결정 " + fmt(r["t"])
                      + (" · 수정 " + fmt(r["m"]) if set_m else "") + (" · 만듦 " + fmt(r["c"]) if set_c else ""))
            e["old"] = [r["c"] if set_c else None, r["m"] if set_m else None]
            if set_m:
                r["m"], r["dm"] = r["t"], False
            if set_c:
                r["c"], r["dc"] = r["t"], False
            ok += 1
        except Exception as ex:
            b.rec("날짜 변경", r["p"], "", ok=False, msg=str(ex))
            fail += 1
    return ok, fail


def _g9_finish(picks, want_m, want_c, fixjson=False):
    """picks: {경로: 'json'|'file'|'clear'} → 결정 기록 + json 결정분 파일 날짜 변경. (ok, fail, 기록한 수)"""
    byp = {r["p"]: r for r in DATE["rows"]}
    dec = g9_dec()
    jrows = []
    n = 0
    for p, pick in picks.items():
        r = byp.get(p)
        if not r:
            continue
        if pick == "clear":
            if dec.pop(p, None) is not None:
                n += 1
        elif pick == "file":
            done = False
            if fixjson and _g9(r) and r.get("jp"):
                try:
                    done = _fix_json(r)
                except Exception:
                    done = False
            if not done:
                dec[p] = "file"
            n += 1
        elif pick == "json" and _g9(r):
            jrows.append(r)
            n += 1
    ok = fail = 0
    if jrows:
        b = Batch("날짜 맞추기(9시간 어긋남)")
        ok, fail = _g9_apply_rows(jrows, want_m, want_c, b)
        b.finish()
        for r in jrows:
            if not _g9(r):               # 맞춰진 줄은 더 이상 9시간 어긋남이 아님 → 결정 기록 불필요
                dec.pop(r["p"], None)
    _g9_save(GAP9_FILE, dec)
    _g9_save(GAP9_FIX_FILE, g9_fix())
    return ok, fail, n


def p_date_gap9_decide(body):
    """줄마다 결정: items=[{p, pick}] (pick: json | file | clear)"""
    want_m, want_c = bool(body.get("m")), bool(body.get("c"))
    picks = {str(i.get("p", "")): str(i.get("pick", "")) for i in body.get("items", []) if i.get("pick") in ("json", "file", "clear")}
    if not picks:
        return dict(ok=False, error="결정할 항목이 없습니다.")
    if any(v == "json" for v in picks.values()) and not (want_m or want_c):
        return dict(ok=False, error="바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.")
    if len(picks) > 30:
        return dict(ok=False, error="한 번에 너무 많습니다. 추천대로 처리 적용을 쓰세요.")
    ok, fail, n = _g9_finish(picks, want_m, want_c, bool(body.get("fixjson")))
    return dict(ok=True, applied=ok, failed=fail, recorded=n)


def p_date_gap9_auto(body):
    """추천대로 처리 적용: 아직 결정 안 한 줄 중 추천이 json/파일인 것을 한꺼번에 결정 (직접 확인 필요는 그대로 둠)"""
    want_m, want_c = bool(body.get("m")), bool(body.get("c"))
    fixjson = bool(body.get("fixjson"))
    q0, q1 = _q({"q0": [str(body.get("q0", 22))], "q1": [str(body.get("q1", 7))]})
    dec = g9_dec()
    picks = {}
    for r in g9_rows():
        if r["p"] in dec:
            continue
        j = g9_judge(r, q0, q1)
        if j["pick"] in ("json", "file"):
            picks[r["p"]] = j["pick"]
    if not picks:
        return dict(ok=False, error="자동으로 가를 수 있는 사진이 없습니다.")
    nj = sum(1 for v in picks.values() if v == "json")
    if nj and not (want_m or want_c):
        return dict(ok=False, error="바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.")
    if not job_begin("date-gap9-auto", "9시간 어긋남 사진 결정 중", total=len(picks)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        try:
            items = list(picks.items())
            ok = fail = rec = 0
            for i in range(0, len(items), 200):
                a, f_, n = _g9_finish(dict(items[i:i + 200]), want_m, want_c, fixjson)
                ok, fail, rec = ok + a, fail + f_, rec + n
                job_set(done=min(len(items), i + 200), ok=ok, fail=fail)
            job_end(msg=f"자동 결정 {rec:,}개 (json 시각으로 파일 날짜 {ok:,}건 맞춤" + (f", 실패 {fail:,}건" if fail else "") + ")")
        except Exception as e:
            job_end(error=str(e))

    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True, json=nj, file=len(picks) - nj)
