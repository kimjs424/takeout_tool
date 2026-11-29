# [parts/common/c5_fileops.py] 파일 이동/복사/삭제대기 (모두 작업 기록에 남음)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

class Batch:
    def __init__(self, label, autoflush=True):
        self.id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:3]
        self.label = label
        self.buf = []
        self.autoflush = autoflush

    def rec(self, action, src="", dst="", trash="", ok=True, msg="", eid=None, **extra):
        e = dict(id=eid or uuid.uuid4().hex[:10], batch=self.id, label=self.label, ts=_now(),
                 action=action, src=str(src), dst=str(dst), trash=str(trash), ok=ok, msg=msg,
                 restored=False, purged=False)
        e.update(extra)
        self.buf.append(e)
        if self.autoflush and len(self.buf) >= 200:
            self.flush()
        return e

    def flush(self):
        if not self.buf:
            return
        log_events(self.buf)   # 한 번에 덧붙임
        self.buf = []

    def finish(self):
        self.flush()
        if opt("auto_csv"):
            write_csv(read_log())


# ------------------------------------------------------------ 파일 작업 (모두 기록됨)
def _file_op(b, action, fn, src, dst, mkdir=False):
    """파일 하나를 옮기거나 복사하고 기록을 남긴다. 반환: (성공 여부, 메시지)"""
    s, d = Path(src), Path(dst)
    try:
        if not s.exists():
            b.rec(action, s, d, ok=False, msg="원본 없음")
            return False, "원본 없음"
        if d.exists():
            b.rec(action, s, d, ok=False, msg="대상에 이미 있음")
            return False, "대상에 이미 있음"
        if mkdir:
            d.parent.mkdir(parents=True, exist_ok=True)
        fn(str(s), str(d))
        b.rec(action, s, d)
        return True, "완료"
    except Exception as e:
        b.rec(action, s, d, ok=False, msg=str(e))
        return False, f"오류: {e}"


def op_move(b, src, dst):
    return _file_op(b, "json 이동", shutil.move, src, dst)


def op_copy(b, src, dst):
    return _file_op(b, "json 복사", shutil.copy2, src, dst)


JOURNAL_NAME = "_origins.jsonl"      # 삭제 대기함 폴더 안의 '원래 위치' 장부 (작업 기록을 잃어도 원위치를 알 수 있게 함)


def trash_journal(eid, src, dest, kind):
    """삭제 대기함으로 옮긴 파일의 원래 경로를 삭제 대기함 폴더 안 장부(덧붙이기)에 남긴다. 실패해도 삭제 작업은 계속"""
    try:
        with LOCK, open(trash_root() / JOURNAL_NAME, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(id=eid, src=str(src), trash=str(dest), kind=kind, ts=_now()), ensure_ascii=False) + "\n")
    except OSError:
        pass


def op_trash(b, path, kind):
    """kind: 'json' 또는 '이미지'"""
    p = Path(path)
    action = f"삭제({kind})"
    try:
        if not p.exists():
            b.rec(action, p, ok=False, msg="원본 없음")
            return False, "원본 없음"
        if opt("use_recycle"):
            from send2trash import send2trash
            send2trash(str(p))
            b.rec(action, p, trash="(Windows 휴지통)")
        else:
            eid = uuid.uuid4().hex[:10]
            dest = trash_root() / eid / p.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dest))
            trash_journal(eid, p, dest, kind)
            b.rec(action, p, trash=dest, eid=eid)
        return True, "완료"
    except Exception as e:
        b.rec(action, p, ok=False, msg=str(e))
        return False, f"오류: {e}"
