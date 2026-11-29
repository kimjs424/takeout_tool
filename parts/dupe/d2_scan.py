# [parts/dupe/d2_scan.py] 해시 계산·검사(비슷한 사진 / 완전 동일만)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ---------------------------------------------------------------- 해시
def dhash(p):
    im = Image.open(p)
    w, h = im.size
    try:
        im.draft("L", (128, 128))  # JPEG 는 축소 디코딩으로 빠르게
    except Exception:
        pass
    im = ImageOps.exif_transpose(im).convert("L").resize((9, 8), Image.LANCZOS)
    px = list(im.getdata())
    bits = 0
    for r in range(8):
        for c in range(8):
            bits = (bits << 1) | (1 if px[r * 9 + c] > px[r * 9 + c + 1] else 0)
    return bits, w, h


def pop(x):
    return bin(x).count("1")


def taken_of(jp):
    try:
        with open(jp, encoding="utf-8") as f:
            return json.load(f).get("photoTakenTime", {}).get("formatted", "")
    except Exception:
        return ""


# ---------------------------------------------------------------- 검사
def _scan(threshold):
    try:
        imgs, jsons = scan()
        files = sorted((p for d in imgs for p in imgs[d] if p.suffix.lower() in img_ext()), key=str)

        cache = {}
        if CACHE.exists():
            try:
                cache = json.loads(CACHE.read_text(encoding="utf-8"))
            except Exception:
                cache = {}

        job_set(phase="사진 분석 중 (두 번째부터는 빨라요)", total=len(files), done=0, indeterminate=False)
        def _analyze(p):      # 스레드 여러 개가 동시에 실행됨 (cache 는 읽기만, 쓰기는 아래 반복문에서)
            st = p.stat()
            c = cache.get(str(p))
            if c and c[0] == st.st_mtime and c[1] == st.st_size:
                return c[2], c[3], c[4], st, False
            h, w, ht = dhash(p)
            return h, w, ht, st, True

        info = []
        for i, (p, r, err) in enumerate(pmap(_analyze, files)):
            job_set(done=i)
            if err:
                continue
            h, w, ht, st, fresh = r
            if fresh:
                cache[str(p)] = [st.st_mtime, st.st_size, h, w, ht]
            info.append((p, h, w, ht, st.st_size, st.st_mtime))
        CACHE.write_text(json.dumps(cache), encoding="utf-8")

        # 비슷한 해시끼리 묶기 (8비트 8조각 중 하나라도 같으면 후보 -> 거리 계산)
        job_set(phase="비슷한 사진 찾는 중", total=0, done=0, indeterminate=True)
        n = len(info)
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        buckets = defaultdict(list)
        for i, row in enumerate(info):
            for b in range(8):
                buckets[(b, (row[1] >> (8 * b)) & 0xFF)].append(i)
        for lst in buckets.values():
            if len(lst) < 2 or len(lst) > opt("dup_bucket_max"):
                continue
            for a in range(len(lst)):
                ha = info[lst[a]][1]
                for b in range(a + 1, len(lst)):
                    if pop(ha ^ info[lst[b]][1]) <= threshold:
                        ra, rb = find(lst[a]), find(lst[b])
                        if ra != rb:
                            parent[ra] = rb

        comp = defaultdict(list)
        for i in range(n):
            comp[find(i)].append(i)
        glist = [g for g in comp.values() if len(g) > 1]

        _finish_scan([[[str(info[i][0]), info[i][2], info[i][3], info[i][4]] for i in g] for g in glist],
                     threshold, jsons)
    except Exception as e:
        job_end(error=str(e))


def _finish_scan(pend, label, jsons):
    """찾은 후보 묶음(pend)을 보관하고, 앞에서 N그룹(환경설정 '한 번에 만들 그룹 수')만 실제 그룹으로 만든다.
    그룹 만들기(파일 전체 해시 비교)가 가장 오래 걸리므로 나머지는 PENDING 에 두었다가 [다음 그룹 불러오기] 때 이어서 만든다."""
    PENDING[:] = pend
    with GROUPS_LOCK:
        GROUPS[:] = []
    GROUPS_META["threshold"] = label
    built = _build_next(jsons, opt("dup_scan_limit"))
    save_dup_groups()
    exact = sum(1 for g in GROUPS if g["kind"] == "완전 동일")
    job_end(msg=f"검사 완료: 전체 {built + len(PENDING)}그룹 중 {built}그룹 만듦 (완전 동일 {exact}, 비슷한 사진 {built - exact})"
                + (f" · 남은 {len(PENDING)}그룹은 [다음 그룹 불러오기]로 이어서" if PENDING else ""))


def _scan_exact():
    """완전 동일만 찾기: 사진을 열지 않고 '파일 크기 -> 앞부분 -> 전체 내용(SHA-256)' 순으로 좁혀서 비교 (훨씬 빠름)"""
    try:
        imgs, jsons = scan()
        every, exts = opt("exact_all_files"), img_ext()
        files = [p for d in imgs for p in imgs[d] if every or p.suffix.lower() in exts]
        job_set(phase="파일 크기 확인 중", total=len(files), done=0, indeterminate=False)
        by_size = defaultdict(list)
        for i, p in enumerate(files):
            if i % 200 == 0:
                job_set(done=i)
            try:
                sz = p.stat().st_size
            except Exception:
                continue
            if sz > 0:
                by_size[sz].append(p)
        cand = [ps for ps in by_size.values() if len(ps) > 1]
        job_set(phase="앞부분 비교 중", total=sum(len(ps) for ps in cand), done=0)

        def _head_hash(item):
            with open(item[1], "rb") as f:
                return hashlib.sha256(f.read(65536)).hexdigest()

        flat = [(gi, p) for gi, ps in enumerate(cand) for p in ps]
        hds = [defaultdict(list) for _ in cand]
        for n, ((gi, p), hv, err) in enumerate(pmap(_head_hash, flat), 1):
            if n % 50 == 0:
                job_set(done=n)
            if not err:
                hds[gi][hv].append(p)
        by_head = [v for hd in hds for v in hd.values() if len(v) > 1]
        job_set(phase="전체 내용 비교 중 (파일을 끝까지 읽는 중)", total=sum(len(v) for v in by_head), done=0)
        sha_cache_load()
        flat = [(gi, p) for gi, ps in enumerate(by_head) for p in ps]
        hss = [defaultdict(list) for _ in by_head]
        for n, ((gi, p), sv, err) in enumerate(pmap(lambda it: sha_cached(it[1]), flat), 1):
            job_set(done=n)
            if not err:
                hss[gi][sv].append(p)
        glist = [v for hs in hss for v in hs.values() if len(v) > 1]
        save_sha_cache()
        glist.sort(key=lambda g: str(sorted(g, key=str)[0]))
        pend = []
        for g in glist:
            rows = []
            for p in sorted(g, key=str):
                try:
                    rows.append([str(p), 0, 0, p.stat().st_size])
                except Exception:
                    pass
            if len(rows) > 1:
                pend.append(rows)
        _finish_scan(pend, "완전 동일만", jsons)
    except Exception as e:
        job_end(error=str(e))
