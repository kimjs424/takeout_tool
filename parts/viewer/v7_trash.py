# [parts/viewer/v7_trash.py] 사진 삭제 → '삭제대기'로 보내기 (작업 기록에 남아 [작업기록·복원] 탭에서 되돌릴 수 있음)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
# 뷰어는 평소 사진을 읽기만 합니다. 이 기능만 예외로, 고른 사진을 정리 도구(중복 정리)와 똑같은 방식(op_trash)으로
# 삭제 대기함 폴더(또는 Windows 휴지통)로 옮기고, 모두 작업 기록에 남깁니다. 영구 삭제는 하지 않습니다.
# 복원한 사진은 [색인 갱신]을 누르면 뷰어에 다시 나타납니다.
#   · p_trash       확대 보기의 🗑: 한 번에 300장까지, 바로 처리
#   · p_trash_bulk  화면 선택·일괄 삭제: ids 를 직접 주거나, 조건(filter)+제외(exclude)로 대상을 서버가 계산. 진행 바가 나오는 작업으로 실행
#   · p_trash_stop  일괄 작업 중지 (지금 처리 중인 묶음까지만 하고 멈춤)

TRASH_MAX = 300        # 확대 보기 삭제 한 번에 보낼 수 있는 장수
BULK_MAX = 100000      # 일괄 삭제 한 번에 보낼 수 있는 장수
BULK_CHUNK = 100       # 일괄 삭제: 이 장수마다 DB 저장·기록 저장·진행 표시
TRASH_STOP = threading.Event()


def _inside_root(p):
    """사진 폴더 안의 파일일 때만 True (그 밖의 경로는 절대 건드리지 않음)"""
    try:
        return C.ROOT.resolve() in Path(p).resolve().parents
    except OSError:
        return False


def trash_photos(c, b, ids):
    """ids 의 사진을 삭제 대기함으로 보내고 색인에서 뺀다 (커밋은 부른 쪽에서). 돌려주는 값: (처리된 id들, 실패 목록, 이미 없던 파일 수)"""
    sent, failed, gone = [], [], 0
    for pid in ids:
        r = c.execute("SELECT path, jpath FROM photos WHERE id=?", (pid,)).fetchone()
        if not r:
            failed.append(dict(id=pid, msg="색인에 없는 사진"))
            continue
        p = Path(r["path"])
        if not _inside_root(p):
            failed.append(dict(id=pid, msg="사진 폴더 밖의 파일은 건드리지 않습니다"))
            continue
        if not p.exists():                  # 이미 없는 파일: 색인에서만 정리
            gone += 1
        else:
            good, msg = op_trash(b, p, "이미지")
            if not good:
                failed.append(dict(id=pid, msg=msg))
                continue
            jp = r["jpath"]                 # 짝이 되는 json: 다른 사진이 같이 쓰지 않을 때만 함께 보냄
            if jp and _inside_root(jp) and Path(jp).is_file():
                if not c.execute("SELECT COUNT(*) FROM photos WHERE jpath=? AND id<>?", (jp, pid)).fetchone()[0]:
                    op_trash(b, jp, "json")
        for t in ("people", "tags", "emb", "faces", "fscan"):
            c.execute(f"DELETE FROM {t} WHERE pid=?", (pid,))
        c.execute("DELETE FROM photos WHERE id=?", (pid,))   # 즐겨찾기 기억(userfav)은 남겨 둠 → 복원하면 별표 유지
        sent.append(pid)
    return sent, failed, gone


def _busy():
    return dict(ok=False, error="색인·분석 등 다른 작업이 진행 중입니다. 끝난 뒤에 다시 시도하세요.")


def p_trash(body):
    raw = body.get("ids")
    if not isinstance(raw, list) or not raw:
        return dict(ok=False, error="삭제 대기함으로 보낼 사진이 없습니다.")
    try:
        ids = sorted({int(i) for i in raw})
    except (TypeError, ValueError):
        return dict(ok=False, error="사진 번호가 올바르지 않습니다.")
    if len(ids) > TRASH_MAX:
        return dict(ok=False, error=f"한 번에 {TRASH_MAX}장까지 보낼 수 있습니다.")
    if JOB.get("running"):      # 색인·분석이 같은 DB 를 쓰는 중이면 충돌하지 않게 기다리게 함
        return _busy()
    b = Batch("사진 뷰어 삭제")
    c = db()
    try:
        sent, failed, gone = trash_photos(c, b, ids)
        c.commit()
    finally:
        c.close()
        b.finish()
    return dict(ok=bool(sent) or not failed, ids=sent, failed=failed, gone=gone,
                error=failed[0]["msg"] if failed and not sent else "")


def _bulk_ids(body):
    """일괄 삭제 대상 계산 → (id 목록, 오류 문구). ids 를 직접 받거나, filter(+exclude, expect)로 서버가 계산한다."""
    raw = body.get("ids")
    if isinstance(raw, list):
        try:
            ids = sorted({int(i) for i in raw})
        except (TypeError, ValueError):
            return None, "사진 번호가 올바르지 않습니다."
    elif isinstance(body.get("filter"), dict):
        qs = {str(k): [str(v)] for k, v in body["filter"].items()
              if k not in ("sort", "offset", "limit") and v not in ("", None, False)}
        if not qs:      # 조건이 하나도 없으면 '라이브러리 전체'라서 막음
            return None, "조건 없이 전체를 삭제 대기함으로 보낼 수는 없습니다. 연도·폴더·사람 등으로 범위를 좁혀 주세요."
        try:
            excl = {int(i) for i in (body.get("exclude") or [])}
            expect = int(body["expect"]) if body.get("expect") is not None else None
        except (TypeError, ValueError):
            return None, "요청 내용이 올바르지 않습니다."
        where, args = build_where(qs)
        c = db()
        try:
            ids = [r[0] for r in c.execute(f"SELECT id FROM photos{where} ORDER BY id", args) if r[0] not in excl]
        finally:
            c.close()
        if expect is not None and expect != len(ids):
            return None, (f"조건에 맞는 사진이 지금 {len(ids):,}장으로, 선택하신 {expect:,}장과 다릅니다. "
                          "목록을 새로 고친 뒤 다시 선택해 주세요.")
    else:
        return None, "삭제 대기함으로 보낼 사진이 없습니다."
    if not ids:
        return None, "삭제 대기함으로 보낼 사진이 없습니다."
    if len(ids) > BULK_MAX:
        return None, f"한 번에 {BULK_MAX:,}장까지 보낼 수 있습니다."
    return ids, ""


def p_trash_bulk(body):
    if JOB.get("running"):
        return _busy()
    ids, err = _bulk_ids(body)
    if err:
        return dict(ok=False, error=err)
    TRASH_STOP.clear()

    def work():
        b = Batch("사진 뷰어 삭제")
        sent = fail = 0
        stopped = False
        c = db()
        try:
            for i in range(0, len(ids), BULK_CHUNK):
                if TRASH_STOP.is_set():
                    stopped = True
                    break
                s, f, _g = trash_photos(c, b, ids[i:i + BULK_CHUNK])
                c.commit()
                b.flush()                # 작업 기록도 묶음마다 저장 (중간에 꺼져도 남음)
                sent += len(s)
                fail += len(f)
                job_set(done=min(i + BULK_CHUNK, len(ids)), ok=sent, fail=fail)
        finally:
            c.close()
            b.finish()
        msg = f"삭제 대기함으로 {sent:,}장"
        if fail:
            msg += f" · 실패 {fail:,}장"
        if stopped:
            msg += f" · 중지됨 (나머지 {len(ids) - sent - fail:,}장은 그대로)"
        return msg

    started = run_job("viewer-trash", "삭제 대기함으로 보내는 중", work, total=len(ids))
    return dict(ok=started, count=len(ids), error="" if started else _busy()["error"])


def p_trash_stop(body):
    TRASH_STOP.set()
    return dict(ok=True)
