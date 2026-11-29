# [parts/json/j9_mkjson.py] json 이 없는 사진에 '날짜 정보 보완' 규칙으로 찾은 촬영일 json 만들기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
#
# 날짜 확인(DATE["rows"]) 결과 중 구글 json 이 붙어 있지 않은 사진(jp 가 비어 있음)에 대해,
# 확인 때 쓴 규칙(촬영 날짜 찾는 순서 → EXIF/QuickTime → 파일명 → '못 찾았을 때 대신')으로 구한 날짜를
# 사진명.supplemental-metadata.json (구글 형식, photoTakenTime 만) 으로 만들어 줍니다.
# → 사진뷰어·날짜 도구·[사진·json 정리]이 이 날짜를 구글 json 처럼 읽습니다. 사진 파일 안의 EXIF 는 바꾸지 않습니다.
# 만든 json 은 작업 기록('json 복사')에 남고, [작업기록·복원]에서 되돌리면 삭제됩니다.
from datetime import timezone

MKJ_SRCS = ["EXIF", "파일명", "파일명(날짜만)", "파일 날짜(이른 쪽)", "폴더 연도"]   # 믿을 만한 순서
MKJ_DEFAULT = ["EXIF", "파일명"]                                                  # 화면에서 처음 체크해 두는 출처
MKJ_NOTE = {"EXIF": "사진·영상 파일 안에 기록된 촬영일 (가장 믿을 만함)",
            "파일명": "파일 이름의 날짜+시각 (예: IMG_20190101_123456) — 카톡 받은 날일 수 있음",
            "파일명(날짜만)": "파일 이름에 날짜만 있어 낮 12시로 정함 (추정)",
            "파일 날짜(이른 쪽)": "파일 만든·파일 수정 날짜 중 이른 쪽 (추정 — 복사·다운로드한 날일 수 있음)",
            "폴더 연도": "폴더 이름의 연도 1월 1일 낮 12시 (추정)"}


def _mkj_json_path(p):
    p = Path(p)
    return p.with_name(p.name + ".supplemental-metadata.json")


def _mkj_plausible(t):
    try:
        return 1990 <= datetime.fromtimestamp(t).year <= datetime.now().year + 1
    except (OverflowError, OSError, ValueError):
        return False


def _mkj_cand():
    """json 이 없고 날짜를 정한 줄: (만들 수 있는 줄들, 날짜를 못 찾은 수, 날짜가 이상해 건너뛴 수)"""
    ok, none, odd = [], 0, 0
    for r in DATE["rows"]:
        if r.get("jp") or r.get("mkj"):
            continue
        if r["t"] is None:
            none += 1
        elif not _mkj_plausible(r["t"]):
            odd += 1
        else:
            ok.append(r)
    return ok, none, odd


def mkj_counts():
    ok, none, odd = _mkj_cand()
    by = defaultdict(int)
    for r in ok:
        by[r["s"]] += 1
    return dict(by={k: by.get(k, 0) for k in MKJ_SRCS}, other=sum(v for k, v in by.items() if k not in MKJ_SRCS),
                none=none, odd=odd, total=len(ok))


def mkj_nojson():
    """json 이 없는 줄 수 (날짜를 못 찾은 것 포함) — 칩 숫자"""
    return sum(1 for r in DATE["rows"] if not r.get("jp") and not r.get("mkj"))


def _mkj_sel(srcs):
    ok, _n, _o = _mkj_cand()
    want = set(srcs)
    return [r for r in ok if r["s"] in want]


def g_date_mkjson(qs):
    srcs = [x for x in qs.get("s", [",".join(MKJ_DEFAULT)])[0].split(",") if x]
    pg, n = int(qs.get("p", ["0"])[0]), int(qs.get("n", ["30"])[0])
    sel = _mkj_sel(srcs)
    out = [dict(p=r["p"], t=r["t"], s=r["s"], m=r["m"], c=r["c"], jn=_mkj_json_path(r["p"]).name) for r in sel[pg * n:(pg + 1) * n]]
    return dict(rows=out, total=len(sel), counts=mkj_counts(), note=MKJ_NOTE, defaults=MKJ_DEFAULT)


def _mkj_write(b, r):
    """json 하나를 만든다. 반환: 'made' | 'skip' | 'fail'"""
    p = Path(r["p"])
    jp = _mkj_json_path(p)
    try:
        if not p.exists() or jp.exists() or p.with_name(p.name + ".json").exists():
            return "skip"
        t = float(r["t"])
        jp.write_text(json.dumps({
            "title": p.name,
            "photoTakenTime": {"timestamp": str(int(t)),
                               "formatted": datetime.fromtimestamp(t, timezone.utc).strftime("%b %d, %Y, %I:%M:%S %p UTC")},
            "madeBy": "takeout_manager · 날짜 정보 보완 (출처: " + str(r["s"]) + ")"},
            ensure_ascii=False, indent=1), encoding="utf-8")
    except (OSError, ValueError) as ex:
        b.rec("json 복사", p, jp, ok=False, msg="촬영일 json 만들기 실패: " + str(ex))
        return "fail"
    b.rec("json 복사", "", jp, msg="촬영일 json 만듦 · " + datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S") + " (" + str(r["s"]) + ")")
    r["jp"], r["mkj"] = str(jp), True
    return "made"


def _mkj_fixfile(b, rows, want_m, want_c):
    """json 을 만든 줄의 파일 날짜(수정/만든)도 촬영 날짜로 맞춤 — [촬영일과 다른 파일 맞추기]와 같은 방식, 되돌릴 수 있게 기록"""
    fmt = lambda t: "-" if t is None else datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")
    ok = 0
    for r in rows:
        set_m = want_m and abs(r["m"] - r["t"]) > DATE["tol"]
        set_c = want_c and r["c"] is not None and abs(r["c"] - r["t"]) > DATE["tol"]
        if not (set_m or set_c):
            continue
        try:
            _set_times(r["p"], r["t"] if set_c else None, r["t"] if set_m else None)
        except Exception as ex:
            b.rec("날짜 변경", r["p"], "", ok=False, msg=str(ex))
            continue
        e = b.rec("날짜 변경", r["p"], "", msg="촬영 " + fmt(r["t"]) + " (" + str(r["s"]) + ")"
                  + (" · 수정 " + fmt(r["m"]) if set_m else "") + (" · 만듦 " + fmt(r["c"]) if set_c else ""))
        e["old"] = [r["c"] if set_c else None, r["m"] if set_m else None]
        if set_m:
            r["m"], r["dm"] = r["t"], False
        if set_c:
            r["c"], r["dc"] = r["t"], False
        ok += 1
    return ok


def mkj_run(rows, fixfile, want_m, want_c, job=False):
    b = Batch("촬영일 json 만들기")
    cnt = defaultdict(int)
    made = []
    try:
        for n, r in enumerate(rows, 1):
            k = _mkj_write(b, r)
            cnt[k] += 1
            if k == "made":
                made.append(r)
            if job and (n % 20 == 0 or n == len(rows)):
                job_set(done=n, ok=cnt["made"], fail=cnt["fail"])
        fixed = _mkj_fixfile(b, [r for r in made if not _hold(r)], want_m, want_c) if fixfile and made else 0
    finally:
        b.finish()
    return dict(made=cnt["made"], skip=cnt["skip"], fail=cnt["fail"], fixed=fixed)


def p_date_mkjson(body):
    """items: [사진경로] 또는 all=true + src=[출처…]. fixfile/m/c: 만든 뒤 파일 날짜도 맞추기"""
    if body.get("all"):
        rows = _mkj_sel(body.get("src") or MKJ_DEFAULT)
    else:
        want = set(str(x) for x in body.get("items", []))
        rows = [r for r in _mkj_cand()[0] if r["p"] in want]
    if not rows:
        return dict(ok=False, error="만들 사진이 없습니다 (선택한 출처 기준).")
    fixfile, wm, wc = bool(body.get("fixfile")), bool(body.get("m")), bool(body.get("c"))
    if len(rows) <= 60 and not body.get("all"):
        return dict(ok=True, **mkj_run(rows, fixfile, wm, wc))
    if not job_begin("date-mkjson", "촬영일 json 만드는 중", total=len(rows)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        try:
            res = mkj_run(rows, fixfile, wm, wc, job=True)
            job_end(msg=f"촬영일 json {res['made']:,}개 만듦" + (f" · 건너뜀 {res['skip']:,}" if res["skip"] else "")
                    + (f" · 실패 {res['fail']:,}" if res["fail"] else "") + (f" · 파일 날짜 {res['fixed']:,}건 맞춤" if fixfile else ""))
        except Exception as ex:
            job_end(error=str(ex))

    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True, started=True)
