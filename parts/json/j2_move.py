# [parts/json/j2_move.py] 연도별/단일 폴더 이동
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ------------------------------------------------------------ 폴더 이동 (연도별 자동 짝 맞추기 / 단일 폴더)
YEAR_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
MOVE = dict(pairs=[], mode="parent", src="", dst="")
MOVE_DONE_ACTIONS = ("이동", "번호 붙여 이동", "삭제대기(같은 내용)")


def year_of(name):
    m = YEAR_RE.search(name)
    return m.group(1) if m else None


def _year_map(root):
    out = defaultdict(list)
    for q in sorted(Path(root).iterdir(), key=lambda x: x.name.lower()):
        try:
            if q.is_dir() and year_of(q.name):
                out[year_of(q.name)].append(q)
        except OSError:
            pass
    return out


def _same_file(a, b):
    try:
        if a.stat().st_size != b.stat().st_size:
            return False
        return sha_cached(a) == sha_cached(b)
    except Exception:
        return False


def _numbered(name, n):
    m = re.match(r"^(.*)\((\d+)\)(\.[^.]+)$", name)
    if m:
        return f"{m.group(1)}({n}){m.group(3)}"
    stem, dot, ext = name.rpartition(".")
    return f"{stem}({n}){dot}{ext}" if dot else f"{name}({n})"


def _numbered_json(name, n):
    base = name[:-5]
    m = re.match(r"^(.*)\((\d+)\)$", base)
    if m:
        base = m.group(1)
    return f"{base}({n}).json"


def _year_of_path(p):
    """출발 폴더(또는 그 상위 폴더) 이름에서 가장 가까운 연도를 찾는다"""
    for q in [p, *p.parents]:
        y = year_of(q.name)
        if y:
            return y
    return None


def _tagged(name, tag):
    stem, dot, ext = name.rpartition(".")
    return f"{stem}_{tag}{dot}{ext}" if dot else f"{name}_{tag}"


def _tagged_pair(f, pj, tag):
    """사진 이름에 꼬리표(연도)를 붙인 새 이름과, 짝 json 의 새 이름들. 짝이 안 맞게 되면 None(번호 방식으로 대신 처리)"""
    nm = _tagged(f.name, tag)
    out = []
    for j in pj:
        if not j.name.lower().startswith(f.name.lower()):
            return None
        nj = nm + j.name[len(f.name):]
        if json_key(nj) not in image_keys(nm):
            return None
        out.append((j, nj))
    return nm, out


def _plan_dir(S, D, rows, planned, o, only=None):
    """폴더 하나(S)의 파일을 D 로 옮기는 계획. 사진과 짝이 되는 json 은 같이 움직이고, 이름이 겹치면 o 의 규칙을 따름"""
    try:
        entries = [f for f in S.iterdir() if f.is_file()]
    except OSError:
        return
    skipset = skip_json()
    media = sorted((f for f in entries if f.suffix.lower() != ".json" and (only is None or f.name in only)), key=lambda f: f.name.lower())
    jsons = [f for f in entries if f.suffix.lower() == ".json" and f.name.lower() not in skipset] if o["json"] else []
    used = set()
    trash_same = o["same"] == SAME_CHOICES[1]

    def add(kind, action, s, d=""):
        try:
            size = s.stat().st_size
        except OSError:
            size = 0
        rows.append(dict(kind=kind, action=action, src=str(s), dst=str(d), size=size))

    def taken(p):
        return str(p) in planned or p.exists()

    def jmove(j, dj):
        if not taken(dj):
            add("json", "이동", j, dj)
            planned.add(str(dj))
        elif dj.exists() and _same_file(j, dj):
            add("json", "삭제대기(같은 내용)" if trash_same else "건너뜀(같은 내용)", j)
        else:
            add("json", "건너뜀(이름 겹침)", j)

    for f in media:
        keys = image_keys(f.name)
        pj = [j for j in jsons if j not in used and json_key(j.name) in keys]
        used.update(pj)
        t = D / f.name
        if not taken(t):
            add("사진", "이동", f, t)
            planned.add(str(t))
            for j in pj:
                jmove(j, D / j.name)
        elif t.exists() and _same_file(f, t):
            add("사진", "삭제대기(같은 내용)" if trash_same else "건너뜀(같은 내용)", f)
            for j in pj:
                jmove(j, D / j.name)
        elif o["diff"] == DIFF_CHOICES[1]:
            add("사진", "건너뜀(이름 겹침)", f)
            for j in pj:
                add("json", "건너뜀(이름 겹침)", j)
        else:
            tg = None
            if o["diff"] == DIFF_CHOICES[2]:
                yr = _year_of_path(S)
                tg = _tagged_pair(f, pj, yr) if yr else None      # 연도를 못 찾거나 짝이 안 맞으면 번호 방식으로
            n = 0 if tg else 1
            while True:
                if tg:
                    nm0, jl = tg
                    nt = D / (nm0 if n == 0 else _numbered(nm0, n))
                    jn = [(j, D / (nj if n == 0 else _numbered_json(nj, n))) for j, nj in jl]
                else:
                    nt = D / _numbered(f.name, n)
                    jn = [(j, D / _numbered_json(j.name, n)) for j in pj]
                if not taken(nt) and all(not taken(x) for _, x in jn):
                    break
                n += 1
            add("사진", "번호 붙여 이동", f, nt)
            planned.add(str(nt))
            for j, x in jn:
                add("json", "번호 붙여 이동", j, x)
                planned.add(str(x))
    for j in jsons:
        if j not in used and only is None:
            jmove(j, D / j.name)


MOVE_BASES = ("taken", "mtime", "ctime")
MOVE_BASE_NAME = {"taken": "촬영", "mtime": "수정", "ctime": "만든"}


def _plausible_year(ts):
    try:
        y = datetime.fromtimestamp(ts).year
    except (OverflowError, OSError, ValueError):
        return None
    return y if 1990 <= y <= datetime.now().year + 1 else None


def move_date_of(p, jmap, longj, bases):
    """사진의 연도를 정할 날짜: 1.촬영날짜(json → EXIF) 2.수정날짜 3.만든날짜 (켜 둔 것만, 순서대로). (시각, 기준이름) 또는 (None, '')"""
    name = p.name
    ext = p.suffix.lower()
    try:
        st = p.stat()
    except OSError:
        return None, ""
    for b in bases:
        ts = None
        if b == "taken":
            jn = _find_json(jmap, longj, name)
            ts = _json_date(p.parent / jn) if jn else None
            if ts and _plausible_year(ts):
                return ts, "촬영(json)"
            ts = None
            if Image is not None and ext in EXIF_EXT:
                ts = _exif_date(p)
            elif ext in META_EXT:
                ts = media_ts(p)
            if ts and _plausible_year(ts):
                return ts, "촬영(EXIF)"
        elif b == "mtime":
            if _plausible_year(st.st_mtime):
                return st.st_mtime, "수정"
        elif b == "ctime":
            c = _birth(st)
            if c is not None and _plausible_year(c):
                return c, "만든"
    return None, ""


def _plan_undated(src, dst, o, pairs):
    """연도가 이름에 없는 폴더의 사진을 날짜(촬영→수정→만든)의 연도로 도착의 연도 폴더에 나눠 담는 계획"""
    dm = _year_map(dst)
    media_ext = img_ext() | MEDIA_EXTRA
    skipset = skip_json()
    S = Path(src)
    by_year = defaultdict(lambda: dict(dirs=defaultdict(set), basis=defaultdict(int)))
    n = skipped_year = nodate = 0
    walker = os.walk(S) if o["recursive"] else [(str(S), [], os.listdir(S))]
    for dp, dn, fn in walker:
        rel = Path(dp).relative_to(S).parts
        if any(year_of(x) for x in rel) or year_of(S.name):
            skipped_year += sum(1 for x in fn if os.path.splitext(x)[1].lower() in media_ext)
            continue
        jmap = {json_key(x): x for x in fn if x.lower().endswith(".json")}
        longj = [(k, v) for k, v in jmap.items() if len(k) >= 40]
        for name in sorted(fn):
            if os.path.splitext(name)[1].lower() not in media_ext or name.lower() in skipset:
                continue
            n += 1
            if n % 100 == 0:
                job_set(phase=f"사진 날짜 확인 중 · {n:,}개")
            ts, how = move_date_of(Path(dp) / name, jmap, longj, o["bases"])
            if ts is None:
                nodate += 1
                continue
            y = datetime.fromtimestamp(ts).year
            by_year[y]["dirs"][dp].add(name)
            by_year[y]["basis"][how] += 1
    for y in sorted(by_year):
        info = by_year[y]
        note = " · ".join(f"{k} {v:,}" for k, v in info["basis"].items())
        p = dict(label=f"{y}년", src=str(S), dst="", status="ok", note=note)
        ys = dm.get(str(y), [])
        if len(ys) == 1:
            p["dst"] = str(ys[0])
        elif not ys and o["create"]:
            p["dst"] = str(Path(dst) / f"{y}년의 사진")
            p["note"] = "도착에 새로 만듦 · " + note
        elif not ys:
            p.update(status="skip", note="도착에 해당 연도 폴더가 없어 건너뜀")
        else:
            p.update(status="skip", note="같은 연도 폴더가 여러 개라 건너뜀")
        pairs.append(p)
        p["i"], p["rows"] = len(pairs) - 1, []
        if p["status"] != "ok":
            continue
        planned = set()
        for dp, names in sorted(info["dirs"].items()):
            _plan_dir(Path(dp), Path(p["dst"]), p["rows"], planned, o, only=names)
    extra = []
    if skipped_year:
        extra.append(f"이름에 연도가 있는 폴더의 사진 {skipped_year:,}개는 건너뜀")
    if nodate:
        extra.append(f"날짜를 정할 수 없는 사진 {nodate:,}개는 건너뜀")
    return extra


def _move_plan_work(mode, src, dst, o):
    try:
        pairs = []
        extra = []
        if mode == "undated":
            extra = _plan_undated(src, dst, o, pairs)
        elif mode == "parent":
            sm, dm = _year_map(src), _year_map(dst)
            for y in sorted(set(sm) | set(dm)):
                p = dict(label=f"{y}년", src="", dst="", status="ok", note="")
                if y in sm and y in dm:
                    if len(sm[y]) == 1 and len(dm[y]) == 1:
                        p.update(src=str(sm[y][0]), dst=str(dm[y][0]))
                    else:
                        p.update(status="skip", note="같은 연도 폴더가 여러 개라 건너뜀 (단일 폴더 기준으로 이동하세요)")
                elif y in sm:
                    if o["create"] and len(sm[y]) == 1:
                        p.update(src=str(sm[y][0]), dst=str(Path(dst) / sm[y][0].name), note="도착에 새로 만듦")
                    else:
                        p.update(src=str(sm[y][0]), status="skip", note="도착에 해당 연도 폴더가 없어 건너뜀")
                else:
                    p.update(dst=str(dm[y][0]), status="skip", note="출발에 해당 연도 폴더가 없음")
                pairs.append(p)
        else:
            pairs.append(dict(label=f"{Path(src).name} → {Path(dst).name}", src=src, dst=dst, status="ok", note=""))
        for i, p in enumerate(pairs):
            if mode == "undated":
                break
            p["i"], p["rows"] = i, []
            if p["status"] != "ok":
                continue
            job_set(phase=f"이동 계획 만드는 중 · {p['label']}")
            S, D, planned = Path(p["src"]), Path(p["dst"]), set()
            if o["recursive"]:
                for dp, _dn, _fn in os.walk(S):
                    _plan_dir(Path(dp), D / Path(dp).relative_to(S), p["rows"], planned, o)
            else:
                _plan_dir(S, D, p["rows"], planned, o)
        MOVE.update(pairs=pairs, mode=mode, src=src, dst=dst)
        todo = sum(1 for p in pairs for r in p["rows"] if r["action"] in MOVE_DONE_ACTIONS)
        job_end(msg=f"이동 계획 완료: 이동할 파일 {todo:,}개 (연도/폴더 {sum(1 for p in pairs if p['status'] == 'ok')}개)" + ("".join(" · " + x for x in extra)))
    except Exception as e:
        job_end(error=str(e))


def move_plan_start(body):
    mode = body.get("mode") if body.get("mode") in ("single", "undated") else "parent"
    src, dst = str(body.get("src", "")).strip().strip('"'), str(body.get("dst", "")).strip().strip('"')
    if not Path(src).is_dir() or not Path(dst).is_dir():
        return "출발 폴더와 도착 폴더를 모두 올바르게 지정하세요."
    s, d = Path(src).resolve(), Path(dst).resolve()
    if s == d:
        return "출발 폴더와 도착 폴더가 같습니다."
    if d in s.parents or s in d.parents:
        if mode == "parent" or (body.get("recursive") and mode != "undated"):
            return "한 폴더가 다른 폴더 안에 들어 있으면 이 방식으로는 이동할 수 없습니다."
    o = dict(json=bool(body.get("json")), recursive=bool(body.get("recursive")), create=bool(body.get("create")),
             same=body.get("same") if body.get("same") in SAME_CHOICES else SAME_CHOICES[0],
             diff=body.get("diff") if body.get("diff") in DIFF_CHOICES else DIFF_CHOICES[0],
             bases=[b for b in MOVE_BASES if b in (body.get("bases") or MOVE_BASES)])
    if mode == "undated" and not o["bases"]:
        return "연도를 정할 날짜 기준(촬영·수정·만든)을 하나 이상 선택하세요."
    if not job_begin("move-plan", "이동 계획 만드는 중", indeterminate=True):
        return "다른 작업이 진행 중입니다."
    MOVE["pairs"] = []
    _write_settings(dict(move_last=dict(mode=mode, src=src, dst=dst)))
    threading.Thread(target=_move_plan_work, args=(mode, src, dst, o), daemon=True).start()
    return ""


def move_summary():
    out = []
    for p in MOVE["pairs"]:
        cnt, size = defaultdict(int), 0
        for r in p["rows"]:
            cnt[(r["kind"], r["action"])] += 1
            if r["action"] in ("이동", "번호 붙여 이동"):
                size += r["size"]
        c = lambda act, kind=None: sum(v for (k, a), v in cnt.items() if a.startswith(act) and (kind is None or k == kind))
        out.append(dict(i=p["i"], label=p["label"], src=p["src"], dst=p["dst"], status=p["status"], note=p["note"],
                        move=c("이동", "사진"), numbered=c("번호 붙여", "사진"), same=c("건너뜀(같은", "사진") + c("삭제대기", "사진"),
                        trash=c("삭제대기", "사진"), conflict=c("건너뜀(이름", "사진"), jsons=sum(1 for r in p["rows"] if r["kind"] == "json" and r["action"] in ("이동", "번호 붙여 이동")),
                        bytes=size))
    return out


def op_move_file(b, src, dst):
    return _file_op(b, "폴더 이동", shutil.move, src, dst, mkdir=True)


def move_apply_start(idx):
    want = {int(i) for i in idx}
    pairs = [p for p in MOVE["pairs"] if p["i"] in want and p["status"] == "ok"]
    rows = [r for p in pairs for r in p["rows"] if r["action"] in MOVE_DONE_ACTIONS]
    if not rows:
        return "none"
    if not job_begin("move", "폴더 이동 중", total=len(rows)):
        return False

    def work():
        b = Batch("폴더 이동")
        ok = fail = 0
        try:
            for n, r in enumerate(rows, 1):
                if r["action"] == "삭제대기(같은 내용)":
                    good, _m = op_trash(b, r["src"], "이미지" if r["kind"] == "사진" else "json")
                else:
                    good, _m = op_move_file(b, r["src"], r["dst"])
                ok += 1 if good else 0
                fail += 0 if good else 1
                if n % 20 == 0 or n == len(rows):
                    job_set(done=n, ok=ok, fail=fail)
            b.finish()
            save_sha_cache()
            for p in pairs:
                p["status"], p["note"] = "done", "이동 완료"
            job_end(msg=f"폴더 이동 {ok:,}건 완료" + (f", 실패 {fail:,}건" if fail else ""))
        except Exception as e:
            b.finish()
            job_end(error=str(e))

    threading.Thread(target=work, daemon=True).start()
    return True
