"""
사진뷰어 엔진 (viewer_engine.py)

정리가 끝난 사진을 년/월/일별 · 사람별 · 지도 · 검색 · 폴더별로 보여 주는 '별도 프로세스'입니다.
직접 실행하지 말고 메뉴(takeout_manager.py)를 켜면 메뉴가 알아서 실행합니다.
이 엔진이 멈추거나 오류가 나도 다른 엔진과 메뉴는 영향을 받지 않습니다.

* 사진은 읽기만 합니다. 단 하나의 예외: 확대 보기의 🗑 또는 [☑ 선택]으로 고른 사진은 '삭제대기'로 옮깁니다(작업 기록에 남아 복원 가능, parts/viewer/v7_trash.py).
  즐겨찾기·장소 이름·얼굴 이름은 takeout_viewer.db 에만 저장합니다.
* 색인(takeout_viewer.db) 과 썸네일 보관함(takeout_viewer_cache/)은 지워도 사진엔 영향이 없고, 다시 색인하면 됩니다.
* 코드는 parts/viewer/ 폴더에 기능별로 나뉘어 있고, 이 파일이 불러옵니다.
"""
import takeout_common as C
from takeout_common import *
from pathlib import Path

def _load_parts(group):
    """parts/{group} 폴더의 파일을 번호 순서대로, 이 파일과 '같은 공간'에서 실행합니다."""
    d = Path(__file__).resolve().parent / "parts" / group
    for f in sorted(d.glob("*.py")):
        exec(compile(f.read_text(encoding="utf-8"), str(f), "exec"), globals())


_load_parts("viewer")


if __name__ == "__main__":
    run_engine("viewer", "사진뷰어 엔진", 8768, GET_ROUTES, POST_ROUTES, on_config)
