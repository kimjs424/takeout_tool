# [parts/viewer/v3_query.py] 조회: 필터·목록·년월일·사람·지역·폴더·지도 묶음·이 날의 사진
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

SORTS = {"new": "taken DESC, id DESC", "old": "taken ASC, id ASC", "name": "name COLLATE NOCASE ASC, id ASC"}


def _esc(s):
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _like(s):
    return "%" + _esc(s) + "%"


def _i(qs, k):
    try:
        return int(qs.get(k, [""])[0])
    except ValueError:
        return None


def build_where(qs, skip=()):
    """주소의 조건들(y m d person place folder fav kind nodate nogeo nojson bbox tag q from to md)을 SQL 조건으로"""
    g = lambda k: (qs.get(k, [""])[0] or "").strip()
    cond, args = [], []
    for k in ("y", "m", "d"):
        if k not in skip and _i(qs, k) is not None:
            cond.append(f"{k}=?")
            args.append(_i(qs, k))
    if g("md") and len(g("md")) == 4 and g("md").isdigit():
        cond.append("m=? AND d=?")
        args += [int(g("md")[:2]), int(g("md")[2:])]
    if g("from").isdigit():
        cond.append("ymd>=?")
        args.append(int(g("from")))
    if g("to").isdigit():
        cond.append("ymd<=?")
        args.append(int(g("to")))
    if g("person"):
        cond.append("id IN (SELECT pid FROM v_people WHERE person=?)")
        args.append(g("person"))
    if g("place"):
        cond.append("pkey=?")
        args.append(g("place"))
    if g("folder"):
        cond.append("(folder=? OR folder LIKE ? ESCAPE '\\')")
        args += [g("folder"), _esc(g("folder")) + "/%"]
    if g("fav") == "1":
        cond.append("fav=1")
    if g("kind") in ("photo", "video"):
        cond.append("kind=?")
        args.append(g("kind"))
    if g("nodate") == "1":
        cond.append("dsrc IN ('mtime','파일명')")
    if g("nogeo") == "1":
        cond.append("lat IS NULL")
    if g("hasgeo") == "1":
        cond.append("lat IS NOT NULL")
    if g("nojson") == "1":
        cond.append("jpath IS NULL")
    if g("bbox") and "bbox" not in skip:
        try:
            s, w, n, e = [float(x) for x in g("bbox").split(",")]
            cond.append("lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?")
            args += [min(s, n), max(s, n), min(w, e), max(w, e)]
        except ValueError:
            pass
    if g("tag"):
        cond.append("id IN (SELECT pid FROM tags WHERE tag=?)")
        args.append(g("tag"))
    for t in g("q").lower().split():            # 낱말마다 모두 맞아야 함 (파일명·제목·설명·사람·폴더·지역·AI 태그)
        like = _like(t)
        cond.append("(search LIKE ? ESCAPE '\\' OR LOWER(IFNULL(place,'')) LIKE ? ESCAPE '\\' "
                    "OR id IN (SELECT pid FROM tags WHERE LOWER(tag) LIKE ? ESCAPE '\\') "
                    "OR id IN (SELECT pid FROM v_people WHERE LOWER(person) LIKE ? ESCAPE '\\'))")
        args += [like, like, like, like]
    return (" WHERE " + " AND ".join(f"({c})" for c in cond)) if cond else "", args


PHOTO_COLS = "id,name,kind,taken,ymd,fav,w,h,lat,lon,dsrc"


def g_photos(qs):
    where, args = build_where(qs)
    off = max(0, _i(qs, "offset") or 0)
    lim = min(500, max(1, _i(qs, "limit") or opt("viewer_page_size")))
    order = SORTS.get(qs.get("sort", ["new"])[0], SORTS["new"])
    heavy = bool((qs.get("q", [""])[0] or "").strip() or qs.get("nodate") or qs.get("nogeo") or qs.get("nojson"))
    if heavy and order.startswith("taken"):
        # 조건이 색인으로 좁혀지지 않는 검색은 'taken 색인 순서로 하나씩 확인'하는 계획이 훨씬 느려서(50만 장에서 약 1초) 정렬 색인을 못 쓰게 함
        order = order.replace("taken", "(taken+0)", 1)
    try:
        known = int(qs.get("total", [""])[0])
    except ValueError:
        known = None
    if heavy and off == 0:
        try:                                          # 개수와 첫 페이지를 한 번에 (표를 두 번 훑지 않음)
            rs = rows(f"SELECT {PHOTO_COLS}, COUNT(*) OVER () AS _t FROM photos{where} ORDER BY {order} LIMIT ?", args + [lim])
            total = rs[0]["_t"] if rs else 0
            for r in rs:
                r.pop("_t", None)
            return dict(total=total, offset=0, items=rs)
        except sqlite3.OperationalError:              # 오래된 SQLite(3.25 미만)면 두 번에 나눠서
            pass
    total = known if (off > 0 and known is not None and known >= 0) else one(f"SELECT COUNT(*) n FROM photos{where}", args)["n"]
    items = rows(f"SELECT {PHOTO_COLS} FROM photos{where} ORDER BY {order} LIMIT ? OFFSET ?", args + [lim, off])
    return dict(total=total, offset=off, items=items)


def g_pos(qs):
    """사진 하나가 현재 조건·정렬의 몇 번째인지 (지도·검색에서 해당 위치로 이동할 때)"""
    pid = _i(qs, "id")
    where, args = build_where(qs)
    order = qs.get("sort", ["new"])[0]
    r = one("SELECT taken, id FROM photos WHERE id=?", (pid,))
    if not r:
        return dict(pos=None)
    cmp = ">" if order == "old" else "<"
    extra = f"(taken {cmp} ? OR (taken = ? AND id {cmp} ?))"
    w = (where + " AND " if where else " WHERE ") + extra
    return dict(pos=one(f"SELECT COUNT(*) n FROM photos{w}", args + [r["taken"], r["taken"], r["id"]])["n"])


def g_photo(qs):
    r = one("SELECT * FROM photos WHERE id=?", (_i(qs, "id"),))
    if not r:
        return 404, dict(error="없는 사진입니다."), "application/json", None
    r.pop("search", None)
    r["people"] = [x["person"] for x in rows("SELECT person FROM v_people WHERE pid=?", (r["id"],))]
    r["tags"] = [x["tag"] for x in rows("SELECT tag FROM tags WHERE pid=? ORDER BY score DESC", (r["id"],))]
    return r


def g_years(qs):
    where, args = build_where(qs, skip=("y", "m", "d"))
    rs = rows(f"SELECT y, m, COUNT(*) n FROM photos{where} GROUP BY y, m ORDER BY y DESC, m DESC", args)
    out = {}
    for r in rs:
        o = out.setdefault(r["y"], dict(y=r["y"], n=0, months=[]))
        o["n"] += r["n"]
        o["months"].append(dict(m=r["m"], n=r["n"]))
    return list(out.values())


def g_days(qs):
    where, args = build_where(qs, skip=("d",))
    rs = rows(f"SELECT d, COUNT(*) n, MAX(id) cover FROM photos{where} GROUP BY d ORDER BY d", args)
    return rs


def g_people(qs):
    """json 의 사람 + 얼굴 분류로 이름을 붙인 사람(합쳐서). face = 둥근 대표 얼굴 사진(얼굴 분류로 만든 사람만)
    사람마다 따로 묻지 않고 한 번에 묶어서 계산 (50만 장·사람 12명 기준 약 1.2초 → 0.2초대)"""
    agg = rows("SELECT vp.person person, COUNT(DISTINCT vp.pid) n, MIN(ph.y) y0, MAX(ph.y) y1 "
               "FROM v_people vp JOIN photos ph ON ph.id=vp.pid GROUP BY vp.person")
    cov = {r["person"]: r["cover"] for r in rows(
        "SELECT vp.person person, ph.id cover, MAX(ph.taken) mt FROM v_people vp JOIN photos ph ON ph.id=vp.pid GROUP BY vp.person")}
    face = {r["name"]: r["face"] for r in rows(
        "SELECT c.name name, f.id face, MAX(f.score*f.w*f.h) q FROM faces f JOIN fclusters c ON c.cid=f.cluster "
        "WHERE c.name<>'' AND c.hidden=0 GROUP BY c.name")}
    out = [dict(person=r["person"], n=r["n"], cover=cov.get(r["person"]), y0=r["y0"], y1=r["y1"], face=face.get(r["person"])) for r in agg]
    return sorted(out, key=lambda r: (-r["n"], r["person"]))


def g_places(qs):
    q = (qs.get("q", [""])[0] or "").strip().lower()
    rs = rows("SELECT p.pkey, COUNT(*) n, AVG(p.lat) lat, AVG(p.lon) lon, MAX(p.id) cover, "
              "pl.name name, pl.src src FROM photos p LEFT JOIN places pl ON pl.pkey=p.pkey "
              "WHERE p.pkey IS NOT NULL GROUP BY p.pkey ORDER BY n DESC LIMIT 800")
    if q:
        rs = [r for r in rs if q in (r["name"] or "").lower() or q in r["pkey"]]
    return rs


def g_folders(qs):
    return rows("SELECT folder, COUNT(*) n, MAX(id) cover, MIN(ymd) d0, MAX(ymd) d1 FROM photos "
                "GROUP BY folder ORDER BY folder COLLATE NOCASE")


def g_map(qs):
    """보이는 지도 범위의 사진을 '확대 정도에 맞게' 묶어서 돌려줌 (수만 장이어도 점은 수백 개)"""
    where, args = build_where(qs, skip=("bbox",))
    where = (where + " AND " if where else " WHERE ") + "lat IS NOT NULL"
    try:
        z = max(0, min(20, int(float(qs.get("zoom", ["5"])[0]))))
    except ValueError:
        z = 5
    b = (qs.get("bbox", [""])[0] or "")
    try:
        s, w, n, e = [float(x) for x in b.split(",")]
        where += " AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?"
        args = args + [min(s, n), max(s, n), min(w, e), max(w, e)]
    except ValueError:
        pass
    cell = 84.4 / (2 ** z)
    rs = rows(f"SELECT CAST((lat+90)/{cell} AS INTEGER) cy, CAST((lon+180)/{cell} AS INTEGER) cx, COUNT(*) n, "
              f"AVG(lat) lat, AVG(lon) lon, MAX(id) id FROM photos{where} GROUP BY cy, cx LIMIT 1500", args)
    return dict(clusters=[dict(lat=r["lat"], lon=r["lon"], n=r["n"], id=r["id"]) for r in rs],
                total=sum(r["n"] for r in rs))


def g_onthisday(qs):
    md = (qs.get("md", [""])[0] or datetime.now().strftime("%m%d"))
    if not (len(md) == 4 and md.isdigit()):
        return []
    this_year = datetime.now().year
    return rows("SELECT y, COUNT(*) n, MAX(id) cover FROM photos WHERE m=? AND d=? AND y<? GROUP BY y ORDER BY y DESC",
                (int(md[:2]), int(md[2:]), this_year))


def g_status(qs):
    init_db()
    c = db()
    try:
        r = c.execute("SELECT COUNT(*), SUM(kind='photo'), SUM(kind='video'), COUNT(lat), SUM(lat IS NULL), "
                      "SUM(dsrc IN ('mtime','파일명')), SUM(jpath IS NULL), SUM(fav=1), IFNULL(MIN(ymd),0), IFNULL(MAX(ymd),0), "
                      "COUNT(DISTINCT pkey) FROM photos").fetchone()
        n = lambda sql: c.execute(sql).fetchone()[0]
        root = meta_get(c, "root")
        return dict(
            total=r[0], photos=r[1] or 0, videos=r[2] or 0, geo=r[3], nogeo=r[4] or 0, nodate=r[5] or 0, nojson=r[6] or 0, fav=r[7] or 0,
            first=r[8], last=r[9], places=r[10],
            people=n("SELECT COUNT(DISTINCT person) FROM v_people"), tagged=n("SELECT COUNT(DISTINCT pid) FROM tags"),
            embedded=n("SELECT COUNT(*) FROM emb"),
            indexed_at=meta_get(c, "indexed_at"), index_state=meta_get(c, "index_state", "done"),
            runs=status_runs(c),
            root=root, stale=bool(root) and root != str(C.ROOT),
            faces=n("SELECT COUNT(*) FROM faces"), fscanned=n("SELECT COUNT(*) FROM fscan"),
            fnamed=n("SELECT COUNT(*) FROM fclusters WHERE name<>'' AND hidden=0"),
            funnamed=n("SELECT COUNT(*) FROM fclusters c WHERE name='' AND hidden=0 AND EXISTS(SELECT 1 FROM faces f WHERE f.cluster=c.cid)"),
            caps=dict(geocode=geocode_available(), ai=ai_available(), ffmpeg=bool(shutil.which("ffmpeg")), faces=faces_available()))
    finally:
        c.close()


def g_tags(qs):
    return rows("SELECT tag, COUNT(*) n FROM tags GROUP BY tag ORDER BY n DESC")


def g_stats(qs):
    where, args = build_where(qs, skip=("y", "m", "d"))
    return dict(by_year=rows(f"SELECT y, COUNT(*) n FROM photos{where} GROUP BY y ORDER BY y", args),
                by_month=rows(f"SELECT m, COUNT(*) n FROM photos{where} GROUP BY m ORDER BY m", args))
