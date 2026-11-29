# [parts/dupe/d4_apply.py] 중복 정리(삭제 대기함으로 이동) 적용
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ---------------------------------------------------------------- 적용
def _json_of(p: Path):
    """사진 한 장에 딸린 json 을 지금 폴더에서 다시 찾는다 (저장된 검사 결과의 경로는 낡았을 수 있어서)"""
    keys = set(image_keys(p.name))
    try:
        for q in p.parent.iterdir():
            if q.is_file() and q.suffix.lower() == ".json" and q.name.lower() not in skip_json() \
                    and json_key(q.name) in keys:
                return q
    except Exception:
        pass
    return None


def _shared_json(p: Path, jp: Path) -> bool:
    """같은 폴더의 다른 이미지(예: -edited 사본)도 이 json 을 쓰는지"""
    key = json_key(jp.name)
    try:
        for q in p.parent.iterdir():
            if q != p and q.is_file() and q.suffix.lower() != ".json" and key in image_keys(q.name):
                return True
    except Exception:
        return True
    return False


def start_apply(ids, allow_all=False):
    """allow_all=True 이면 한 그룹의 사진을 전부 지우는 것도 허용 (화면에서 경고를 확인받은 뒤에만 켬)"""
    want = {int(i) for i in ids}
    if not job_begin("dupes-apply", "중복 사진 정리 중", total=len(want)):
        return False

    def work():
        b = Batch("중복 사진 정리")
        ok = fail = done = 0
        try:
            with GROUPS_LOCK:
                for g in GROUPS:
                    dels = [m for m in g["members"] if m["id"] in want and not m["status"]]
                    if not dels:
                        continue
                    ids_del = {m["id"] for m in dels}
                    remain = [m for m in g["members"] if m["id"] not in ids_del and not m["status"]]
                    if not remain and not allow_all:
                        for m in dels:
                            m["status"] = "건너뜀(마지막 한 장은 지울 수 없음)"
                            fail += 1
                            done += 1
                        job_set(done=done, ok=ok, fail=fail)
                        continue
                    keeper = remain[0] if remain else None
                    for m in dels:
                        p = Path(m["path"])
                        jp = _json_of(p)
                        move_json = bool(jp and not _shared_json(p, jp))
                        if keeper and move_json and not _json_of(Path(keeper["path"])):  # 남기는 사진에 json 이 없으면 먼저 복사
                            dest = Path(keeper["dir"]) / (keeper["name"] + ".json")
                            good, _ = op_copy(b, jp, dest)
                            if good:
                                keeper["json"] = str(dest)
                        good, msg = op_trash(b, p, "이미지")
                        if good:
                            if move_json:
                                op_trash(b, jp, "json")
                            m["status"] = "삭제됨"
                            ok += 1
                        else:
                            m["status"] = msg
                            fail += 1
                        done += 1
                        job_set(done=done, ok=ok, fail=fail)
            b.finish()
            save_dup_groups()
            job_end(msg=f"사진 {ok}장 정리 완료" + (f", 실패 {fail}건" if fail else ""))
        except Exception as e:
            b.finish()
            save_dup_groups()
            job_end(error=str(e))

    threading.Thread(target=work, daemon=True).start()
    return True
