# [parts/json/j4_routes.py] API 경로(메뉴가 호출)·설정 받기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ===============================================================
# 서버 (메뉴가 이 경로들로 요청을 보냅니다)
# ===============================================================
def actionable():
    a = tuple(opt("actions"))
    # 같은 정보의 중복 json 삭제는 '휴지통(예정)'을 허용했을 때만 실행(둘 다 삭제 대기함으로 보내는 작업이라 같은 스위치로 묶음)
    return a + (DUPJ, DUPJ_CHK) if "휴지통(예정)" in a else a


def g_plan(qs):
    return PLAN


def g_date_plan(qs):
    return dict(summary=date_summary(), last=_read_settings().get("date_last", {}), order=DATE["order"])


def g_date_none_csv(qs):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["경로", "확장자", "못 찾은 이유"])
    for r in DATE["rows"]:
        if r["t"] is None:
            w.writerow([r["p"], os.path.splitext(r["p"])[1].lower(), r["why"]])
    return 200, buf.getvalue().encode("utf-8-sig"), "text/csv", {
        "Content-Disposition": "attachment; filename=date_not_found.csv"}


def g_date_rows(qs):
    f, pg, n = qs.get("f", ["diff"])[0], int(qs.get("p", ["0"])[0]), int(qs.get("n", ["40"])[0])
    sel = [r for r in DATE["rows"] if f == "all" or (f == "diff" and (r["dm"] or r["dc"]) and not _hold(r))
           or (f == "ok" and r["t"] is not None and not (r["dm"] or r["dc"])) or (f == "none" and r["t"] is None)]
    return dict(rows=sel[pg * n:(pg + 1) * n], total=len(sel))


def g_move_plan(qs):
    return dict(pairs=move_summary(), mode=MOVE["mode"], last=_read_settings().get("move_last", {}))


def g_move_rows(qs):
    i = int(qs.get("i", ["0"])[0])
    p = next((x for x in MOVE["pairs"] if x["i"] == i), None)
    rows = [r for r in (p["rows"] if p else []) if r["action"] != "이동"][:300] if qs.get("all", [""])[0] != "1" \
        else (p["rows"][:300] if p else [])
    return dict(rows=rows, total=len(p["rows"]) if p else 0)


def p_rescan(body):
    return {"ok": build_plan()}


def p_apply(body):
    return {"ok": apply_plan(body.get("ids", []))}


def p_date_plan(body):
    err = date_plan_start(body)
    return {"ok": not err, "error": err}


def p_date_apply(body):
    r = date_apply_start(bool(body.get("m")), bool(body.get("c")))
    return {"ok": r is True,
            "error": "바꿀 파일이 없습니다 (선택한 항목 기준)." if r == "none" else ("" if r is True else "다른 작업이 진행 중입니다.")}


def p_move_plan(body):
    err = move_plan_start(body)
    return {"ok": not err, "error": err}


def p_move_apply(body):
    r = move_apply_start(body.get("pairs", []))
    return {"ok": r is True,
            "error": "이동할 파일이 없습니다." if r == "none" else ("" if r is True else "다른 작업이 진행 중입니다.")}


def on_config(first, changed):
    if changed:         # 사진 폴더/순서가 바뀌면 이전 폴더 기준 결과는 버림
        PLAN[:] = []
        MOVE["pairs"] = []
        DATE["rows"] = []
