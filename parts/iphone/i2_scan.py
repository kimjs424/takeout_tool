# [parts/iphone/i2_scan.py] 아이폰 엔진: 읽기 전용 검사 · 중복 묶기(완전 동일 / 같은 촬영)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

IP = dict(files={}, groups=[], targets=[], extra=[], scanned_at=0.0, match_done=False, match_info={}, heif_skipped=0)
IP_CACHE_FILE = BASE / "takeout_iphone_cache.json"
_IPC = dict(meta={}, dh={}, sg={})  # 파일 정보 캐시: 경로 -> [수정시각, 크기, 값]
_ipc_loaded = [False]


def ipc_load():
    with LOCK:
        if not _ipc_loaded[0]:
            _ipc_loaded[0] = True
            try:
                d = json.loads(IP_CACHE_FILE.read_text(encoding="utf-8"))
                _IPC["meta"].update(d.get("meta", {}))
                _IPC["dh"].update(d.get("dh", {}))
                _IPC["sg"].update(d.get("sg", {}))
            except Exception:
                pass


def ipc_save():
    try:
        tmp = IP_CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_IPC), encoding="utf-8")
        tmp.replace(IP_CACHE_FILE)
    except Exception:
        pass


# ------------------------------------------------------------ 직접 입력한 촬영일 (다시 검사해도 유지)
IP_MANUAL_FILE = BASE / "takeout_iphone_manual.json"
IP_MANUAL = {}
_ipm_loaded = [False]


def ipm_load():
    with LOCK:
        if not _ipm_loaded[0]:
            _ipm_loaded[0] = True
            try:
                IP_MANUAL.update({k: float(v) for k, v in json.loads(IP_MANUAL_FILE.read_text(encoding="utf-8")).items()})
            except Exception:
                pass


def ipm_save():
    try:
        tmp = IP_MANUAL_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(IP_MANUAL, ensure_ascii=False), encoding="utf-8")
        tmp.replace(IP_MANUAL_FILE)
    except Exception:
        pass


# ------------------------------------------------------------ 그림 요약 (백업·복사본인지 가려내기용: 16x16 흑백)
def _sig_path(p):
    im = Image.open(p)
    try:
        im.draft("L", (128, 128))
    except Exception:
        pass
    return list(ImageOps.exif_transpose(im).convert("L").resize((16, 16), Image.LANCZOS).getdata())


def _sig_one(r):
    if Image is None or (r["ext"] in HEIC_EXT and not HEIF_OK):
        return None
    c = _IPC["sg"].get(r["p"])
    key = [r["mtime"], r["size"]]
    if c and c[0] == key:
        return c[1]
    v = _sig_path(r["p"])
    _IPC["sg"][r["p"]] = [key, v]
    return v


def _mad(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def _copy_thr():
    try:
        return max(0, min(20, int(opt("ip_copy_diff"))))
    except (TypeError, ValueError, KeyError):
        return 3


def ip_targets(extra):
    """검사할 폴더: 폴더설정의 확인 순서 폴더들 + 추가로 적은 폴더. 서로 포함되면 바깥 폴더만."""
    cand = [C.ROOT / t for t in C.ORDER if (C.ROOT / t).is_dir()]
    cand += [Path(x) for x in extra if Path(x).is_dir()]
    cand = sorted({c.resolve() for c in cand}, key=lambda c: len(c.parts))
    out = []
    for c in cand:
        if not any(o == c or o in c.parents for o in out):
            out.append(c)
    return out


def _json_ts(jp):
    try:
        d = json.loads(Path(jp).read_text(encoding="utf-8"))
        ts = int(d["photoTakenTime"]["timestamp"])
        return float(ts) if ts > 0 else None
    except Exception:
        return None


def _find_json(jm, longj, name):
    keys = image_keys(name)
    for k in keys:
        if k in jm:
            return jm[k]
    for k in keys:
        for jk, jn in longj:
            if k.startswith(jk):
                return jn
    return None


def ip_walk(targets):
    """미디어 파일 목록(아직 파일 안은 읽지 않음). 사진 옆 json·라이브 영상·AAE 도 여기서 알아냄"""
    exts, skipset = ip_media_exts(), skip_json()
    trash = trash_root()
    out = []
    for base in targets:
        for dp, dn, fn in os.walk(base):
            dn[:] = [d for d in dn if Path(dp, d) != trash]
            jm = {json_key(x): x for x in fn if x.lower().endswith(".json") and x.lower() not in skipset}
            longj = [(k, v) for k, v in jm.items() if len(k) >= 40]
            by_stem = defaultdict(set)
            for x in fn:
                s, e = os.path.splitext(x)
                by_stem[s.lower()].add(e.lower())
            for name in fn:
                ext = os.path.splitext(name)[1].lower()
                if ext not in exts:
                    continue
                p = Path(dp) / name
                try:
                    st = p.stat()
                except OSError:
                    continue
                jn = _find_json(jm, longj, name)
                stem = os.path.splitext(name)[0].lower()
                kind = ip_kind(ext)
                out.append(dict(p=str(p), dir=dp, name=name, ext=ext, kind=kind, size=st.st_size, mtime=st.st_mtime,
                                ctime=_birth(st), json=str(Path(dp) / jn) if jn else "",
                                live=kind == "photo" and ext not in (".dng",) and ".mov" in by_stem[stem],
                                aae=".aae" in by_stem[stem], edited=is_edited(name)))
    return out


def _read_one(r):
    ipc_load()
    c = _IPC["meta"].get(r["p"])
    key = [r["mtime"], r["size"], r["json"]]
    if c and c[0] == key:
        return c[1]
    v = dict(meta=media_meta(r["p"]), jts=_json_ts(r["json"]) if r["json"] else None)
    _IPC["meta"][r["p"]] = [key, v]
    return v


def ip_finish(r, v):
    m = v["meta"]
    r.update(make=m["make"], model=m["model"], w=m["w"], h=m["h"], sub=m["sub"], cid=m["cid"], has_exif=m["exif"],
             meta_ts=m["ts"], meta_src=m["ts_src"], jts=v["jts"])
    r["src"] = classify(r)
    r["score"], r["why"] = score_of(r)
    return r


def _ar(r):
    return (max(r["w"], r["h"]) / min(r["w"], r["h"])) if r["w"] and r["h"] else 0.0


def _compat(a, b):
    if a["model"] and b["model"] and a["model"].lower() != b["model"].lower():
        return False
    x, y = _ar(a), _ar(b)
    if x and y and abs(x - y) > 0.03:
        return False
    if a["sub"] and b["sub"] and a["sub"] != b["sub"]:
        return False
    return True


def member_view(r, extra=None):
    t, how, ok = ip_ts(r)
    d = dict(p=r["p"], name=r["name"], dir=r["dir"], size=r["size"], w=r["w"], h=r["h"], src=r["src"],
             srcl=SRC_LABEL.get(r["src"], ""), score=r["score"], why=r["why"], ts=t, tsl=how, tsok=ok,
             google=bool(r["json"]), live=r["live"], edited=r["edited"], kind=r["kind"], ext=r["ext"], sub=r["sub"] or "")
    d.update(extra or {})
    return d


def _mk_group(kind, recs, amb=False, note="", pix=False):
    recs = sorted(recs, key=lambda r: (-r["score"], -r["size"], len(r["p"]), r["p"]))
    keep = recs[0]
    mem = []
    for i, r in enumerate(recs):
        warn = ""
        if i and r["live"] and not keep["live"]:
            warn = "삭제 쪽에만 라이브 영상이 있음"
        mem.append(member_view(r, dict(warn=warn)))
    return dict(id=0, kind=kind, amb=amb, note=note, pix=pix, members=mem)


def ip_build_groups():
    """완전 동일(SHA) 그룹 + 같은 촬영(촬영 시각·카메라·비율이 같고 내용이 다른 것: HEIC↔JPG, 구글 재압축본 등)"""
    files = [r for r in IP["files"].values()]
    groups, used = [], set()
    burst_skip = burst_split = 0
    pend = []
    by_size = defaultdict(list)
    for r in files:
        by_size[r["size"]].append(r)
    cand = [r for rs in by_size.values() if len(rs) > 1 for r in rs if r["size"] > 0]
    job_set(phase=f"완전히 같은 파일 확인 중 · {len(cand):,}개")
    by_sha = defaultdict(list)
    for r, h, err in pmap(lambda x: sha_cached(Path(x["p"])), cand):
        if h:
            by_sha[h].append(r)
    save_sha_cache()
    reps = []
    exact_rep = {}
    for h, rs in by_sha.items():
        if len(rs) > 1:
            g = _mk_group("exact", rs)
            groups.append(g)
            top = next(r for r in rs if r["p"] == g["members"][0]["p"])
            exact_rep.update({x["p"]: top["p"] for x in rs})
    dup_members = set(exact_rep) - set(exact_rep.values())
    # 같은 촬영: 완전 동일 그룹은 대표 1장만 참여
    bucket = defaultdict(list)
    for r in files:
        if r["p"] in dup_members or r["kind"] != "photo" or r["edited"]:
            continue
        t, how, ok = ip_ts(r)
        if t and how in ("EXIF", "구글 json"):
            bucket[int(t)].append(r)
    for t, rs in bucket.items():
        if len(rs) < 2 or len(rs) > 60:
            continue
        par = list(range(len(rs)))

        def find(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                if _compat(rs[i], rs[j]):
                    par[find(i)] = find(j)
        cl = defaultdict(list)
        for i, r in enumerate(rs):
            cl[find(i)].append(r)
        for c in cl.values():
            if len(c) < 2:
                continue
            subs = {x["sub"] for x in c if x["sub"]}
            if len(subs) >= 2:
                pend.append(("multi", c))          # 같은 초 안에 밀리초가 다른 컷(연사)이 섞임
            elif any(not x["sub"] for x in c):
                pend.append(("amb", c))            # 밀리초 없는 사진이 끼어 있음
            else:
                groups.append(_mk_group("shot", c))
    # ---- 밀리초로 가릴 수 없는 묶음은 '그림'으로 가린다: 백업·복사본은 그림이 거의 똑같고, 서로 다른 컷(연사)은 그림이 다르다
    sigs = {}
    if pend and Image is not None:
        mem = {x["p"]: x for _k, c in pend for x in c}
        job_set(phase=f"연사 의심 사진의 그림 비교 중 · {len(mem):,}장")
        for x, sg, err in pmap(_sig_one, list(mem.values())):
            if sg:
                sigs[x["p"]] = sg
        ipc_save()
    thr = _copy_thr()
    for kind, c in pend:
        can = all(x["p"] in sigs for x in c)
        if kind == "multi":
            by_sub = defaultdict(list)
            nosub = [x for x in c if not x["sub"]]
            for x in c:
                if x["sub"]:
                    by_sub[x["sub"]].append(x)
            rescued = set()
            for x in nosub:
                if not can:
                    burst_skip += 1
                    continue
                sc = sorted((min(_mad(sigs[x["p"]], sigs[y["p"]]) for y in lst), k) for k, lst in by_sub.items())
                if sc and sc[0][0] <= thr and (len(sc) == 1 or sc[1][0] - sc[0][0] >= 1.0):
                    by_sub[sc[0][1]].append(x)      # 그 컷의 백업·복사본으로 판단
                    rescued.add(x["p"])
                else:
                    burst_skip += 1                  # 어느 컷의 것인지 확실하지 않음 → 묶지 않음(안전)
            for lst in by_sub.values():
                if len(lst) > 1:
                    pix = any(y["p"] in rescued for y in lst)
                    groups.append(_mk_group("shot", lst, pix=pix, note="밀리초가 없는 사본을 그림 비교로 이 컷의 복사본으로 판단" if pix else ""))
            continue
        if not can:
            groups.append(_mk_group("shot", c, amb=True, note="밀리초 정보도 없고 그림도 비교하지 못했음(HEIC 는 pillow-heif 필요) — 눈으로 확인"))
            continue
        par = list(range(len(c)))

        def find2(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for i in range(len(c)):
            for j in range(i + 1, len(c)):
                if _mad(sigs[c[i]["p"]], sigs[c[j]["p"]]) <= thr:
                    par[find2(i)] = find2(j)
        cl2 = defaultdict(list)
        for i, x in enumerate(c):
            cl2[find2(i)].append(x)
        for lst in cl2.values():
            if len(lst) > 1:
                groups.append(_mk_group("shot", lst, pix=True, note="밀리초 정보는 없지만 그림이 거의 똑같아 백업·복사본으로 판단"))
            else:
                burst_split += 1                     # 그림이 서로 달라 다른 컷(연사)으로 보고 묶지 않음
    keep_match = [g for g in IP["groups"] if g["kind"] == "match"]
    groups += keep_match
    order = {"exact": 0, "shot": 1, "match": 2}
    groups.sort(key=lambda g: (order[g["kind"]], g["members"][0]["dir"], g["members"][0]["name"]))
    for i, g in enumerate(groups, 1):
        g["id"] = i
    IP["groups"] = groups
    IP["burst_skip"] = burst_skip
    IP["burst_split"] = burst_split


def _scan_work(extra):
    try:
        ipc_load()
        tg = ip_targets(extra)
        if not tg:
            return job_end(error="검사할 폴더가 없습니다. [⚙ 폴더설정]을 확인하거나 아래에 폴더를 적으세요.")
        job_set(phase="폴더 훑는 중")
        recs = ip_walk(tg)
        job_set(phase="파일 안의 촬영 정보 읽는 중", indeterminate=False, total=len(recs), done=0)
        files, n = {}, 0
        for r, v, err in pmap(_read_one, recs):
            n += 1
            if v is None:
                v = dict(meta=media_meta(r["p"]), jts=None)
            files[r["p"]] = ip_finish(r, v)
            if n % 50 == 0:
                job_set(done=n)
        ipc_save()
        ipm_load()
        for p_, t_ in IP_MANUAL.items():
            if p_ in files:
                files[p_]["manual_ts"] = t_
        IP.update(files=files, targets=[str(t) for t in tg], extra=list(extra), scanned_at=time.time(),
                  match_done=False, match_info={}, groups=[])
        job_set(indeterminate=True, phase="중복 묶는 중")
        ip_build_groups()
        s = ip_summary()
        job_end(msg=f"검사 완료(읽기만 함): 사진·영상 {s['total']:,}개 · 중복 묶음 {len(IP['groups']):,}개 · 촬영일을 못 찾음 {s['none']:,}개")
    except Exception as e:
        job_end(error=str(e))


def ip_summary():
    fs = list(IP["files"].values())
    src, ext = defaultdict(int), defaultdict(int)
    dates = defaultdict(int)
    for r in fs:
        src[r["src"]] += 1
        ext[r["ext"]] += 1
        t, how, ok = ip_ts(r)
        dates[how or "없음"] += 1
    gk = defaultdict(int)
    for g in IP["groups"]:
        gk["burst" if g.get("amb") else g["kind"]] += 1
    return dict(burst_skip=IP.get("burst_skip", 0), burst_split=IP.get("burst_split", 0),
                burst_pix=sum(1 for g in IP["groups"] if g.get("pix")), manual=sum(1 for r in fs if r.get("manual_ts")), total=len(fs), src=dict(src), ext=dict(sorted(ext.items(), key=lambda kv: -kv[1])), dates=dict(dates),
                none=dates.get("없음", 0), live=sum(1 for r in fs if r["live"]), edited=sum(1 for r in fs if r["edited"]),
                aae=sum(1 for r in fs if r["aae"]), google=sum(1 for r in fs if r["json"]),
                no_json=sum(1 for r in fs if not r["json"]), groups=dict(gk), targets=IP["targets"],
                heic=sum(1 for r in fs if r["ext"] in HEIC_EXT), heif_ok=HEIF_OK,
                scanned_at=IP["scanned_at"], match_done=IP["match_done"], match_info=IP["match_info"])


def p_scan(body):
    extra = [str(x).strip().strip('"') for x in (body.get("extra") or []) if str(x).strip()]
    if not job_begin("ip-scan", "검사 준비 중", indeterminate=True):
        return dict(ok=False, error="다른 작업이 진행 중입니다.")
    _write_settings(dict(ip_last=dict(extra=extra)))
    threading.Thread(target=_scan_work, args=(extra,), daemon=True).start()
    return dict(ok=True)
