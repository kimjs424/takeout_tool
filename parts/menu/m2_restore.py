# [parts/menu/m2_restore.py] 작업 복원·삭제 대기함 폴더(영구삭제)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ------------------------------------------------------------ 복원
def _restore_one(e):
    a = e["action"]
    if not e["ok"]:
        return False, "실패한 작업은 복원할 수 없음"
    if e.get("restored"):
        return False, "이미 복원됨"
    if a == "날짜 변경":
        p = Path(e["src"])
        if not p.exists():
            return False, "파일이 없음"
        oc, om = (e.get("old") or [None, None])[:2]
        _set_times(p, oc, om)
        return True, "원래 날짜로 되돌림"
    if a in ("json 이동", "폴더 이동", "복원 · 삭제대기"):
        cur, orig = Path(e["dst"]), Path(e["src"])
        if not cur.exists():
            return False, "이동된 파일이 없음"
        if orig.exists():
            return False, "원래 위치에 같은 이름의 파일이 있음"
        orig.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(cur), str(orig))
        return True, ("삭제 대기함 폴더로 되돌림" if a == "복원 · 삭제대기" else "원래 위치로 되돌림")
    if a == "json 복사":
        cp = Path(e["dst"])
        if not cp.exists():
            return False, "복사본이 이미 없음"
        cp.unlink()
        return True, "복사본 제거"
    if a.startswith("삭제("):
        if e.get("purged"):
            return False, "삭제 대기함 폴더를 비워서 복원 불가"
        if e["trash"].startswith("(Windows"):
            return False, "Windows 휴지통에서 직접 복원하세요"
        tp, orig = Path(e["trash"]), Path(e["src"])
        if not tp.exists():
            return False, "삭제 대기함 폴더에 파일이 없음"
        if orig.exists():
            return False, "원래 위치에 같은 이름의 파일이 있음"
        orig.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tp), str(orig))
        try:
            tp.parent.rmdir()
        except OSError:
            pass
        return True, "원래 위치로 복원"
    return False, "복원 대상 아님"


RESTORE_ACTIONS = ("json 이동", "폴더 이동", "날짜 변경", "json 복사", "복원 · 삭제대기")


def restorable(e):
    return bool(e["ok"] and not e.get("restored") and not e.get("purged") and not e.get("legacy")
                and (e["action"] in RESTORE_ACTIONS or e["action"].startswith("삭제(")))


def batch_summary():
    """작업 묶음별 요약. 화면에 보내는 기록 건수 제한(log_limit)과 상관없이 전체 기록으로 계산한다."""
    bm = {}
    for e in read_log():
        b = bm.setdefault(e["batch"], dict(id=e["batch"], label=e["label"], ts=e["ts"],
                                           n=0, mv=0, cp=0, dl=0, fail=0, leg=0, rest=0))
        b["n"] += 1
        b["leg"] += bool(e.get("legacy"))
        if not e["ok"]:
            b["fail"] += 1
        elif e["action"] in ("json 이동", "폴더 이동"):
            b["mv"] += 1
        elif e["action"] == "json 복사":
            b["cp"] += 1
        elif e["action"].startswith("삭제"):
            b["dl"] += 1
        b["rest"] += restorable(e)
    return sorted(bm.values(), key=lambda b: b["ts"], reverse=True)


# ===============================================================
# 삭제 대기함 폴더 / 복원 (메뉴가 맡음)
# ===============================================================
def start_restore(ids):
    ids = list(ids)

    def work():
        byid = {e["id"]: e for e in read_log()}
        b = Batch("복원", autoflush=False)
        ok = fail = 0
        evs = []
        for n, eid in enumerate(ids, 1):
            e = byid.get(eid)
            if not e:
                fail += 1
            else:
                good, msg = _restore_one(e)
                if good:
                    evs.append(dict(ev="restored", id=eid))
                ok += good
                fail += not good
                b.rec("복원 · " + e["action"], e["dst"] or e["trash"], e["src"], ok=good, msg=msg)
            job_set(done=n, ok=ok, fail=fail)
        log_events(evs)
        b.finish()
        return f"복원 {ok}건 완료" + (f", 실패 {fail}건" if fail else "")

    return run_job("restore", "복원 중", work, total=len(ids))


# ------------------------------------------------------------ 삭제 대기함 폴더
TRASH_CACHE = {}


def _trash_key(root):
    """삭제 대기함 폴더·원위치 장부·작업 기록이 그대로면 같은 결과를 다시 쓰기 위한 표식 (폴더 안에 항목이 생기거나 없어지면 폴더 수정시각이 바뀜)"""
    def st(p):
        try:
            s = os.stat(p)
            return (s.st_mtime_ns, s.st_size)
        except OSError:
            return None
    return (str(root), st(root), st(root / JOURNAL_NAME), st(LOG_JSONL), opt("use_recycle"))


def trash_info():
    root = trash_root()
    key = _trash_key(root)
    if TRASH_CACHE.get("key") == key:
        return TRASH_CACHE["info"]
    n = size = 0
    files = set()
    if root.exists():
        for ed in os.scandir(root):                       # 삭제 대기함은 '폴더 하나 = 파일 하나' 구조라 두 단계만 훑으면 됨 (rglob 보다 훨씬 빠름)
            if ed.is_dir(follow_symlinks=False):
                for f in os.scandir(ed.path):
                    if f.is_file(follow_symlinks=False) and f.name != JOURNAL_NAME:
                        n += 1
                        size += f.stat().st_size
                        files.add(f.path)
    info = dict(count=n, size=size, path=str(root), windows=opt("use_recycle"))
    info.update(trash_health(files))
    TRASH_CACHE.update(key=key, info=info)
    return info


def start_purge():
    def work():
        root = trash_root()
        count = trash_info()["count"]
        backup_state("비우기 전", force=True)        # 영구 삭제 직전 기록·설정 백업
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)
        log_events([dict(ev="purged", id=e["id"]) for e in read_log()
                    if e["action"].startswith("삭제(") and e["ok"] and not e.get("restored")
                    and not e.get("purged") and e["trash"].startswith(str(root))])
        return f"영구 삭제 완료: {count}개 파일"

    return run_job("purge", "삭제 대기함 폴더 비우는 중", work, indeterminate=True)
