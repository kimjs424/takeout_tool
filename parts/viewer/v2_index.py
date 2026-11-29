# [parts/viewer/v2_index.py] 사진 정보 읽기(촬영일·위치·인물·json)와 색인 만들기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

V_NAME_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})[-_.]?(\d{2})[-_.]?(\d{2})(?:[-_ T.]*(\d{2})[-_.:]?(\d{2})[-_.:]?(\d{2}))?(?!\d)")
MIN_TS = 86400 * 366          # 1971년 이전 값(0, 1970-01-01 등)은 '날짜 없음'으로 봄


def _valid_ts(ts):
    try:
        ts = float(ts)
    except (TypeError, ValueError):
        return None
    return ts if MIN_TS < ts < time.time() + 86400 else None


def _name_ts(name):
    m = V_NAME_RE.search(name)
    if not m:
        return None
    hh, mi, ss = (int(m[4]), int(m[5]), int(m[6])) if m[4] else (12, 0, 0)
    try:
        return _valid_ts(datetime(int(m[1]), int(m[2]), int(m[3]), hh, mi, ss).timestamp())
    except ValueError:
        return None


def _rat(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _gps_from_exif(ex):
    try:
        g = ex.get_ifd(0x8825)
        if not g or 2 not in g or 4 not in g:
            return None
        la, lo = g[2], g[4]
        lat = _rat(la[0]) + _rat(la[1]) / 60 + _rat(la[2]) / 3600
        lon = _rat(lo[0]) + _rat(lo[1]) / 60 + _rat(lo[2]) / 3600
        if str(g.get(1, "N")).upper().startswith("S"):
            lat = -lat
        if str(g.get(3, "E")).upper().startswith("W"):
            lon = -lon
        return (lat, lon) if (lat or lon) else None
    except Exception:
        return None


def _exif(p):
    """사진 하나에서 (촬영 시각, 위도, 경도, 가로, 세로). 열 수 없으면 빈 값"""
    out = dict(ts=None, lat=None, lon=None, w=None, h=None)
    if Image is None:
        return out
    try:
        with Image.open(p) as im:
            w, h = im.size
            ex = im.getexif()
            if ex.get(274) in (5, 6, 7, 8):
                w, h = h, w
            out["w"], out["h"] = w, h
            ifd = ex.get_ifd(0x8769) if hasattr(ex, "get_ifd") else {}
            v = ifd.get(36867) or ifd.get(36868) or ex.get(306)
            if v:
                try:
                    out["ts"] = _valid_ts(datetime.strptime(str(v).strip()[:19], "%Y:%m:%d %H:%M:%S").timestamp())
                except ValueError:
                    pass
            g = _gps_from_exif(ex)
            if g:
                out["lat"], out["lon"] = g
    except Exception:
        pass
    return out


def _geo_ok(g):
    try:
        la, lo = float(g["latitude"]), float(g["longitude"])
    except (KeyError, TypeError, ValueError):
        return None
    if (la == 0 and lo == 0) or abs(la) > 90 or abs(lo) > 180:
        return None
    return la, lo


def _read_json(jp):
    """구글 포토 json 에서 촬영 시각·위치·사람·제목·설명·즐겨찾기만 뽑는다"""
    out = dict(ts=None, geo=None, geo_src="", people=[], title="", descr="", fav=0)
    try:
        d = json.loads(Path(jp).read_text(encoding="utf-8"))
    except Exception:
        return out
    if not isinstance(d, dict):
        return out
    out["ts"] = _valid_ts((d.get("photoTakenTime") or {}).get("timestamp"))
    for k, tag in (("geoData", "json"), ("geoDataExif", "json(exif)")):
        g = _geo_ok(d.get(k) or {})
        if g:
            out["geo"], out["geo_src"] = g, tag
            break
    ppl = []
    for x in d.get("people") or []:
        n = str(x.get("name", "") if isinstance(x, dict) else x).strip()
        if n and n not in ppl:
            ppl.append(n)
    out["people"] = ppl
    out["title"] = str(d.get("title") or "")
    out["descr"] = str(d.get("description") or "")
    out["fav"] = 1 if d.get("favorited") else 0
    return out


def _find_json(jmap, longj, name):
    keys = image_keys(name)
    for k in keys:
        if k in jmap:
            return jmap[k]
    for k in keys:                       # 구글이 긴 json 이름을 잘라 저장한 경우
        for jk, jp in longj:
            if k.startswith(jk):
                return jp
    return None


def extract(item):
    """(사진 경로, json 경로 또는 None) -> 색인에 넣을 한 줄. 여러 스레드에서 동시에 불러도 안전"""
    p, jp = item
    st = p.stat()
    ext = p.suffix.lower()
    r = dict(size=st.st_size, mtime=st.st_mtime, kind="video" if ext in VIDEO_EXT else "photo",
             jpath=str(jp) if jp else None, jmtime=None, w=None, h=None, lat=None, lon=None, gsrc="")
    j = _read_json(jp) if jp else dict(ts=None, geo=None, geo_src="", people=[], title="", descr="", fav=0)
    if jp:
        try:
            r["jmtime"] = Path(jp).stat().st_mtime
        except OSError:
            pass
    ex = _exif(p) if r["kind"] == "photo" and ext not in NOPREVIEW else dict(ts=None, lat=None, lon=None, w=None, h=None)
    r["w"], r["h"] = ex["w"], ex["h"]
    ts, src = j["ts"], "json"
    if ts is None and ex["ts"] is not None:
        ts, src = ex["ts"], "exif"
    if ts is None:
        ts, src = _name_ts(p.name), "파일명"
    if ts is None:
        ts, src = _valid_ts(st.st_mtime) or st.st_mtime, "mtime"
    r["taken"], r["dsrc"] = ts, src
    if j["geo"]:
        r["lat"], r["lon"] = j["geo"]
        r["gsrc"] = j["geo_src"]
    elif ex["lat"] is not None:
        r["lat"], r["lon"], r["gsrc"] = ex["lat"], ex["lon"], "exif"
    dt = datetime.fromtimestamp(ts)
    r["y"], r["m"], r["d"] = dt.year, dt.month, dt.day
    r["ymd"] = dt.year * 10000 + dt.month * 100 + dt.day
    r["pkey"] = pkey_of(r["lat"], r["lon"]) if r["lat"] is not None else None
    r.update(title=j["title"], descr=j["descr"], people=j["people"], fav=j["fav"])
    return r


COLS = ["path", "folder", "name", "kind", "size", "mtime", "jpath", "jmtime", "taken", "dsrc", "y", "m", "d", "ymd",
        "lat", "lon", "gsrc", "pkey", "title", "descr", "people", "fav", "w", "h", "search"]


def _row_values(path, root, r):
    rel = path.parent.relative_to(root).as_posix() if root in path.parents else str(path.parent)
    r = dict(r, path=str(path), folder=rel, name=path.name, people=" · ".join(r["people"]))
    r["search"] = " ".join([path.name, r["title"], r["descr"], r["people"], rel]).lower()
    return [r[c] for c in COLS]


def index_work(full=False):
    root = C.ROOT
    exts = media_ext()
    init_db()
    c = db()
    try:
        if meta_get(c, "root") not in ("", str(root)):      # 사진 폴더가 바뀌었으면 이전 색인은 버림
            for t in ("photos", "people", "tags", "emb", "faces", "fscan", "fclusters"):
                c.execute(f"DELETE FROM {t}")
            c.commit()
        meta_set(c, "index_state", "running")      # 끝까지 못 마치고 멈추면 'running' 으로 남아 '미완료'로 알려 줌
        if full:
            c.execute("UPDATE photos SET mtime=-1")
        c.commit()
        old = {r["path"]: (r["id"], r["mtime"], r["size"], r["jpath"], r["jmtime"])
               for r in c.execute("SELECT id,path,mtime,size,jpath,jmtime FROM photos")}
        imgs, jsons = scan()
        todo, seen, longj = [], set(), {}
        for folder, files in imgs.items():
            jmap = jsons.get(folder, {})
            lj = [(k, v) for k, v in jmap.items() if len(k) >= 40]
            for p in files:
                if p.suffix.lower() not in exts:
                    continue
                seen.add(str(p))
                jp = _find_json(jmap, lj, p.name) if jmap else None
                o = old.get(str(p))
                try:
                    st = p.stat()
                    jm = jp.stat().st_mtime if jp else None
                except OSError:
                    continue
                if o and o[1] == st.st_mtime and o[2] == st.st_size and o[3] == (str(jp) if jp else None) and o[4] == jm:
                    continue
                todo.append((p, jp))
        gone = [v[0] for k, v in old.items() if k not in seen]
        job_set(phase="사진 정보 읽는 중", total=len(todo), done=0, indeterminate=False)
        new = upd = 0
        sql = f"INSERT INTO photos({','.join(COLS)}) VALUES({','.join('?' * len(COLS))})"
        sets = ",".join(f"{k}=?" for k in COLS)
        for n, (item, r, err) in enumerate(pmap(extract, todo), 1):
            p = item[0]
            if err is not None or r is None:
                JOB["fail"] += 1
            else:
                vals = _row_values(p, root, r)
                o = old.get(str(p))
                if o:
                    c.execute(f"UPDATE photos SET {sets} WHERE id=?", vals + [o[0]])
                    pid = o[0]
                    c.execute("DELETE FROM people WHERE pid=?", (pid,))
                    upd += 1
                else:
                    pid = c.execute(sql, vals).lastrowid
                    new += 1
                for nm in r["people"]:
                    c.execute("INSERT INTO people VALUES(?,?)", (pid, nm))
            if n % 300 == 0:
                c.commit()
            job_set(done=n)
        for i in range(0, len(gone), 500):
            ch = gone[i:i + 500]
            q = ",".join("?" * len(ch))
            for t, col in (("photos", "id"), ("people", "pid"), ("tags", "pid"), ("emb", "pid"), ("faces", "pid"), ("fscan", "pid")):
                c.execute(f"DELETE FROM {t} WHERE {col} IN ({q})", ch)
        c.execute("UPDATE photos SET fav=(SELECT val FROM userfav u WHERE u.path=photos.path) "
                  "WHERE path IN (SELECT path FROM userfav)")
        c.execute("UPDATE photos SET place=(SELECT name FROM places pl WHERE pl.pkey=photos.pkey) WHERE pkey IS NOT NULL")
        c.execute("DELETE FROM fclusters WHERE cid NOT IN (SELECT DISTINCT cluster FROM faces WHERE cluster IS NOT NULL)"
                  " AND name='' AND hidden=0")
        meta_set(c, "root", root)
        meta_set(c, "index_state", "done")
        meta_set(c, "indexed_at", datetime.now().strftime("%Y-%m-%d %H:%M"))
        c.commit()
        total = c.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
    finally:
        c.close()
    extra = ""
    if opt("viewer_geocode"):
        extra = name_places_auto()
    return f"색인 완료: 전체 {total:,}장 (새로 {new:,} · 갱신 {upd:,} · 없어진 파일 {len(gone):,})" + extra


def index_start(full=False):
    return vjob("viewer-index", "폴더를 훑는 중", lambda: index_work(full), indeterminate=True)
