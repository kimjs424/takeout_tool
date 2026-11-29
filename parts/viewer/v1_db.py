# [parts/viewer/v1_db.py] 뷰어 색인 DB(takeout_viewer.db) 연결·표 만들기·공용 도우미
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
import sqlite3

VDB = BASE / "takeout_viewer.db"
VCACHE = BASE / "takeout_viewer_cache"           # 썸네일 보관함 (지워도 됨)
VMODELS = BASE / "takeout_viewer_models"         # AI 모델 보관 (선택 기능)
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".3gp", ".avi", ".mkv", ".webm", ".mpg", ".mpeg", ".wmv"}
NOPREVIEW = {".heic", ".heif"}                   # 브라우저가 못 여는 형식 (pillow-heif 가 있으면 썸네일은 시도)
PLACE_STEP = 20                                  # 장소 묶음 격자: 1/20 도(약 5km)
SCHEMA_VER = "2"

SCHEMA = """
CREATE TABLE IF NOT EXISTS photos(
 id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE NOT NULL, folder TEXT, name TEXT, kind TEXT,
 size INTEGER, mtime REAL, jpath TEXT, jmtime REAL,
 taken REAL, dsrc TEXT, y INTEGER, m INTEGER, d INTEGER, ymd INTEGER,
 lat REAL, lon REAL, gsrc TEXT, pkey TEXT, place TEXT,
 title TEXT, descr TEXT, people TEXT, fav INTEGER DEFAULT 0, w INTEGER, h INTEGER, search TEXT);
CREATE INDEX IF NOT EXISTS ix_taken ON photos(taken);
CREATE INDEX IF NOT EXISTS ix_ymd ON photos(ymd);
CREATE INDEX IF NOT EXISTS ix_ym ON photos(y, m, d);
CREATE INDEX IF NOT EXISTS ix_folder ON photos(folder);
CREATE INDEX IF NOT EXISTS ix_pkey ON photos(pkey);
CREATE INDEX IF NOT EXISTS ix_folder_cov ON photos(folder, ymd, id);
CREATE INDEX IF NOT EXISTS ix_pkey_cov ON photos(pkey, lat, lon, id);
CREATE INDEX IF NOT EXISTS ix_geo ON photos(lat, lon);
CREATE TABLE IF NOT EXISTS people(pid INTEGER, person TEXT);
CREATE INDEX IF NOT EXISTS ix_pe_p ON people(person);
CREATE INDEX IF NOT EXISTS ix_pe_i ON people(pid);
CREATE TABLE IF NOT EXISTS tags(pid INTEGER, tag TEXT, score REAL, src TEXT);
CREATE INDEX IF NOT EXISTS ix_tg_t ON tags(tag);
CREATE INDEX IF NOT EXISTS ix_tg_i ON tags(pid);
CREATE TABLE IF NOT EXISTS places(pkey TEXT PRIMARY KEY, name TEXT, src TEXT);
CREATE TABLE IF NOT EXISTS userfav(path TEXT PRIMARY KEY, val INTEGER);
CREATE TABLE IF NOT EXISTS emb(pid INTEGER PRIMARY KEY, vec BLOB);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS faces(id INTEGER PRIMARY KEY AUTOINCREMENT, pid INTEGER, x REAL, y REAL, w REAL, h REAL,
 score REAL, vec BLOB, cluster INTEGER);
CREATE INDEX IF NOT EXISTS ix_f_pid ON faces(pid);
CREATE INDEX IF NOT EXISTS ix_f_cl ON faces(cluster);
CREATE TABLE IF NOT EXISTS fclusters(cid INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT DEFAULT '', hidden INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS fscan(pid INTEGER PRIMARY KEY, n INTEGER);
CREATE TABLE IF NOT EXISTS ctags(name TEXT PRIMARY KEY, prompt TEXT);
DROP VIEW IF EXISTS v_people;
CREATE VIEW v_people AS
 SELECT pid, person FROM people
 UNION
 SELECT f.pid, c.name FROM faces f JOIN fclusters c ON c.cid=f.cluster WHERE c.name<>'' AND c.hidden=0;
"""


def db():
    c = sqlite3.connect(str(VDB), timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    return c


def init_db():
    c = db()
    try:
        c.executescript(SCHEMA)
        c.execute("INSERT OR IGNORE INTO meta VALUES('schema', ?)", (SCHEMA_VER,))
        c.commit()
    finally:
        c.close()


def meta_get(c, k, default=""):
    r = c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return r["v"] if r else default


def meta_set(c, k, v):
    c.execute("INSERT INTO meta VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))


def media_ext():
    return img_ext() | {".heic", ".heif"} | VIDEO_EXT


def rows(sql, args=()):
    c = db()
    try:
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


def one(sql, args=()):
    r = rows(sql, args)
    return r[0] if r else None


def photo_path(pid):
    """사진 번호 -> 실제 파일. 사진 폴더 안의 파일일 때만 돌려줌 (그 밖의 경로는 절대 열지 않음)"""
    r = one("SELECT path FROM photos WHERE id=?", (int(pid),))
    if not r:
        return None
    p = Path(r["path"])
    try:
        if C.ROOT.resolve() not in p.resolve().parents or not p.is_file():
            return None
    except OSError:
        return None
    return p


def pkey_of(lat, lon):
    return f"{int(round(lat * PLACE_STEP))},{int(round(lon * PLACE_STEP))}"


def pkey_center(key):
    a, b = key.split(",")
    return int(a) / PLACE_STEP, int(b) / PLACE_STEP


# ------------------------------------------------------------ 색인별 마지막 실행 기록
# 파일 색인·지역 이름·AI 분석·키워드 다시 붙이기·얼굴 분류·얼굴 다시 묶기가 끝날 때마다(성공·오류·중간 멈춤 모두)
# 시각·걸린 시간·결과를 meta 표(run_<이름>)에 남기고, 화면의 [⚙ 색인] 맨 위 표에 보여 줍니다.
RUN_KEY = {"viewer-index": "index", "viewer-geocode": "geocode", "viewer-ai": "ai", "viewer-retag": "retag",
           "viewer-face": "face", "viewer-regroup": "regroup"}


def save_run(key, msg, err, t0):
    now = time.time()
    try:
        c = db()
        try:
            meta_set(c, "run_" + key, json.dumps(dict(
                at=datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S"), sec=round(now - t0),
                msg=str(msg or "").strip(" ·"), err=err or ""), ensure_ascii=False))
            c.commit()
        finally:
            c.close()
    except Exception:
        pass                      # 기록이 안 남아도 작업 자체는 영향받지 않게


def vjob(kind, phase, work, **kw):
    """run_job 과 같지만, 끝나면 '마지막 실행 기록'을 남긴다"""
    key = RUN_KEY[kind]

    def wrapped():
        t0, msg, err = time.time(), "", ""
        try:
            msg = work() or ""
            return msg
        except Exception as e:
            err = str(e) or e.__class__.__name__
            raise
        finally:
            save_run(key, msg, err, t0)
    return run_job(kind, phase, wrapped, **kw)


def status_runs(c):
    """화면 표시용: {색인 이름: {at, sec, msg, err}}. 예전 버전이 남긴 '마지막 색인(분 단위)'만 있으면 그것으로 대신함"""
    out = {}
    for key in RUN_KEY.values():
        try:
            v = json.loads(meta_get(c, "run_" + key, "") or "null")
        except ValueError:
            v = None
        if isinstance(v, dict):
            out[key] = v
    if "index" not in out and meta_get(c, "indexed_at"):
        out["index"] = dict(at=meta_get(c, "indexed_at"), sec=None, msg="", err="")
    return out
