# [parts/json/j1_plan.py] json 정리 계획·적용
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)


def _json_facts(p):
    """json 한 개에서 '같은 사진인지 비교할 핵심 정보'를 뽑는다: 제목·촬영시각·위치·사람·설명. 못 읽으면 None"""
    try:
        d = json.loads(Path(p).read_bytes().decode("utf-8"))
        g = d.get("geoData") or {}
        pe = sorted(str(x.get("name", "")) for x in (d.get("people") or []) if isinstance(x, dict))
        return dict(title=d.get("title", ""), taken=str((d.get("photoTakenTime") or {}).get("timestamp", "")),
                    geo=(round(float(g.get("latitude", 0) or 0), 5), round(float(g.get("longitude", 0) or 0), 5)),
                    people=pe, desc=d.get("description", "") or "")
    except Exception:
        return None


def _json_richness(f):
    """정보가 많은 json 일수록 큰 값(남길 json 을 고를 때 사용)"""
    if not f:
        return -1
    return (1 if f["geo"] != (0.0, 0.0) else 0) + (1 if f["people"] else 0) + (1 if f["desc"] else 0) + (1 if f["taken"] else 0)


def _json_name_rank(name):
    """이름이 최신 구글 형식일수록 앞(작은 값): .supplemental-metadata.json → 잘린 .supplemental-… 형식 → 예전 .json"""
    base = name[:-5].lower()
    base = re.sub(r"\(\d+\)$", "", base)
    if base.endswith(".supplemental-metadata"):
        return 0
    return 1 if any(base.endswith(s) for s in SUFFIX_PARTS) else 2


def _json_diff_detail(a, b):
    """정보가 다른 항목을 '이 json 값 ↔ 남길 json 값' 으로 풀어서 보여 준다"""
    def day(f):
        try:
            return time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(f["taken"])))
        except (ValueError, OverflowError, OSError):
            return "없음"
    def geo(f):
        return "없음" if f["geo"] == (0.0, 0.0) else f"{f['geo'][0]},{f['geo'][1]}"
    out = []
    if a["taken"] != b["taken"]:
        out.append(f"촬영일 {day(a)} ↔ {day(b)}")
    if a["geo"] != b["geo"]:
        out.append(f"위치 {geo(a)} ↔ {geo(b)}")
    if a["people"] != b["people"]:
        out.append(f"사람 {', '.join(a['people']) or '없음'} ↔ {', '.join(b['people']) or '없음'}")
    if a["title"] != b["title"]:
        out.append("제목 다름")
    if a["desc"] != b["desc"]:
        out.append("설명 다름")
    return out


def _json_diff_words(a, b):
    out = []
    for key, word in (("taken", "촬영일"), ("geo", "위치"), ("people", "사람"), ("title", "제목"), ("desc", "설명")):
        if a[key] != b[key]:
            out.append(word)
    return out


# ------------------------------------------------------------ json 정리 계획
def scan_json_plan():
    """json 정리 계획을 만든다 (파일은 건드리지 않고 목록만 만듦)"""
    imgs, jsons = scan()
    img_keys = defaultdict(set)        # 폴더 -> 이미지 키 집합
    img_by_key = defaultdict(set)      # 키 -> 이미지가 있는 폴더들
    for d, lst in imgs.items():
        for p in lst:
            for k in image_keys(p.name):
                img_keys[d].add(k)
                img_by_key[k].add(d)
    json_by_key = defaultdict(dict)    # 키 -> {폴더: json 경로}
    for d, m in jsons.items():
        for k, p in m.items():
            json_by_key[k][d] = p

    log, no_json = [], []
    order = lambda x: (rank(x), str(x))

    # ---- 2단계: json 없는 이미지 -> 다른 폴더에서 json 찾기 ----
    moved = copied = 0
    for d in sorted(imgs, key=order):
        for img in imgs[d]:
            keys = image_keys(img.name)
            if any(k in jsons[d] for k in keys):
                continue  # 정상
            done = False
            for k in keys:
                for dd in sorted(json_by_key.get(k, {}), key=order):
                    if dd == d:
                        continue
                    jp = json_by_key[k][dd]
                    dest = d / jp.name
                    if k in img_keys.get(dd, ()):
                        # 그 폴더에 이미지+json 이 둘 다 있음 -> json 을 복사해서 가져옴
                        if dest.exists():
                            log.append(("건너뜀(대상에 같은 이름 존재)", img, jp, dest))
                        else:
                            log.append(("json 복사", img, jp, dest))
                            copied += 1
                            jsons[d][k] = dest
                            json_by_key[k][d] = dest
                        done = True
                        break
                    if dest.exists():
                        log.append(("건너뜀(대상에 같은 이름 존재)", img, jp, dest))
                        done = True
                        break
                    log.append(("json 이동", img, jp, dest))
                    moved += 1
                    del json_by_key[k][dd]
                    del jsons[dd][k]
                    jsons[d][k] = dest
                    json_by_key[k][d] = dest
                    done = True
                    break
                if done:
                    break
            if not done:
                no_json.append(img)
                log.append(("json 어디에도 없음", img, "", ""))

    # ---- 4단계: 이미지 없는 json -> 휴지통 ----
    trashed = held = 0
    for d in sorted(list(jsons), key=order):
        for k, jp in list(jsons[d].items()):
            if k in img_keys.get(d, ()):
                continue
            # 다른 곳에 이미지가 있는데 json 이 없는 경우는 보류(안전장치)
            elsewhere = [x for x in img_by_key.get(k, ()) if k not in jsons.get(x, {})]
            if elsewhere:
                log.append(("보류(다른 폴더 이미지에 json 없음)", "", jp, ""))
                held += 1
                continue
            log.append(("휴지통(예정)", "", jp, ""))
            trashed += 1

    # ---- 5단계: 같은 사진에 붙은 json 이 2개 이상 -> 1개만 남기고 나머지는 삭제 대기함으로 ----
    # (scan() 은 사진 하나에 json 이 여러 개여도 마지막 것 하나만 기억하므로, 남는 것들은 JSON_DUPS 에 따로 모아 둠)
    if JSON_DUPS:
        img_of = {}
        for d, lst in imgs.items():
            for p in lst:
                for k in image_keys(p.name):
                    if (d, k) in JSON_DUPS:
                        img_of.setdefault((d, k), p)
        for (d, k), members in sorted(JSON_DUPS.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
            if k not in img_keys.get(d, ()):
                # 사진이 없는 json: 마지막 하나는 위 4단계가 이미 처리했으니, 같은 사진의 나머지 json 도 같은 방식으로 처리
                prim = jsons.get(d, {}).get(k)
                if prim is None or prim not in members:
                    continue                  # 그 json 이 2단계에서 다른 폴더로 옮겨졌으면 건드리지 않음
                elsewhere = [x for x in img_by_key.get(k, ()) if k not in jsons.get(x, {})]
                for m in sorted(members, key=lambda x: x.name):
                    if m != prim:
                        log.append(("보류(다른 폴더 이미지에 json 없음)" if elsewhere else "휴지통(예정)", "", m, ""))
                continue
            facts = {m: _json_facts(m) for m in members}

            def best(m):                      # 남길 json: 정보가 가장 많은 것 → 최신 구글 이름 형식 → 더 최근에 수정된 것
                try:
                    mt = m.stat().st_mtime
                except OSError:
                    mt = 0
                return (-_json_richness(facts[m]), _json_name_rank(m.name), -mt, m.name)
            keeper = min(members, key=best)
            kf = facts[keeper]
            for m in sorted(members, key=lambda x: x.name):
                if m == keeper:
                    continue
                mf = facts[m]
                same = kf is not None and mf is not None and not _json_diff_words(kf, mf)
                log.append((DUPJ if same else DUPJ_CHK, img_of.get((d, k), ""), m, keeper))

    return log


PLAN = []


def meta(jp):
    try:
        with open(jp, encoding="utf-8") as f:
            d = json.load(f)
        return d.get("title", ""), d.get("photoTakenTime", {}).get("formatted", "")
    except Exception:
        return "", ""


# ------------------------------------------------------------ json 정리 계획
def build_plan():
    def work():
        rows = []
        for i, (act, im, jp, dest) in enumerate(scan_json_plan()):
            title, taken = meta(jp) if jp else ("", "")
            if act == DUPJ_CHK:
                a, b = _json_facts(jp), _json_facts(dest)
                title = ("다른 항목 (이 json ↔ 남길 json): " + " / ".join(_json_diff_detail(a, b))) if a and b else "json 을 읽을 수 없음"
            rows.append(dict(id=i, action=act, image=str(im), json=str(jp),
                             dest=str(dest), title=title, taken=taken, status=""))
        PLAN[:] = rows
        todo = sum(1 for r in rows if r["action"] in actionable())
        return f"스캔 완료: 적용할 작업 {todo}건 (전체 {len(rows)}건)"

    return run_job("plan", "폴더 스캔 중 (파일이 많으면 시간이 걸립니다)", work, indeterminate=True)


def apply_plan(ids):
    ids = [i for i in ids if isinstance(i, int) and 0 <= i < len(PLAN)]

    def work():
        b = Batch("json 정리")
        ok = fail = 0
        try:
            for n, i in enumerate(ids, 1):
                r = PLAN[i]
                if r["action"] in actionable() and not r["status"]:
                    if r["action"] == "json 이동":
                        good, msg = op_move(b, r["json"], r["dest"])
                    elif r["action"] == "json 복사":
                        good, msg = op_copy(b, r["json"], r["dest"])
                    else:
                        good, msg = op_trash(b, r["json"], "json")
                    r["status"] = "완료" if good else msg
                    ok += good
                    fail += not good
                job_set(done=n, ok=ok, fail=fail)
        finally:
            b.finish()
        return f"json 정리 {ok}건 완료" + (f", 실패 {fail}건" if fail else "")

    return run_job("apply", "json 정리 적용 중", work, total=len(ids))
