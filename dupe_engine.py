"""
중복관리 엔진 (dupe_engine.py)

중복 사진 찾기·폴더 우선순위·정리(삭제)를 맡는 '별도 프로세스'입니다.
직접 실행하지 말고 메뉴(takeout_manager.py)를 켜면 메뉴가 알아서 실행합니다.
이 엔진이 멈추거나 오류가 나도 사진·json 정리 엔진과 메뉴는 영향을 받지 않습니다.

* 검사 결과: takeout_dupe_groups.json, 해시 캐시: takeout_hash_cache.json / takeout_sha_cache.json (같은 폴더)
* 사진 폴더·환경설정은 메뉴가 보내 줍니다.
* 코드는 parts/dupe/ 폴더에 기능별로 나뉘어 있고, 이 파일이 불러옵니다.
"""
import takeout_common as C
from takeout_common import *
from pathlib import Path

def _load_parts(group):
    """parts/{group} 폴더의 파일을 번호 순서대로, 이 파일과 '같은 공간'에서 실행합니다.
    (ROOT·OPTS 같은 공용 값을 서로 바꿔 쓰기 때문에 한 덩어리처럼 동작해야 합니다)"""
    d = Path(__file__).resolve().parent / "parts" / group
    for f in sorted(d.glob("*.py")):
        exec(compile(f.read_text(encoding="utf-8"), str(f), "exec"), globals())


_load_parts("dupe")


if __name__ == "__main__":
    run_engine("dupe", "중복관리 엔진", 8766,
               {"/api/dupes/groups": g_groups, "/api/dupes/info": g_info, "/api/dupes/folders": g_folders,
                "/thumb": g_thumb, "/raw": g_raw},
               {"/api/dupes/start": p_start, "/api/dupes/more": p_more,
                "/api/dupes/folder-order": p_folder_order, "/api/dupes/apply": p_apply},
               on_config)
