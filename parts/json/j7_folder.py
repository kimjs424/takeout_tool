# [parts/json/j7_folder.py] 폴더 기준 정리 — 1차 폴더 연도, 2차 사진 수정일자(시간은 참고)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
#
# 구글 Takeout 은 사진을 촬영 연도 폴더('2004년의 사진')에 넣으므로 폴더 연도는 믿을 만합니다.
#  · json(촬영일)의 연도가 폴더 연도와 다르거나 촬영일을 못 찾은 사진은 이 규칙으로 따로 모아 정리합니다.
#    - 수정일의 연도가 폴더 연도와 같으면 → 수정일(파일 날짜)을 그대로 믿습니다 (json 시각은 원하면 수정일로 고침)
#    - 수정일 연도도 다르면 → 폴더 연도의 1월 1일 낮 12시로 파일 날짜를 정합니다
#  · 이 사진들은 [촬영일과 다른 파일 맞추기] 일괄 적용에서 빠집니다.


def _fy(r):
    """사진이 들어 있는 폴더 이름에서 찾은 연도(없으면 None)"""
    try:
        parts = list(Path(r["p"]).relative_to(DATE["root"]).parts[:-1])
    except ValueError:
        parts = list(Path(r["p"]).parent.parts)
    for x in reversed(parts + [Path(DATE["root"]).name]):
        y = year_of(x)
        if y:
            return int(y)
    return None


def _yr(ts):
    return datetime.fromtimestamp(ts).year


def _fy_bad(r):
    """폴더 연도가 있는데 json·EXIF 날짜가 없거나 연도가 폴더와 다름 (9시간 어긋남 줄은 그쪽 규칙으로 따로 판단)"""
    if _g9(r):
        return False
    fy = _fy(r)
    return bool(fy) and (r["t"] is None or _yr(r["t"]) != fy)


def _hold(r):
    return _g9(r) or _fy_bad(r) or _tz(r) is not None


def fy_proposal(r):
    fy = _fy(r)
    if _yr(r["m"]) == fy:
        return dict(kind="keep", fy=fy, text=f"수정일({fy}년)을 그대로 씀")
    return dict(kind="folder", fy=fy, ts=datetime(fy, 1, 1, 12, 0, 0).timestamp(), text=f"수정일 연도도 달라 {fy}-01-01 12:00 로 정함")


def _fy_dir(r):
    """사진이 들어 있는 폴더들 중 폴더 연도가 들어 있는 가장 가까운 폴더"""
    fy = _fy(r)
    for q in Path(r["p"]).parents:
        if year_of(q.name) and int(year_of(q.name)) == fy:
            return q
    return None


def fy_move_target(r):
    """'년도 폴더 안에 다른 연도' 사진을 어느 연도 폴더로 옮길지: 1.촬영 2.파일 수정 3.파일 만든 날짜 중 먼저 있는 날짜의 연도.
    그 연도가 지금 폴더 연도와 같으면 옮길 필요 없음(None)"""
    fy = _fy(r)
    if not fy:
        return None
    for ts, how in ((r["t"], "촬영"), (r["m"], "수정"), (r["c"], "만든")):
        if ts is not None:
            y = _plausible_year(ts)
            return None if (y is None or y == fy) else dict(y=y, basis=how)
    return None


def fy_rows():
    dec = g9_dec()
    return [r for r in DATE["rows"] if _fy_bad(r) and r["p"] not in dec]


def g_date_fy(qs):
    pg, n = int(qs.get("p", ["0"])[0]), int(qs.get("n", ["40"])[0])
    rows = fy_rows()
    cnt = dict(total=len(rows), keep=0, folder=0, move=0)
    out = []
    for r in rows:
        pr = fy_proposal(r)
        cnt[pr["kind"]] += 1
        cnt["move"] += 1 if fy_move_target(r) else 0
    for r in rows[pg * n:(pg + 1) * n]:
        out.append(dict(p=r["p"], t=r["t"], s=r["s"], m=r["m"], c=r["c"], fy=_fy(r), pr=fy_proposal(r), mv=fy_move_target(r), hasjson=bool(r.get("jp"))))
    return dict(rows=out, total=len(rows), counts=cnt, nfix=len(g9_fix()))


def _fy_finish(rows, want_m, want_c, fixjson):
    byp = g9_dec()
    b = Batch("날짜 맞추기(폴더 기준)")
    fmt = lambda t: "-" if t is None else datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")
    ok = fail = kept = 0
    for r in rows:
        pr = fy_proposal(r)
        try:
            if pr["kind"] == "keep":
                done = False
                if fixjson and r["t"] is not None and r.get("jp"):
                    try:
                        done = _fix_json(r)
                    except Exception:
                        done = False
                if not done:
                    byp[r["p"]] = "file"
                kept += 1
            else:
                ts = pr["ts"]
                set_c = want_c and r["c"] is not None
                _set_times(r["p"], ts if set_c else None, ts if want_m else None)
                e = b.rec("날짜 변경", r["p"], "", msg=f"폴더 {pr['fy']}년 기준 {fmt(ts)}" + (" · 수정 " + fmt(r["m"]) if want_m else "") + (" · 만듦 " + fmt(r["c"]) if set_c else ""))
                e["old"] = [r["c"] if set_c else None, r["m"] if want_m else None]
                if want_m:
                    r["m"] = ts
                if set_c:
                    r["c"] = ts
                r["t"], r["s"] = ts, "폴더 연도"
                r["dm"] = abs(r["m"] - ts) > DATE["tol"]
                r["dc"] = bool(r["c"] is not None and abs(r["c"] - ts) > DATE["tol"])
                ok += 1
        except Exception as ex:
            b.rec("날짜 변경", r["p"], "", ok=False, msg=str(ex))
            fail += 1
    b.finish()
    _g9_save(GAP9_FILE, byp)
    _g9_save(GAP9_FIX_FILE, g9_fix())
    return ok, fail, kept


def p_date_fy_apply(body):
    """폴더 기준 제안대로 결정. items=[경로…](줄마다) 또는 all=true(전체)"""
    want_m, want_c, fixjson = bool(body.get("m")), bool(body.get("c")), bool(body.get("fixjson"))
    rows = fy_rows()
    if not body.get("all"):
        want = set(str(x) for x in body.get("items", []))
        rows = [r for r in rows if r["p"] in want]
    if not rows:
        return dict(ok=False, error="결정할 사진이 없습니다.")
    if any(fy_proposal(r)["kind"] == "folder" for r in rows) and not (want_m or want_c):
        return dict(ok=False, error="바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.")
    if not body.get("all") or len(rows) <= 20:
        ok, fail, kept = _fy_finish(rows, want_m, want_c, fixjson)
        return dict(ok=True, applied=ok, failed=fail, kept=kept)
    if not job_begin("date-fy", "폴더 기준으로 결정 중", total=len(rows)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        try:
            ok = fail = kept = 0
            for i in range(0, len(rows), 200):
                a, f_, k = _fy_finish(rows[i:i + 200], want_m, want_c, fixjson)
                ok, fail, kept = ok + a, fail + f_, kept + k
                job_set(done=min(len(rows), i + 200), ok=ok, fail=fail)
            job_end(msg=f"폴더 기준 결정 {len(rows):,}개 (수정일 유지 {kept:,}개 · 폴더 연도로 날짜 설정 {ok:,}개" + (f", 실패 {fail:,}개" if fail else "") + ")")
        except Exception as e:
            job_end(error=str(e))

    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True)


def _fy_move_rows(rows, create):
    """연도가 다른 사진(과 짝 json)을 맞는 연도 폴더로 이동 (되돌릴 수 있게 기록). (옮김, 실패, 건너뜀, 메시지들)"""
    b = Batch("폴더 이동(연도 정정)")
    ok = fail = skip = 0
    msgs = []
    for r in rows:
        tg = fy_move_target(r)
        yd = _fy_dir(r)
        if not tg or not yd:
            skip += 1
            continue
        ymap = _year_map(yd.parent)
        dirs = ymap.get(str(tg["y"]), [])
        if len(dirs) == 1:
            D = dirs[0]
        elif not dirs and create:
            D = yd.parent / f"{tg['y']}년의 사진"
        else:
            skip += 1
            msgs.append(f"{tg['y']}년 폴더가 " + ("여러 개" if dirs else "없음") + f": {os.path.basename(r['p'])}")
            continue
        src = Path(r["p"])
        jp = Path(r["jp"]) if r.get("jp") and os.path.isfile(r["jp"]) else None
        dst = D / src.name
        if dst.exists():
            if _same_file(src, dst):
                skip += 1
                msgs.append(f"같은 파일이 이미 있어 건너뜀: {src.name}")
                continue
            n = 1
            while True:
                dst = D / _numbered(src.name, n)
                djp = D / _numbered_json(jp.name, n) if jp else None
                if not dst.exists() and not (djp and djp.exists()):
                    break
                n += 1
        else:
            djp = D / jp.name if jp else None
            if djp and djp.exists():
                skip += 1
                msgs.append(f"json 이름이 겹쳐 건너뜀: {src.name}")
                continue
        good, _m = op_move_file(b, str(src), str(dst))
        if good and jp:
            good, _m = op_move_file(b, str(jp), str(djp))
        if good:
            r["p"] = str(dst)
            r["jp"] = str(djp) if jp else r.get("jp", "")
            ok += 1
        else:
            fail += 1
    b.finish()
    return ok, fail, skip, msgs


def p_date_fy_move(body):
    """items=[경로…] (줄마다) 또는 all=true (연도가 다른 사진 모두) → 맞는 연도 폴더로 이동"""
    create = bool(body.get("create"))
    rows = [r for r in fy_rows() if fy_move_target(r)]
    if not body.get("all"):
        want = set(str(x) for x in body.get("items", []))
        rows = [r for r in rows if r["p"] in want]
    if not rows:
        return dict(ok=False, error="옮길 사진이 없습니다. (날짜의 연도가 폴더 연도와 같으면 옮기지 않습니다)")
    if not body.get("all") or len(rows) <= 20:
        ok, fail, skip, msgs = _fy_move_rows(rows, create)
        return dict(ok=True, moved=ok, failed=fail, skipped=skip, msgs=msgs[:5])
    if not job_begin("date-fy-move", "연도 폴더로 이동 중", total=len(rows)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        try:
            ok = fail = skip = 0
            for i in range(0, len(rows), 100):
                a, f_, k, _m = _fy_move_rows(rows[i:i + 100], create)
                ok, fail, skip = ok + a, fail + f_, skip + k
                job_set(done=min(len(rows), i + 100), ok=ok, fail=fail)
            job_end(msg=f"연도 폴더로 이동 {ok:,}개" + (f" · 건너뜀 {skip:,}개" if skip else "") + (f" · 실패 {fail:,}개" if fail else ""))
        except Exception as e:
            job_end(error=str(e))

    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True)
