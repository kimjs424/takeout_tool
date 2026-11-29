# [parts/menu/m8_trash_review.py] 삭제 대기함 검토 · 복원 · 조건별 비우기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
#
# 하는 일
#  1) 검토(스캔): 삭제 대기함 폴더의 파일마다 ① 원래 위치(작업 기록 → 원위치 장부 순서로 찾음) ② 삭제한 날짜 ③ '사진 폴더에 같은 파일이 있는지'를 알아낸다.
#       · 같은 파일이 폴더에 있음  = 중복이라 지워진 것 (안전)         · 폴더에 같은 파일이 없음 = 삭제대기에만 있는 것 (잘못 지웠는지 확인 필요)
#     같은 파일인지는 [크기 + 앞·중간·끝 일부 내용]으로 빠르게 비교하고, [정밀 확인]을 하면 파일 전체를 비교한다.
#  2) 복원: 선택한 파일(또는 조건에 맞는 전체)을 되살린다. json 짝이 있으면 함께. 원래 위치를 알면 거기로, 모르면(또는 원위치에 이미 다른 파일이 있으면)
#     '복원 폴더'(사진 폴더 안 삭제복원/삭제일/)로. 모두 작업 기록에 남아 [작업기록·복원]에서 되돌릴 수 있다.
#  3) 비우기: 선택/조건(분류·종류·삭제일·원위치·작업)에 맞는 것만 영구 삭제. 직전에 기록·설정을 자동 백업하고, 확인 글자를 입력해야 실행된다.
# 검토 결과는 takeout_trash.db 에 저장되며(지워도 됨, 다시 검토하면 됨) 삭제대기 파일 자체는 [복원]/[비우기]를 누를 때만 바뀐다.
import sqlite3
from collections import Counter

TDB = BASE / "takeout_trash.db"
TVIDEO = {".mp4", ".mov", ".m4v", ".3gp", ".avi", ".mkv", ".webm", ".mpg", ".mpeg", ".wmv"}
TSCHEMA = """
CREATE TABLE IF NOT EXISTS titems(
 id INTEGER PRIMARY KEY AUTOINCREMENT, tp TEXT UNIQUE, eid TEXT, name TEXT, kind TEXT, size INTEGER, mtime REAL,
 del_ts REAL, del_day TEXT, src TEXT, src_from TEXT, entry_id TEXT, label TEXT,
 status TEXT, match TEXT, qh TEXT, full INTEGER DEFAULT 0, pair INTEGER, jstat TEXT, jnote TEXT, why TEXT, wnote TEXT, gkey TEXT);
CREATE INDEX IF NOT EXISTS ix_t_status ON titems(status, kind);
CREATE INDEX IF NOT EXISTS ix_t_day ON titems(del_day);
CREATE INDEX IF NOT EXISTS ix_t_label ON titems(label);
CREATE TABLE IF NOT EXISTS tmeta(k TEXT PRIMARY KEY, v TEXT);
"""


def tdb():
    c = sqlite3.connect(str(TDB), timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript(TSCHEMA)
    if "jstat" not in [r["name"] for r in c.execute("PRAGMA table_info(titems)")]:      # v9 에서 만든 검토 DB 에 칸 추가
        c.execute("ALTER TABLE titems ADD COLUMN jstat TEXT")
    have = [r["name"] for r in c.execute("PRAGMA table_info(titems)")]
    for col in ("jnote", "why", "wnote", "gkey"):
        if col not in have:
            c.execute(f"ALTER TABLE titems ADD COLUMN {col} TEXT")
    return c


def _trows(sql, args=()):
    c = tdb()
    try:
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


def _tone(sql, args=()):
    r = _trows(sql, args)
    return r[0] if r else None


def _ts(s):
    try:
        return datetime.strptime(str(s)[:19], "%Y-%m-%d %H:%M:%S").timestamp()
    except ValueError:
        return None


QCHUNK = 16384
QH_VER = "q2"        # 지문 계산 방식의 이름표. 방식을 바꾸면 이 값도 바꿔서, 예전 방식으로 저장된 지문을 새 방식 지문과 섞어 비교하지 않게 함


def qhash(p, size=None):
    """빠른 비교용 지문: 크기 + 앞·중간·끝 16KB (사진은 이것만으로도 거의 구분됨. 확실히 하려면 [정밀 확인]).
    읽는 양을 줄여 하드디스크에서도 수만 장을 빠르게 비교하기 위함"""
    size = size if size is not None else os.path.getsize(p)
    h = hashlib.sha1(str(size).encode())
    with open(p, "rb") as f:
        for off in (0, max(0, size // 2 - QCHUNK // 2), max(0, size - QCHUNK)):
            f.seek(off)
            h.update(f.read(QCHUNK))
    return f"{QH_VER}:{h.hexdigest()}"


def walk_sizes(top, wanted, out):
    """폴더를 훑으며 '삭제 대기함에 있는 크기와 같은 크기'의 파일만 out[크기]에 모음 (os.scandir: 윈도우에서는 목록에 크기가 같이 와서 파일마다 따로 묻지 않음). 훑은 파일 수를 돌려줌"""
    n = 0
    stack = [str(top)]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            n += 1
                            s = e.stat().st_size
                            if s in wanted:
                                out[s].append(e.path)
                    except OSError:
                        continue
        except OSError:
            continue
    return n


def _kind(name):
    e = Path(name).suffix.lower()
    if e == ".json":
        return "json"
    if e in img_ext() or e in (".heic", ".heif") or e in TVIDEO:
        return "photo"
    return "other"


def _jsig(path):
    """json 에서 '사진 정보'로 의미 있는 값만: 촬영 시각 · 위치 · 사람 이름 (파일이 달라도 이 값이 같으면 같은 정보로 봄)"""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    g = d.get("geoData") or {}
    try:
        geo = (round(float(g.get("latitude", 0)), 4), round(float(g.get("longitude", 0)), 4))
    except (TypeError, ValueError):
        geo = (0.0, 0.0)
    ppl = tuple(sorted(str(x.get("name", "") if isinstance(x, dict) else x) for x in (d.get("people") or [])))
    return dict(t=str((d.get("photoTakenTime") or {}).get("timestamp", "")), geo=geo if geo != (0.0, 0.0) else None, people=ppl)


def _jdiff(a, b):
    """삭제된 json(a)과 남아 있는 json(b)의 차이를 짧게. 같으면 빈 문자열"""
    out = []
    if a["t"] != b["t"]:
        out.append("촬영일")
    if a["geo"] != b["geo"]:
        out.append("위치" if (a["geo"] and b["geo"]) else ("위치(삭제된 쪽에만 있음)" if a["geo"] else "위치(남은 쪽에만 있음)"))
    if a["people"] != b["people"]:
        out.append("사람")
    return ", ".join(out)


# ============================================================ 1) 검토(스캔)
def trash_scan_work():
    root = trash_root()
    if not root.is_dir():
        c = tdb()
        c.execute("DELETE FROM titems")
        c.execute("INSERT OR REPLACE INTO tmeta VALUES('scanned_at',?)", (datetime.now().strftime("%Y-%m-%d %H:%M"),))
        c.commit()
        c.close()
        return "삭제 대기함 폴더가 비어 있습니다."
    job_set(phase="삭제 대기함 폴더 훑는 중", indeterminate=True)
    items = []
    for ed in os.scandir(root):
        if not ed.is_dir():
            continue
        dm = ed.stat().st_mtime                       # 이 폴더는 삭제하던 때 만들어짐 → 기록이 없을 때 삭제 시각으로 씀
        for f in os.scandir(ed.path):
            if f.is_file():
                st = f.stat()
                items.append(dict(tp=f.path, eid=ed.name, name=f.name, kind=_kind(f.name), size=st.st_size, mtime=st.st_mtime,
                                  del_ts=dm, src="", src_from="", entry_id="", label=""))
    job_set(phase="작업 기록·원위치 장부 읽는 중")
    logmap = {}
    for e in read_log():
        if e["action"].startswith("삭제(") and e["ok"] and not e.get("restored") and not e.get("purged") and not e["trash"].startswith("("):
            logmap[e["trash"]] = e
    jmap = {d["trash"]: d for d in _journal()}
    for it in items:
        e, d = logmap.get(it["tp"]), jmap.get(it["tp"])
        if e:
            it.update(src=e["src"], src_from="log", entry_id=e["id"], label=e["label"], del_ts=_ts(e["ts"]) or it["del_ts"])
        elif d:
            it.update(src=d["src"], src_from="journal", entry_id=d.get("id") or "", del_ts=_ts(d.get("ts")) or it["del_ts"])
        it["del_day"] = datetime.fromtimestamp(it["del_ts"]).strftime("%Y-%m-%d")
    # ---- 사진 폴더에 같은 크기의 파일이 있는지 (그 크기만 모아서 비교)
    job_set(phase="사진 폴더 훑는 중", indeterminate=True)
    sizes = {it["size"] for it in items if it["size"] > 0}
    lib = defaultdict(list)
    nlib = 0
    for top in C.ORDER:
        nlib += walk_sizes(C.ROOT / top, sizes, lib)
    # ---- 빠른 지문 비교
    c = tdb()
    old = {r["tp"]: (r["size"], r["mtime"], r["qh"]) for r in c.execute("SELECT tp,size,mtime,qh FROM titems WHERE qh IS NOT NULL")}
    need = []                                         # 지문을 새로 만들어야 하는 파일들
    for it in items:
        cand = lib.get(it["size"])
        o = old.get(it["tp"])
        if o and o[0] == it["size"] and o[1] == it["mtime"] and str(o[2] or "").startswith(QH_VER + ":"):
            it["qh"] = o[2]          # 같은 방식으로 만든 지문만 재사용 (v9~v11 의 옛 지문은 버리고 새로 계산)
        if cand and not it.get("qh"):
            need.append(it["tp"])
    cnt_size = Counter(it["size"] for it in items if it["kind"] == "photo" and it["size"] > 0)
    for it in items:
        if it["kind"] == "photo" and cnt_size[it["size"]] > 1 and not it.get("qh") and it["tp"] not in need:
            need.append(it["tp"])
    libneed = {p for it in items if lib.get(it["size"]) for p in lib[it["size"]]}
    allp = list(set(need) | libneed)
    job_set(phase="같은 파일인지 비교하는 중", total=len(allp), done=0, indeterminate=False)
    qh = {}
    for n, (p, v, err) in enumerate(pmap(lambda x: qhash(x), allp), 1):
        if err is None:
            qh[p] = v
        if n % 200 == 0:
            job_set(done=n)
    byq = defaultdict(list)
    for s, ps in lib.items():
        for p in ps:
            if p in qh:
                byq[(s, qh[p])].append(p)
    for it in items:
        if not it.get("qh") and it["tp"] in qh:
            it["qh"] = qh[it["tp"]]
        m = byq.get((it["size"], it.get("qh"))) if it.get("qh") else None
        it["status"], it["match"] = ("dup", m[0]) if m else ("only", "")
    # ---- '폴더에 같은 파일이 없음'의 이유 (완전 동일로 지웠다면 같은 파일이 남아 있어야 하므로, 왜 없는지 근거를 남김)
    gcount = Counter(f'{it["size"]}:{it["qh"]}' for it in items if it["kind"] == "photo" and it.get("qh"))
    gmeta = defaultdict(set)
    for it in items:
        if it["kind"] == "photo" and it.get("qh"):
            gmeta[f'{it["size"]}:{it["qh"]}'].add((it["label"], it["del_day"]))
    dirs = {}
    for it in items:
        it["why"], it["wnote"], it["gkey"] = None, "", None
        if it["kind"] != "photo":
            continue
        if it.get("qh") and gcount[f'{it["size"]}:{it["qh"]}'] > 1:
            it["gkey"] = f'{it["size"]}:{it["qh"]}'
        if it["status"] != "only":
            continue
        if it["gkey"]:
            n = gcount[it["gkey"]]
            same = len(gmeta[it["gkey"]]) == 1
            it["why"], it["wnote"] = "twin_trash", f"삭제 대기함에 같은 파일이 {n}개 (폴더에는 하나도 없음)" + (" · 같은 날 같은 작업에서 전부 삭제됨" if same else " · 서로 다른 날/작업에서 삭제됨")
        elif not it["src"]:
            it["why"] = "unknown_src"
        else:
            folder = os.path.dirname(it["src"])
            if folder not in dirs:
                try:
                    dirs[folder] = len(os.listdir(folder))
                except OSError:
                    dirs[folder] = -1
            if dirs[folder] < 0:
                it["why"], it["wnote"] = "no_folder", "원래 폴더가 없어졌거나 열 수 없음"
            elif os.path.exists(it["src"]):
                try:
                    cur = os.path.getsize(it["src"])
                except OSError:
                    cur = -1
                it["why"], it["wnote"] = "same_name", f"원래 자리에 같은 이름의 다른 파일이 있음 (현재 {cur:,}B · 삭제된 파일 {it['size']:,}B)"
            else:
                it["why"], it["wnote"] = "folder_other", f"원래 폴더({dirs[folder]:,}개 파일)에 같은 파일 없음"
    # ---- 사진 ↔ json 짝
    byfolder = defaultdict(list)
    for it in items:
        if it["kind"] == "json":
            byfolder[os.path.dirname(it["src"]) if it["src"] else ""].append(it)
    pair = {}
    for it in items:
        if it["kind"] != "photo":
            continue
        folder = os.path.dirname(it["src"]) if it["src"] else ""
        keys = set(image_keys(it["name"]))
        cands = [j for j in byfolder.get(folder, []) if json_key(j["name"]) in keys]
        if not folder:                                # 원위치를 모르면: 같은 시각(2분 안)에 삭제된 것만 짝으로 봄
            cands = [j for j in cands if abs(j["del_ts"] - it["del_ts"]) <= 120]
        if len(cands) == 1:
            pair[it["tp"]] = cands[0]["tp"]
            pair[cands[0]["tp"]] = it["tp"]
    # ---- json 분류 (사진이 주인공, json 은 사진에 딸린 파일)
    #  with_photo      = 짝 사진도 삭제 대기함에 있음 → 사진과 함께 처리
    #  orphan          = 짝 사진이 삭제대기에도 폴더에도 없음 → 필요 없음
    #  photo_no_json   = 사진은 폴더에 있는데 그 사진의 json 이 하나도 없음 → 복원 권장
    #  same_json       = 사진에 다른 json 이 이미 있고 정보(촬영일·위치·사람)가 같음 → 중복 json, 복원 불필요
    #  diff_json       = 사진에 다른 json 이 있지만 정보가 다름 → 확인 필요 (jnote 에 무엇이 다른지)
    #  unknown         = 원위치를 몰라 확인 불가
    listing = {}
    for it in items:
        it["jnote"] = ""
        if it["kind"] != "json":
            it["jstat"] = None
        elif it["tp"] in pair:
            it["jstat"] = "with_photo"
        elif not it["src"]:
            it["jstat"] = "unknown"
        else:
            folder = os.path.dirname(it["src"])
            if folder not in listing:
                try:
                    names = os.listdir(folder)
                except OSError:
                    names = []
                listing[folder] = ([n for n in names if not n.lower().endswith(".json")], [n for n in names if n.lower().endswith(".json")])
            photos, jsons = listing[folder]
            jk = json_key(it["name"])
            mine = [n for n in photos if jk in set(image_keys(n))]
            if not mine:
                it["jstat"] = "orphan"
                continue
            keys = set()
            for n in mine:
                keys.update(image_keys(n))
            others = [os.path.join(folder, n) for n in jsons if json_key(n) in keys]
            if not others:
                it["jstat"] = "photo_no_json"
                continue
            a_ = _jsig(it["tp"])
            diffs = [(_jdiff(a_, s_) if (a_ and s_) else "읽을 수 없음") for s_ in (_jsig(o) for o in others)]
            if any(d == "" for d in diffs):
                it["jstat"] = "same_json"
            else:
                it["jstat"] = "diff_json"
                it["jnote"] = " / ".join(sorted(set(diffs)))[:120]
    job_set(phase="검토 결과 저장 중", indeterminate=True)
    c.execute("DELETE FROM titems")
    c.executemany("INSERT INTO titems(tp,eid,name,kind,size,mtime,del_ts,del_day,src,src_from,entry_id,label,status,match,qh,full,jstat,jnote,why,wnote,gkey) "
                  "VALUES(:tp,:eid,:name,:kind,:size,:mtime,:del_ts,:del_day,:src,:src_from,:entry_id,:label,:status,:match,:qh,0,:jstat,:jnote,:why,:wnote,:gkey)",
                  [dict(it, qh=it.get("qh")) for it in items])
    idmap = {r["tp"]: r["id"] for r in c.execute("SELECT id,tp FROM titems")}
    c.executemany("UPDATE titems SET pair=? WHERE tp=?", [(idmap[b], a) for a, b in pair.items()])
    c.execute("INSERT OR REPLACE INTO tmeta VALUES('scanned_at',?)", (datetime.now().strftime("%Y-%m-%d %H:%M"),))
    c.execute("INSERT OR REPLACE INTO tmeta VALUES('lib',?)", (json.dumps(dict(roots=[str(C.ROOT / t) for t in C.ORDER], files=nlib, ver=QH_VER), ensure_ascii=False),))
    c.commit()
    c.close()
    ph = [i for i in items if i["kind"] != "json"]
    a = sum(1 for i in ph if i["status"] == "dup")
    jl = sum(1 for i in items if i["jstat"] == "photo_no_json")
    jo = sum(1 for i in items if i["jstat"] == "orphan")
    js_ = sum(1 for i in items if i["jstat"] == "same_json")
    jd = sum(1 for i in items if i["jstat"] == "diff_json")
    return (f"삭제 대기함 {len(items):,}개 검토 완료 — 사진·동영상 {len(ph):,}개 (폴더에 같은 파일 있음 {a:,} · 없음 {len(ph) - a:,}) · "
            f"json {len(items) - len(ph):,}개 (사진에 json이 없어짐 {jl:,} · 다른 json이 이미 있음 같은 정보 {js_:,}/다른 정보 {jd:,} · 사진 없는 json {jo:,}) · 사진 폴더 {nlib:,}개 파일과 비교")


def start_trash_scan():
    return run_job("trash-scan", "삭제 대기함 검토 중", trash_scan_work, indeterminate=True)


# ============================================================ 조건 → SQL
def _twhere(f):
    g = lambda k: str((f.get(k) if isinstance(f, dict) else "") or "").strip()
    cond, args = [], []
    if g("status") in ("dup", "only"):
        cond.append("status=?")
        args.append(g("status"))
    if g("kind") in ("photo", "json", "other"):
        cond.append("kind=?")
        args.append(g("kind"))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", g("from")):
        cond.append("del_day>=?")
        args.append(g("from"))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", g("to")):
        cond.append("del_day<=?")
        args.append(g("to"))
    if g("older").isdigit():
        cond.append("del_ts<?")
        args.append(time.time() - int(g("older")) * 86400)
    if g("jstat") in ("with_photo", "photo_no_json", "same_json", "diff_json", "orphan", "unknown"):
        cond.append("jstat=?")
        args.append(g("jstat"))
    if g("why") in ("twin_trash", "unknown_src", "no_folder", "same_name", "folder_other"):
        cond.append("why=?")
        args.append(g("why"))
    if g("src") == "known":
        cond.append("src<>''")
    elif g("src") == "unknown":
        cond.append("src=''")
    if g("label"):
        cond.append("label=?")
        args.append(g("label"))
    if g("full") == "1":
        cond.append("full=1")
    for t in g("q").lower().split():
        cond.append("(LOWER(name) LIKE ? OR LOWER(src) LIKE ?)")
        args += [f"%{t}%", f"%{t}%"]
    return (" WHERE " + " AND ".join(f"({c})" for c in cond)) if cond else "", args


TSORT = {"del_desc": "del_ts DESC, id", "del_asc": "del_ts ASC, id", "size_desc": "size DESC, id", "name": "name COLLATE NOCASE, id"}


def _flat(qs):
    return {k: v[0] for k, v in qs.items() if v}


def g_trash_review(qs):
    f = _flat(qs)
    where, args = _twhere(f)
    try:
        off, lim = max(0, int(f.get("offset", 0))), min(300, max(1, int(f.get("limit", 60))))
    except ValueError:
        off, lim = 0, 60
    tot = _tone(f"SELECT COUNT(*) n, IFNULL(SUM(size),0) s, MIN(del_day) d0, MAX(del_day) d1 FROM titems{where}", args)
    items = _trows(f"SELECT id,name,kind,size,del_day,src,src_from,label,status,full,match,pair,jstat,jnote,why,wnote FROM titems{where} "
                   f"ORDER BY {TSORT.get(f.get('sort'), TSORT['del_desc'])} LIMIT ? OFFSET ?", args + [lim, off])
    return dict(total=tot["n"], size=tot["s"], d0=tot["d0"], d1=tot["d1"], offset=off, items=items)


def g_trash_summary(qs):
    c = tdb()
    try:
        at = c.execute("SELECT v FROM tmeta WHERE k='scanned_at'").fetchone()
        lib = c.execute("SELECT v FROM tmeta WHERE k='lib'").fetchone()
        rows_ = c.execute("SELECT status, kind, src<>'' known, COUNT(*) n, SUM(size) s, SUM(full) f FROM titems GROUP BY status, kind, src<>''").fetchall()
        months = c.execute("SELECT substr(del_day,1,7) m, COUNT(*) n, SUM(size) s FROM titems GROUP BY m ORDER BY m DESC").fetchall()
        labels = c.execute("SELECT label, COUNT(*) n FROM titems GROUP BY label ORDER BY n DESC").fetchall()
        cur = c.execute("SELECT COUNT(*) FROM titems").fetchone()[0]
        jst = c.execute("SELECT jstat, COUNT(*) n, SUM(size) s FROM titems WHERE kind='json' GROUP BY jstat").fetchall()
        whys = c.execute("SELECT why, COUNT(*) n, SUM(size) s, COUNT(DISTINCT gkey) g FROM titems WHERE kind='photo' AND status='only' GROUP BY why").fetchall()
    finally:
        c.close()
    return dict(scanned_at=at["v"] if at else "", lib=json.loads(lib["v"]) if lib else None, total=cur, groups=[dict(r) for r in rows_], jgroups=[dict(r) for r in jst], whys=[dict(r) for r in whys], months=[dict(r) for r in months],
                labels=[dict(r) for r in labels], restore=restore_folder_info())


def g_trash_thumb(qs):
    try:
        r = _tone("SELECT tp, kind FROM titems WHERE id=?", (int(qs["id"][0]),))
        s = max(64, min(600, int(qs.get("s", ["200"])[0])))
    except (KeyError, ValueError, IndexError):
        return 400, "bad", "text/plain", None
    if not r or r["kind"] != "photo" or Image is None:
        return 404, "no", "text/plain", None
    p = Path(r["tp"])
    try:
        if trash_root().resolve() not in p.resolve().parents or not p.is_file():
            return 404, "no", "text/plain", None
        im = Image.open(p)
        try:
            im.draft("RGB", (s, s))
        except Exception:
            pass
        im = ImageOps.exif_transpose(im)
        im.thumbnail((s, s))
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=80)
        return 200, buf.getvalue(), "image/jpeg", {"Cache-Control": "max-age=600"}
    except Exception:
        return 404, "no", "text/plain", None


# ============================================================ 정밀 확인 (파일 전체 비교)
def _targets(body):
    """body: {ids:[...]} 또는 {filter:{...}, exclude:[...]} -> 대상 행 목록 (pair 의 행도 함께 돌려줄지는 호출한 쪽이 결정)"""
    if isinstance(body.get("ids"), list):
        ids = sorted({int(i) for i in body["ids"]})[:300000]
        if not ids:
            return []
        return _trows(f"SELECT * FROM titems WHERE id IN ({','.join('?' * len(ids))})", ids)
    where, args = _twhere(body.get("filter") or {})
    ex = {int(i) for i in (body.get("exclude") or []) if str(i).lstrip("-").isdigit()}
    rs = _trows(f"SELECT * FROM titems{where}", args)
    return [r for r in rs if r["id"] not in ex]


def start_trash_verify(body):
    rows_ = [r for r in _targets(body) if r["status"] == "dup" and not r["full"]]

    def work():
        job_set(phase="파일 전체를 비교하는 중", total=len(rows_), done=0, indeterminate=False)
        c = tdb()
        ok = bad = 0
        try:
            for n, r in enumerate(rows_, 1):
                try:
                    same = sha_cached(Path(r["tp"])) == sha_cached(Path(r["match"]))
                except OSError:
                    same = False
                if same:
                    c.execute("UPDATE titems SET full=1 WHERE id=?", (r["id"],))
                    ok += 1
                else:                                  # 빠른 비교는 같았지만 전체는 다름 → 폴더에 같은 파일이 없는 것으로 정정
                    c.execute("UPDATE titems SET status='only', match='', full=0 WHERE id=?", (r["id"],))
                    bad += 1
                if n % 50 == 0:
                    c.commit()
                    job_set(done=n)
            c.commit()
        finally:
            c.close()
            save_sha_cache()
        return f"정밀 확인 완료: 같은 파일 {ok:,}개 확인" + (f" · 다른 파일로 정정 {bad:,}개" if bad else "")
    return run_job("trash-verify", "정밀 확인 중", work, total=len(rows_)) if rows_ else None


# ============================================================ 2) 복원
def restore_folder_info():
    name = str(opt("restore_folder") or "삭제복원")
    p = C.ROOT / name
    return dict(name=name, path=str(p), exists=p.is_dir(), in_order=name in C.ORDER)


def p_restore_folder(body):
    info = restore_folder_info()
    (C.ROOT / info["name"]).mkdir(parents=True, exist_ok=True)
    if info["name"] in C.ORDER:
        return dict(ok=True)
    err = apply_settings(str(C.ROOT), list(C.ORDER) + [info["name"]])
    return dict(ok=not err, error=err)


def _unique(p):
    p = Path(p)
    if not p.exists():
        return p
    for i in range(1, 10000):
        q = p.with_name(f"{p.stem}_{i}{p.suffix}")
        if not q.exists():
            return q
    return p


def _same_file(a, b):
    try:
        return os.path.getsize(a) == os.path.getsize(b) and qhash(a) == qhash(b)
    except OSError:
        return False


def _one_per_group(rows_):
    """삭제대기 안에 같은 파일이 여러 장이면 그룹마다 한 장만 남김"""
    seen, keep = set(), []
    for r in sorted(rows_, key=lambda r: r["id"]):
        if r.get("gkey"):
            if r["gkey"] in seen:
                continue
            seen.add(r["gkey"])
        keep.append(r)
    return keep


def start_trash_restore(body):
    sel = _targets(body)
    if body.get("one_per_group"):
        sel = _one_per_group(sel)
    ids = {r["id"] for r in sel}
    byid = {r["id"]: r for r in _trows("SELECT * FROM titems")} if sel else {}
    units = []                                         # (사진 또는 단독 json, 짝 json 또는 None)
    for r in sel:
        pr = byid.get(r["pair"]) if r["pair"] else None
        if r["kind"] == "json" and pr and pr["id"] in ids and pr["kind"] == "photo":
            continue                                   # 사진과 함께 처리됨
        units.append((r, pr if (r["kind"] == "photo" and pr and pr["kind"] == "json") else None))

    def work():
        logmap = {e["id"]: e for e in read_log()}
        b = Batch("삭제대기 검토에서 복원", autoflush=True)
        evs, done_ids = [], []
        cnt = dict(orig=0, folder=0, skip=0, fail=0)
        rf = C.ROOT / str(opt("restore_folder") or "삭제복원")
        job_set(total=len(units), done=0, indeterminate=False)

        def restore_one(r, dest_dir=None):
            """파일 하나를 되살림. 반환: 도착 경로(성공) 또는 None"""
            tp = Path(r["tp"])
            if not tp.is_file():
                cnt["fail"] += 1
                b.rec("복원 · 삭제대기", tp, ok=False, msg="삭제대기 폴더에 파일이 없음")
                return None
            dest, where = None, "orig"
            if dest_dir is None and r["src"]:
                orig = Path(r["src"])
                if not orig.exists():
                    dest = orig
                elif _same_file(tp, orig):
                    cnt["skip"] += 1
                    b.rec("복원 · 삭제대기", tp, orig, ok=False, msg="원래 위치에 같은 파일이 이미 있어 복원하지 않음")
                    return orig
            if dest is None:
                where = "folder"
                dest = _unique((dest_dir or (rf / r["del_day"])) / r["name"])
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(tp), str(dest))
            except Exception as ex:
                cnt["fail"] += 1
                b.rec("복원 · 삭제대기", tp, dest, ok=False, msg=str(ex))
                return None
            try:
                tp.parent.rmdir()
            except OSError:
                pass
            old = logmap.get(r["entry_id"]) if r["entry_id"] else None
            if old and where == "orig":
                b.rec("복원 · " + old["action"], tp, dest, msg="삭제대기 검토에서 복원")
                evs.append(dict(ev="restored", id=old["id"]))
            else:
                b.rec("복원 · 삭제대기", tp, dest, msg=("원위치를 알 수 없어 복원 폴더로" if not r["src"] else "원위치에 다른 파일이 있어 복원 폴더로") if where == "folder" else "원래 위치로")
                if old:
                    evs.append(dict(ev="restored", id=old["id"]))
            cnt[where] += 1
            done_ids.append(r["id"])
            return dest

        for n, (r, pr) in enumerate(units, 1):
            d = restore_one(r)
            if pr is not None:
                # 사진이 원래 위치로 갔으면 json 도 자기 원위치로, 사진이 복원 폴더로 갔으면 json 도 같은 폴더로
                to_folder = d is not None and not (r["src"] and str(d) == r["src"])
                restore_one(pr, dest_dir=d.parent if (d is not None and to_folder) else None)
            if n % 50 == 0:
                job_set(done=n)
        log_events(evs)
        b.finish()
        c = tdb()
        try:
            c.executemany("DELETE FROM titems WHERE id=?", [(i,) for i in done_ids])
            c.execute("UPDATE titems SET pair=NULL WHERE pair NOT IN (SELECT id FROM titems)")
            c.commit()
        finally:
            c.close()
        msg = f"복원 {cnt['orig'] + cnt['folder']:,}개 (원래 위치 {cnt['orig']:,} · 복원 폴더 {cnt['folder']:,})"
        if cnt["skip"]:
            msg += f" · 이미 있어 생략 {cnt['skip']:,}"
        if cnt["fail"]:
            msg += f" · 실패 {cnt['fail']:,}"
        return msg + " — 사진뷰어에서 [색인 갱신]을 누르면 다시 보입니다."
    return run_job("trash-restore", "삭제 대기함에서 복원 중", work, total=len(units)) if units else None


# ============================================================ 3) 조건별 비우기
def _with_pairs(rs):
    """사진·동영상을 비울 때 그 짝 json 도 함께 (사진이 없어지면 json 은 쓸모가 없음). 이미 들어 있으면 중복 없이"""
    have = {r["id"] for r in rs}
    extra = [r for r in _trows("SELECT * FROM titems WHERE kind='json' AND pair IN (%s)" % ",".join("?" * len(have)), list(have))
             if r["id"] not in have] if have and len(have) < 900 else []
    if len(have) >= 900:                                # 많을 때는 SQLite 변수 한도를 피해 전체에서 골라냄
        byid = have
        extra = [r for r in _trows("SELECT * FROM titems WHERE kind='json' AND pair IS NOT NULL") if r["pair"] in byid and r["id"] not in byid]
    return rs + extra


def p_trash_preview(body):
    rs = _targets(body)
    if body.get("one_per_group"):
        rs = _one_per_group(rs)
    base = len(rs)
    if body.get("purge"):
        rs = _with_pairs(rs)
    days = sorted(r["del_day"] for r in rs)
    return dict(count=len(rs), size=sum(r["size"] for r in rs), d0=days[0] if days else "", d1=days[-1] if days else "",
                only=sum(1 for r in rs if r["status"] == "only" and r["kind"] != "json"), dup=sum(1 for r in rs if r["status"] == "dup" and r["kind"] != "json"),
                dupfull=sum(1 for r in rs if r["status"] == "dup" and r["full"] and r["kind"] != "json"), known=sum(1 for r in rs if r["src"]),
                json=sum(1 for r in rs if r["kind"] == "json"), photos=sum(1 for r in rs if r["kind"] != "json"), pairs=len(rs) - base,
                orphan=sum(1 for r in rs if r["jstat"] == "orphan"))


def start_trash_purge(body):
    if str(body.get("confirm", "")) != "비우기":
        return None, "확인 글자 '비우기'를 입력해야 합니다."
    rs = _with_pairs(_targets(body))
    if not rs:
        return None, "조건에 맞는 파일이 없습니다."

    def work():
        backup_state("비우기 전", force=True)
        job_set(phase="영구 삭제 중", total=len(rs), done=0, indeterminate=False)
        gone, size, fail = set(), 0, 0
        for n, r in enumerate(rs, 1):
            p = Path(r["tp"])
            try:
                if p.is_file():
                    size += p.stat().st_size
                    p.unlink()
                gone.add(r["tp"])
                try:
                    p.parent.rmdir()
                except OSError:
                    pass
            except OSError:
                fail += 1
            if n % 200 == 0:
                job_set(done=n)
        log_events([dict(ev="purged", id=e["id"]) for e in read_log()
                    if e["action"].startswith("삭제(") and e["ok"] and not e.get("restored") and not e.get("purged") and e["trash"] in gone])
        jp = trash_root() / JOURNAL_NAME                 # 장부에서도 지운 항목을 뺌
        if jp.is_file():
            kept = []
            for ln in jp.read_text(encoding="utf-8", errors="ignore").splitlines():
                if not ln.strip():
                    continue
                try:
                    d = json.loads(ln)
                except ValueError:
                    continue
                if d.get("trash") not in gone:
                    kept.append(ln)
            if kept:
                tmp = jp.with_suffix(".tmp")
                tmp.write_text("\n".join(kept) + "\n", encoding="utf-8")
                tmp.replace(jp)
            else:
                jp.unlink()
        c = tdb()
        try:
            c.executemany("DELETE FROM titems WHERE tp=?", [(t,) for t in gone])
            c.execute("UPDATE titems SET pair=NULL WHERE pair NOT IN (SELECT id FROM titems)")
            c.commit()
        finally:
            c.close()
        return f"영구 삭제 완료: {len(gone):,}개 파일 ({fmt_size(size)})" + (f" · 실패 {fail:,}" if fail else "")
    return run_job("trash-purge", "삭제 대기함에서 영구 삭제 중", work, total=len(rs)), ""


def fmt_size(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f}{u}" if u == "B" else f"{n:.1f}{u}"
        n /= 1024
