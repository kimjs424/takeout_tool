# [parts/iphone/i4_apply.py] 아이폰 엔진: 삭제 대기함으로 보내기 · 파일 날짜 맞추기 · 날짜별 폴더 정리 (모두 작업기록에 남아 복원 가능)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)


def _companions(r, protect):
    """r 와 함께 보낼 파일: 이름이 같은 라이브 영상·AAE (남길 파일의 짝은 제외), 그리고 짝 json"""
    out = []
    if r["kind"] == "photo":
        stem = os.path.splitext(r["name"])[0].lower()
        try:
            names = os.listdir(r["dir"])
        except OSError:
            names = []
        for x in names:
            s, e = os.path.splitext(x)
            if s.lower() == stem and e.lower() in SIDECAR_EXT:
                p = str(Path(r["dir"]) / x)
                if p != r["p"] and p not in protect:
                    out.append(p)
    return out


def _json_of(p):
    q = IP["files"].get(p)
    return q["json"] if q and q["json"] else ""


def ip_apply_start(body):
    gmap = {g["id"]: g for g in IP["groups"]}
    keepers = {g["members"][0]["p"] for g in IP["groups"]}
    sel, rejected = [], 0
    all_t = {p for s in body.get("groups", []) for p in s.get("trash", [])}
    for s in body.get("groups", []):
        g = gmap.get(s.get("id"))
        if not g:
            continue
        keep = g["members"][0]["p"]
        valid = {m["p"] for m in g["members"][1:]}
        for p in s.get("trash", []):
            if p not in valid or keep in all_t or not Path(keep).exists() or not Path(p).exists():
                rejected += 1       # 남길 파일이 없거나 함께 선택됨 · 이미 없음 · 그룹 밖 파일
                continue
            sel.append((p, keep))
    if not sel:
        return dict(ok=False, error="보낼 파일이 없습니다." + (f" (남길 파일이 함께 선택됐거나 이미 없는 {rejected}개 제외)" if rejected else ""))
    if not job_begin("ip-apply", "삭제 대기함으로 보내는 중", total=len(sel)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        b = Batch("아이폰 정리(중복)")
        ok = fail = 0
        done = set()
        try:
            for n, (p, keep) in enumerate(sel, 1):
                r = IP["files"].get(p)
                if r is None or p in done:
                    continue
                kr = IP["files"].get(keep)
                protect = {keep} | keepers | (set(_companions(kr, set())) if kr else set())
                paths = [p] + _companions(r, protect)
                jsons = [_json_of(x) for x in paths]
                for x in paths:
                    if x in done:
                        continue
                    k = "이미지"
                    res, _m = op_trash(b, x, k)
                    done.add(x)
                    ok += res
                    fail += (not res)
                for jp in jsons:
                    if jp and Path(jp).exists():
                        op_trash(b, jp, "json")
                if n % 10 == 0 or n == len(sel):
                    job_set(done=n, ok=ok, fail=fail)
            b.finish()
            for g in IP["groups"]:
                g["members"] = [m for m in g["members"] if m["p"] not in done]
            IP["groups"] = [g for g in IP["groups"] if len(g["members"]) > 1]
            for x in done:
                IP["files"].pop(x, None)
            job_end(msg=f"삭제 대기함으로 보냄 {ok:,}개" + (f", 실패 {fail:,}개" if fail else "")
                        + (f" · 제외 {rejected:,}개" if rejected else "") + " — [작업기록·복원]에서 되돌릴 수 있습니다")
        except Exception as e:
            b.finish()
            job_end(error=str(e))
    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True)


# ------------------------------------------------------------ 날짜
def ip_date_rows(f="all"):
    tol = opt("date_tol")
    rows = []
    for r in IP["files"].values():
        t, how, ok = ip_ts(r)
        dm = bool(t and abs(r["mtime"] - t) > tol)
        dc = bool(t and r["ctime"] is not None and abs(r["ctime"] - t) > tol)
        cat = "none" if t is None else ("est" if not ok else ("diff" if (dm or dc) else "ok"))
        if f == "all" or f == cat or (f == "manual" and how == "직접 입력"):
            rows.append(dict(p=r["p"], t=t, s=how, cat=cat, m=r["mtime"], c=r["ctime"], dm=dm, dc=dc,
                             src=r["src"], why="" if t else "파일 안에도 json 에도 날짜가 없고, 파일 이름에도 날짜가 없음"))
    return rows


def ip_date_apply_start(body):
    want_m, want_c, est = bool(body.get("m")), bool(body.get("c")), bool(body.get("est"))
    only = set(body.get("only") or [])
    todo = [r for r in ip_date_rows("all") if r["t"] and (r["cat"] == "diff" or (est and r["cat"] == "est"))
            and ((want_m and r["dm"]) or (want_c and r["dc"] and r["c"] is not None)) and (not only or r["p"] in only)]
    if not todo:
        return dict(ok=False, error="맞출 파일이 없습니다.")
    if not job_begin("ip-date", "파일 날짜 맞추는 중", total=len(todo)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")
    fmt_ts = lambda t: "-" if t is None else datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")

    def work():
        b = Batch("날짜 맞추기")
        ok = fail = 0
        try:
            for n, r in enumerate(todo, 1):
                set_m = want_m and r["dm"]
                set_c = want_c and r["dc"] and r["c"] is not None
                try:
                    _set_times(r["p"], r["t"] if set_c else None, r["t"] if set_m else None)
                    e = b.rec("날짜 변경", r["p"], "", msg="촬영 " + fmt_ts(r["t"]) + " (" + r["s"] + ")"
                              + (" · 수정 " + fmt_ts(r["m"]) if set_m else "") + (" · 만듦 " + fmt_ts(r["c"]) if set_c else ""))
                    e["old"] = [r["c"] if set_c else None, r["m"] if set_m else None]
                    q = IP["files"].get(r["p"])
                    if q:
                        if set_m:
                            q["mtime"] = r["t"]
                        if set_c:
                            q["ctime"] = r["t"]
                    ok += 1
                except Exception as ex:
                    b.rec("날짜 변경", r["p"], "", ok=False, msg=str(ex))
                    fail += 1
                if n % 20 == 0 or n == len(todo):
                    job_set(done=n, ok=ok, fail=fail)
            b.finish()
            job_end(msg=f"파일 날짜 {ok:,}건 맞춤" + (f", 실패 {fail:,}건" if fail else ""))
        except Exception as ex:
            b.finish()
            job_end(error=str(ex))
    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True)


def ip_organize_start(body):
    dest = Path(str(body.get("dest", "")).strip().strip('"'))
    est = bool(body.get("est"))
    if not str(dest) or str(dest) == ".":
        return dict(ok=False, error="옮길 폴더(정리완료 폴더)를 지정하세요.")
    rows = [r for r in ip_date_rows("all") if r["t"] and (r["cat"] != "est" or est)]
    if not rows:
        return dict(ok=False, error="날짜를 아는 파일이 없습니다.")
    if not job_begin("ip-move", "날짜별 폴더로 옮기는 중", total=len(rows)):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")

    def work():
        b = Batch("아이폰 정리(날짜별 폴더)")
        moved = skip = fail = 0
        done = set()
        try:
            for n, r in enumerate(rows, 1):
                p = r["p"]
                if p in done:
                    continue
                f = IP["files"].get(p)
                if f is None:
                    continue
                d = datetime.fromtimestamp(r["t"])
                tdir = dest / f"{d.year:04d}" / f"{d.year:04d}-{d.month:02d}"
                if Path(f["dir"]) == tdir:
                    continue
                paths = [p] + _companions(f, set())
                names = [(x, Path(x).name) for x in paths]
                jn = [(j, Path(j).name) for j in (_json_of(x) for x in paths) if j]
                if any((tdir / nm).exists() for _x, nm in names + jn):
                    skip += 1                    # 같은 이름이 이미 있으면 건드리지 않음
                    continue
                for x, nm in names + jn:
                    res, _m = _file_op(b, "폴더 이동", shutil.move, x, tdir / nm, mkdir=True)
                    if res and x in IP_MANUAL:
                        IP_MANUAL[str(tdir / nm)] = IP_MANUAL.pop(x)
                    done.add(x)
                    moved += res
                    fail += (not res)
                if n % 20 == 0 or n == len(rows):
                    job_set(done=n, ok=moved, fail=fail)
            b.finish()
            ipm_save()
            IP.update(files={}, groups=[], match_done=False)     # 경로가 바뀌었으니 다시 검사 필요
            job_end(msg=f"{moved:,}개 파일을 날짜별 폴더로 옮김" + (f" · 같은 이름이 있어 건너뜀 {skip:,}건" if skip else "")
                        + (f" · 실패 {fail:,}" if fail else "") + " — 목록이 바뀌었으니 [읽기 전용 검사]를 다시 하세요")
        except Exception as ex:
            b.finish()
            job_end(error=str(ex))
    threading.Thread(target=work, daemon=True).start()
    return dict(ok=True)


# ------------------------------------------------------------ 직접 입력한 촬영일
def _write_taken_json(b, r, t):
    """사진 옆에 구글 형식 json(촬영일만)을 만든다 → 사진뷰어·날짜 도구가 이 날짜를 읽음. 이미 json 이 있으면 건드리지 않음. 기록에 남아 복원(=삭제) 가능"""
    jp = Path(r["dir"]) / (r["name"] + ".supplemental-metadata.json")
    if r["json"] or jp.exists():
        return False
    jp.write_text(json.dumps({"title": r["name"], "photoTakenTime": {
        "timestamp": str(int(t)), "formatted": datetime.utcfromtimestamp(t).strftime("%b %d, %Y, %I:%M:%S %p UTC")}},
        ensure_ascii=False, indent=1), encoding="utf-8")
    b.rec("json 복사", "", jp, msg="직접 입력 촬영일 json 만듦")
    r["json"], r["jts"] = str(jp), t
    return True


def ip_date_set(body):
    """items: [{p, t}] — t 가 null 이면 직접 입력을 지움. json: 사진 옆 json 만들기, apply: 파일 날짜에도 바로 반영"""
    ipm_load()
    mk, now = bool(body.get("json")), time.time()
    b = Batch("직접 입력 촬영일")
    ok_p, bad, cleared, made = [], 0, 0, 0
    for it in body.get("items") or []:
        p = str(it.get("p", ""))
        r = IP["files"].get(p)
        if not r:
            bad += 1
            continue
        t = it.get("t")
        if t is None:
            if IP_MANUAL.pop(p, None) is not None:
                cleared += 1
            r.pop("manual_ts", None)
            continue
        try:
            t = float(t)
        except (TypeError, ValueError):
            bad += 1
            continue
        if not (631152000 < t < now + 86400):
            bad += 1
            continue
        IP_MANUAL[p] = t
        r["manual_ts"] = t
        ok_p.append(p)
        if mk:
            try:
                made += _write_taken_json(b, r, t)
            except OSError:
                bad += 1
    ipm_save()
    b.finish()
    res = dict(ok=True, n=len(ok_p), bad=bad, cleared=cleared, json=made)
    if body.get("apply") and ok_p:
        ar = ip_date_apply_start(dict(m=bool(body.get("m", True)), c=bool(body.get("c", True)), est=True, only=ok_p))
        res["apply"] = ar.get("ok", False)
        res["apply_msg"] = ar.get("error", "")
    return res
