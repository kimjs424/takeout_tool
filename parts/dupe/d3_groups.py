# [parts/dupe/d3_groups.py] 후보 묶음을 실제 그룹으로 만들기·다음 그룹 불러오기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

def _build_next(jsons, limit):
    """PENDING 의 앞에서 limit 개(0이면 전부)를 실제 그룹으로 만들어 GROUPS 에 추가. 만든 그룹 수를 돌려줌"""
    take = PENDING[:limit] if limit > 0 else PENDING[:]
    with GROUPS_LOCK:
        gid = max((g["id"] for g in GROUPS), default=-1) + 1
        mid = max((m["id"] for g in GROUPS for m in g["members"]), default=-1) + 1
    # 파일 전체 해시를 미리 동시에 계산해 캐시에 채워 둔다 (아래 반복문은 캐시를 읽기만 해서 빠름)
    sha_cache_load()
    todo = [Path(path) for rows in take for path, _w, _h, _s in rows]
    job_set(phase="파일 내용 확인 중", total=len(todo), done=0, indeterminate=False)
    for n, _r in enumerate(pmap(sha_cached, todo), 1):
        if n % 20 == 0:
            job_set(done=n)
    job_set(phase="그룹 만드는 중", total=len(take), done=0, indeterminate=False)
    new = []
    for gi, rows in enumerate(take):
        job_set(done=gi)
        mem, shas = [], set()
        for path, w, ht, size in rows:
            p = Path(path)
            if not p.exists():
                continue
            if not w and Image is not None:      # 완전 동일 검사는 사진을 열지 않으므로 가로·세로를 여기서 읽음
                try:
                    with Image.open(p) as _im:
                        w, ht = _im.size
                except Exception:
                    pass
            jp = ""
            for k in image_keys(p.name):
                if k in jsons.get(p.parent, {}):
                    jp = str(jsons[p.parent][k])
                    break
            try:
                shas.add(sha_cached(p))
            except Exception:
                shas.add(path)
            mem.append(dict(id=0, path=path, name=p.name, dir=str(p.parent), size=size,
                            w=w, h=ht, json=jp, taken=taken_of(jp) if jp else "",
                            rank=rank(p.parent), status=""))
        if len(mem) < 2:
            continue
        mem.sort(key=_member_key())
        for j, m in enumerate(mem):
            m["id"] = mid
            m["keep"] = (j == 0)
            mid += 1
        new.append(dict(id=gid, kind="완전 동일" if len(shas) == 1 else "비슷한 사진", members=mem))
        gid += 1
    del PENDING[:len(take)]
    with GROUPS_LOCK:
        GROUPS.extend(new)
    save_sha_cache()
    return len(new)


def _more():
    try:
        _imgs, jsons = scan()
        n = _build_next(jsons, opt("dup_scan_limit"))
        save_dup_groups()
        job_end(msg=f"다음 {n}그룹을 불러왔습니다" + (f" · 남은 {len(PENDING)}그룹" if PENDING else " · 모두 불러왔습니다"))
    except Exception as e:
        job_end(error=str(e))


def dupes_more_start():
    if not PENDING:
        return "none"
    if not job_begin("dupes-more", "다음 그룹 만드는 중", indeterminate=True):
        return False
    threading.Thread(target=_more, daemon=True).start()
    return True


def dupes_scan_start(threshold=7, exact=False):
    if Image is None and not exact:
        return "pillow"
    if not job_begin("dupes-scan", "사진 목록 읽는 중", indeterminate=True):
        return False
    if exact:
        threading.Thread(target=_scan_exact, daemon=True).start()
    else:
        threading.Thread(target=_scan, args=(threshold,), daemon=True).start()
    return True
