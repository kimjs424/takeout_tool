# [parts/menu/m7_safety.py] 안전장치: 작업 기록·설정 자동 백업 · 삭제 대기함 원위치 장부로 기록 복구 · 기록 이상 감지
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
# 배경: 삭제 대기함 폴더의 파일은 이름 없는 폴더에 들어가므로 '원래 위치'는 작업 기록(takeout_action_log.jsonl)에만 있었습니다.
#       그 기록 파일이 없어지면(다른 폴더에서 실행 등) 복원할 수 없게 되므로 ① 기록·설정을 자동 백업하고
#       ② 삭제 대기함 폴더 안에도 원위치 장부(_origins.jsonl)를 남기고 ③ 기록이 비어 있는데 삭제 대기함에 파일이 있으면 화면에서 알립니다.
import sqlite3

BACKUP_DIR = BASE / "takeout_backup"
BACKUP_FILES = ["takeout_action_log.jsonl", "takeout_settings.json", "takeout_dupe_groups.json"]
BACKUP_CHECK_HOURS = 12
BACKUP_PROTECT_DAYS = 30


def _backup_sig():
    sig = []
    for n in BACKUP_FILES:
        p = BASE / n
        if p.is_file():
            st = p.stat()
            sig.append([n, st.st_size, st.st_mtime_ns])
    return sig


def _last_info():
    try:
        return json.loads((BACKUP_DIR / "_last.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def backup_state(reason="자동", force=False):
    """기록·설정(+뷰어 색인 DB)을 takeout_backup/<시각>_<이유>/ 에 복사. 바뀐 게 없으면 만들지 않음(force 제외). 만든 폴더를 돌려줌"""
    sig = _backup_sig()
    if not sig:
        return None
    last = _last_info()
    if not force and last.get("sig") == sig:
        return None
    BACKUP_DIR.mkdir(exist_ok=True)
    safe = re.sub(r"[^\w가-힣\-]+", "", reason) or "백업"
    name = datetime.now().strftime("%Y%m%d-%H%M%S") + "_" + safe
    dest, k = BACKUP_DIR / name, 1
    while dest.exists():
        k += 1
        dest = BACKUP_DIR / f"{name}-{k}"
    dest.mkdir()
    for n, *_ in sig:
        shutil.copy2(BASE / n, dest / n)
    if opt("backup_viewer_db") and (BASE / "takeout_viewer.db").is_file():
        try:                                     # 사용 중인 DB 도 안전하게 복사하는 sqlite 백업 기능
            src = sqlite3.connect(str(BASE / "takeout_viewer.db"), timeout=30)
            dst = sqlite3.connect(str(dest / "takeout_viewer.db"))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
        except Exception:
            pass
    (BACKUP_DIR / "_last.json").write_text(json.dumps(dict(sig=sig, ts=time.time(), name=dest.name), ensure_ascii=False), encoding="utf-8")
    _prune_backups()
    return dest


def _prune_backups():
    dirs = sorted([d for d in BACKUP_DIR.iterdir() if d.is_dir()], key=lambda d: d.name, reverse=True)
    keep = max(5, int(opt("backup_keep")))
    now = time.time()
    for i, d in enumerate(dirs):
        if i >= 3:                                # 뷰어 색인 DB 는 최근 3개만 (용량)
            try:
                (d / "takeout_viewer.db").unlink()
            except OSError:
                pass
    for d in dirs[keep:]:
        if d.name.split("_", 1)[-1].startswith("비우기전") and now - d.stat().st_mtime < BACKUP_PROTECT_DAYS * 86400:
            continue                              # 영구 삭제 직전 백업은 30일 보호
        shutil.rmtree(d, ignore_errors=True)


def list_backups():
    out = []
    if BACKUP_DIR.is_dir():
        for d in sorted([d for d in BACKUP_DIR.iterdir() if d.is_dir()], key=lambda d: d.name, reverse=True)[:30]:
            files = [f.name for f in d.iterdir() if f.is_file()]
            size = sum(f.stat().st_size for f in d.iterdir() if f.is_file())
            ts, _, why = d.name.partition("_")
            out.append(dict(name=d.name, ts=f"{ts[:4]}-{ts[4:6]}-{ts[6:8]} {ts[9:11]}:{ts[11:13]}", why=why, files=files, size=size))
    return dict(dir=str(BACKUP_DIR), items=out)


def backup_loop():
    """켜 둔 동안 12시간마다 백업 (바뀐 게 있을 때만)"""
    while True:
        time.sleep(3600)
        try:
            if time.time() - float(_last_info().get("ts", 0)) >= BACKUP_CHECK_HOURS * 3600:
                backup_state("자동")
        except Exception:
            pass


# ------------------------------------------------------------ 삭제 대기함 원위치 장부 → 기록 복구
def _journal():
    out = []
    jp = trash_root() / JOURNAL_NAME
    if jp.is_file():
        for line in jp.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("src") and d.get("trash"):
                out.append(d)
    return out


def _recoverable():
    log = read_log()
    known = {e["trash"] for e in log if e["action"].startswith("삭제(") and e["ok"]}
    ids = {e["id"] for e in log}
    return [d for d in _journal() if d["trash"] not in known and d.get("id") not in ids and Path(d["trash"]).is_file()]


def trash_health(files):
    """삭제 대기함 폴더 점검: 기록이 비었는지 · 장부로 되살릴 수 있는 파일 수 · 원래 위치를 알 수 없는 파일 수"""
    log = read_log()
    known = {e["trash"] for e in log if e["action"].startswith("삭제(") and e["ok"] and not e.get("restored") and not e.get("purged")}
    jr = _journal()
    jtrash = {d["trash"] for d in jr}
    rec = _recoverable()
    last = _last_info()
    nb = len([d for d in BACKUP_DIR.iterdir() if d.is_dir()]) if BACKUP_DIR.is_dir() else 0
    return dict(log_empty=not log, log_path=str(LOG_JSONL), base=str(BASE), recoverable=len(rec),
                unknown=len(files - known - jtrash), journal=len(jr), backups=nb, last_backup=last.get("name", ""))


def start_rebuild():
    def work():
        rec = _recoverable()
        b = Batch("기록 복구 (삭제대기 원위치 장부)", autoflush=True)
        job_set(total=len(rec), done=0, indeterminate=False)
        for n, d in enumerate(rec, 1):
            b.rec("삭제(" + ("json" if d.get("kind") == "json" else "이미지") + ")", d["src"], trash=d["trash"], eid=d.get("id"),
                  ts=d.get("ts") or _now(), msg="삭제 대기함 원위치 장부로 복구한 기록")
            if n % 500 == 0:
                job_set(done=n)
        b.finish()
        return f"기록 {len(rec):,}건을 복구했습니다. 이제 [작업 묶음]에서 복원할 수 있습니다."
    return run_job("rebuild", "삭제 대기함 기록 복구 중", work, indeterminate=True)
