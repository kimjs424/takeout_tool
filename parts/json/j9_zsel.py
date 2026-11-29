# [parts/json/j9_zsel.py] 9시간 어긋남 — 선택 처리 (줄마다 · 현재 화면 · 구분 전체)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
#
#  화면에서 줄마다 [json 선택]/[파일 선택]을 체크하거나, '현재 화면 모두 / 구분 전체'로 한꺼번에 고른 뒤
#  [선택한 것 적용]을 누르면 json 선택은 'json 시각으로 결정', 파일 선택은 '파일 날짜로 결정'으로 처리합니다.
#  '구분'은 화면에서 고른 칩(전체 · json 추천 · 파일 날짜 추천 · 직접 확인 필요)입니다. 이미 결정한 사진은 대상이 아닙니다.


def g_date_gap9_ids(qs):
    """고른 구분에 들어 있는 (아직 결정 안 한) 사진 경로 전체 — 화면의 '구분 전체 선택'용"""
    q0, q1 = _q(qs)
    f = qs.get("g", ["all"])[0]
    dec = g9_dec()
    out = []
    for r in g9_rows():
        if r["p"] in dec:
            continue
        if f == "all" or f == g9_judge(r, q0, q1)["pick"]:
            out.append(r["p"])
    return dict(paths=out)


def p_date_gap9_sel(body):
    """json=[경로…] 는 json 시각으로 결정, file=[경로…] 는 파일 날짜로 결정 (많으면 백그라운드 작업)"""
    want_m, want_c, fixjson = bool(body.get("m")), bool(body.get("c")), bool(body.get("fixjson"))
    dec = g9_dec()
    byp = {r["p"]: r for r in g9_rows()}
    picks = {}
    for k in ("file", "json"):                                  # 같은 경로가 둘 다 오면 json 쪽을 씀
        for p in body.get(k, []) or []:
            p = str(p)
            if p in byp and p not in dec:
                picks[p] = k
    if not picks:
        return dict(ok=False, error="처리할 사진이 없습니다. (이미 결정했거나 9시간 어긋남이 아닌 사진은 제외됩니다)")
    nj = sum(1 for v in picks.values() if v == "json")
    if nj and not (want_m or want_c):
        return dict(ok=False, error="바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.")
    if len(picks) <= 30:
        ok, fail, n = _g9_finish(picks, want_m, want_c, fixjson)
        return dict(ok=True, applied=ok, failed=fail, recorded=n, json=nj, file=len(picks) - nj)
    if not job_begin("date-gap9-auto", "선택한 9시간 어긋남 사진 결정 중", total=len(picks)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        try:
            items = list(picks.items())
            ok = fail = rec = 0
            for i in range(0, len(items), 200):
                a, f_, n = _g9_finish(dict(items[i:i + 200]), want_m, want_c, fixjson)
                ok, fail, rec = ok + a, fail + f_, rec + n
                job_set(done=min(len(items), i + 200), ok=ok, fail=fail)
            job_end(msg=f"선택 결정 {rec:,}개 (json 시각으로 파일 날짜 {ok:,}건 맞춤" + (f", 실패 {fail:,}건" if fail else "") + ")")
        except Exception as e:
            job_end(error=str(e))

    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True, started=True, json=nj, file=len(picks) - nj)
