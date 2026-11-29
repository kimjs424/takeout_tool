# [parts/iphone/i3_match.py] 아이폰 엔진: 카톡·정보 없는 사진의 '원본' 찾기 (그림 지문 비교)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
# 촬영일이 없는 사진(카톡 저장본 등)을, 촬영일이 있는 사진 중 '같은 그림'과 짝지어 줍니다. 화질·크기가 달라도 찾습니다.
# 짝이 나오면 ① 중복 묶음(남길 1장 추천)으로 보여 주고 ② 그 원본의 촬영일을 이 사진의 촬영일로 빌려 씁니다.


def _dhash_path(p):
    im = Image.open(p)
    try:
        im.draft("L", (128, 128))
    except Exception:
        pass
    im = ImageOps.exif_transpose(im).convert("L").resize((9, 8), Image.LANCZOS)
    px = list(im.getdata())
    bits = 0
    for r in range(8):
        for c in range(8):
            bits = (bits << 1) | (1 if px[r * 9 + c] > px[r * 9 + c + 1] else 0)
    return bits


def _hash_one(r):
    c = _IPC["dh"].get(r["p"])
    key = [r["mtime"], r["size"]]
    if c and c[0] == key:
        return c[1]
    h = _dhash_path(r["p"])
    _IPC["dh"][r["p"]] = [key, h]
    return h


def _pop(x):
    return bin(x).count("1")


def _match_work(thr):
    try:
        if Image is None:
            return job_end(error="Pillow 가 필요합니다.  py -m pip install pillow")
        ipc_load()
        fs = [r for r in IP["files"].values() if r["kind"] == "photo"]
        skipped = 0
        usable = []
        for r in fs:
            if r["ext"] in HEIC_EXT and not HEIF_OK:
                skipped += 1
            else:
                usable.append(r)
        queries = [r for r in usable if not ip_ts(r)[2]]
        cands = [r for r in usable if ip_ts(r)[2] and r["src"] != "kakao"]
        allr = queries + cands
        job_set(phase="그림 지문 만드는 중", indeterminate=False, total=len(allr), done=0)
        hs, n = {}, 0
        for r, h, err in pmap(_hash_one, allr):
            n += 1
            if h is not None:
                hs[r["p"]] = h
            if n % 50 == 0:
                job_set(done=n)
        ipc_save()
        job_set(indeterminate=True, phase="원본 찾는 중")
        cl = [r for r in cands if r["p"] in hs]
        bands = [defaultdict(list) for _ in range(8)]
        for i, r in enumerate(cl):
            h = hs[r["p"]]
            for b in range(8):
                bands[b][(h >> (8 * b)) & 255].append(i)
        for r in IP["files"].values():
            r.pop("inherit_ts", None)
        gmap = defaultdict(list)
        for q in queries:
            hq = hs.get(q["p"])
            if hq is None:
                continue
            seen, best = set(), None
            for b in range(8):
                for ci in bands[b].get((hq >> (8 * b)) & 255, ())[:4000]:
                    if ci in seen:
                        continue
                    seen.add(ci)
                    c = cl[ci]
                    d = _pop(hq ^ hs[c["p"]])
                    if d <= thr:
                        x, y = _ar(q), _ar(c)
                        if x and y and abs(x - y) > 0.05:
                            continue
                        if best is None or (d, -c["score"]) < (best[0], -cl[best[1]]["score"]):
                            best = (d, ci)
            if best:
                gmap[cl[best[1]]["p"]].append(q)
        groups = [g for g in IP["groups"] if g["kind"] != "match"]
        matched = 0
        for cp, qs in gmap.items():
            c = IP["files"][cp]
            t = ip_ts(c)[0]
            for q in qs:
                q["inherit_ts"] = t
                matched += 1
            groups.append(_mk_group("match", [c] + qs, note="그림이 같은 원본과 짝지음(화질·크기는 달라도 됨)"))
        order = {"exact": 0, "shot": 1, "match": 2}
        groups.sort(key=lambda g: (order[g["kind"]], g["members"][0]["dir"], g["members"][0]["name"]))
        for i, g in enumerate(groups, 1):
            g["id"] = i
        IP["groups"] = groups
        IP["match_done"] = True
        IP["match_info"] = dict(queries=len(queries), matched=matched, orphan=len(queries) - matched, heif_skipped=skipped, thr=thr)
        job_end(msg=f"원본 찾기 완료: 날짜 없는 사진 {len(queries):,}장 중 {matched:,}장의 원본을 찾음 · 못 찾은 {len(queries) - matched:,}장은 유일본일 수 있어 그대로 둠"
                    + (f" · HEIC {skipped:,}장은 pillow-heif 가 없어 비교하지 못함" if skipped else ""))
    except Exception as e:
        job_end(error=str(e))


def p_match(body):
    if not IP["files"]:
        return dict(ok=False, error="먼저 [읽기 전용 검사]를 실행하세요.")
    try:
        thr = max(0, min(7, int(opt("ip_match_dist"))))
    except (TypeError, ValueError, KeyError):
        thr = 6
    if not job_begin("ip-match", "원본 찾기 준비 중", indeterminate=True):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")
    threading.Thread(target=_match_work, args=(thr,), daemon=True).start()
    return dict(ok=True)
