# [parts/common/c7_parallel.py] 병렬 처리 도우미 pmap (해시 계산 등을 스레드로 동시에)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

from collections import deque
from concurrent.futures import ThreadPoolExecutor


def worker_count():
    """환경설정 '동시에 읽을 사진 수(scan_threads)'. 메뉴가 아직 안 보냈거나 값이 이상하면 1(=하나씩)."""
    try:
        return max(1, int(OPTS.get("scan_threads", 1)))
    except (TypeError, ValueError):
        return 1


def pmap(fn, items, workers=None, window=256):
    """items 의 각 항목에 fn 을 스레드 여러 개로 동시에 실행하고, 결과를 '입력 순서 그대로' 하나씩 돌려준다.
    돌려주는 값은 (항목, 결과, 오류). fn 이 예외를 내면 결과는 None, 오류에 그 예외가 담긴다(전체 작업은 계속됨).
    workers 가 1 이면 예전처럼 하나씩 차례로 실행한다. 한 번에 최대 window 개만 미리 시작해 메모리를 아낀다.
    fn 은 서로 겹쳐 실행되어도 안전해야 한다(파일 읽기·해시 계산처럼 공용 값을 바꾸지 않는 일)."""
    n = worker_count() if workers is None else max(1, int(workers))
    if n <= 1:
        for x in items:
            try:
                yield x, fn(x), None
            except Exception as e:
                yield x, None, e
        return
    q = deque()
    it = iter(items)
    ex = ThreadPoolExecutor(max_workers=n)

    def refill():
        while len(q) < window:
            try:
                x = next(it)
            except StopIteration:
                return False
            q.append((x, ex.submit(fn, x)))
        return True

    try:
        more = refill()
        while q:
            x, f = q.popleft()
            try:
                r, err = f.result(), None
            except Exception as e:
                r, err = None, e
            yield x, r, err
            if more:
                more = refill()
    finally:          # 중간에 멈춰도(취소·오류) 남은 일을 정리
        for _x, f in q:
            f.cancel()
        ex.shutdown(wait=True)
