"""
아이폰 엔진 (iphone_engine.py)

아이폰 사진·동영상(HEIC·MOV 포함)의 출처 판정 · 중복 찾기 · 촬영일 정리를 맡는 '별도 프로세스'입니다.
직접 실행하지 말고 메뉴(takeout_manager.py)를 켜면 메뉴가 알아서 실행합니다.
검사는 읽기만 하고, 삭제는 항상 삭제 대기함 폴더로 옮기며 [작업기록·복원]에서 되돌릴 수 있습니다.
코드는 parts/iphone/ 폴더에 나뉘어 있고, 이 파일이 불러옵니다.
"""
import takeout_common as C
from takeout_common import *
from pathlib import Path


def _load_parts(group):
    d = Path(__file__).resolve().parent / "parts" / group
    for f in sorted(d.glob("*.py")):
        exec(compile(f.read_text(encoding="utf-8"), str(f), "exec"), globals())


_load_parts("iphone")


if __name__ == "__main__":
    run_engine("iphone", "아이폰 엔진", 8769,
               {"/api/ip/state": g_state, "/api/ip/groups": g_groups, "/api/ip/recommend": g_recommend,
                "/api/ip/dates": g_dates, "/api/ip/none.csv": g_none_csv, "/api/ip/thumb": g_thumb, "/api/ip/raw": g_raw},
               {"/api/ip/scan": p_scan, "/api/ip/match": p_match, "/api/ip/apply": p_apply,
                "/api/ip/date-apply": p_date_apply, "/api/ip/date-set": p_date_set, "/api/ip/organize": p_organize, "/api/ip/reveal": p_reveal},
               on_config)
