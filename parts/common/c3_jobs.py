# [parts/common/c3_jobs.py] 삭제 대기함 폴더 위치·진행 상태(JOB)·작업 실행(run_job)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ===============================================================
# 2. 진행 상태 / 작업 기록 / 파일 작업
# ===============================================================

def trash_root() -> Path:
    return ROOT.parent / opt("trash_name")


# ------------------------------------------------------------ 진행 상태
JOB = dict(running=False, kind="", phase="", done=0, total=0, msg="", error="",
           indeterminate=False, ok=0, fail=0, started=0.0, ended=0.0, seq=0)


def job_begin(kind, phase, total=0, indeterminate=False):
    with LOCK:
        if JOB["running"]:
            return False
        JOB.update(running=True, kind=kind, phase=phase, done=0, total=total, msg="", error="",
                   indeterminate=indeterminate, ok=0, fail=0, started=time.time(), seq=JOB["seq"] + 1)
        return True


def job_set(**kw):
    JOB.update(kw)


def job_end(msg="", error=""):
    JOB.update(running=False, msg=msg, error=error, indeterminate=False, ended=time.time())


def run_job(kind, phase, work, total=0, indeterminate=False):
    """작업 하나를 백그라운드로 실행. work() 가 돌려준 글자가 완료 메시지.
    오류는 여기서 한꺼번에 처리. 다른 작업이 이미 진행 중이면 False."""
    if not job_begin(kind, phase, total=total, indeterminate=indeterminate):
        return False

    def runner():
        try:
            job_end(msg=work() or "")
        except Exception as e:
            job_end(error=str(e))

    threading.Thread(target=runner, daemon=True).start()
    return True
