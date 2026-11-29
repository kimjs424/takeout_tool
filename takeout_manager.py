"""
사진 관리 도우미 - 메뉴 (takeout_manager.py)

화면(메뉴)은 여기 한 곳에 있고, 실제 작업은 기능별 '엔진'이 별도 프로세스로 따로 돕니다.
  takeout_manager.py  메뉴: 화면, 설정, 작업기록·복원, 삭제 대기함 폴더, 엔진 실행/감시
  dupe_engine.py      중복관리 엔진 (검사·폴더 우선순위·정리)
  json_engine.py      사진·json 정리 · 폴더 이동 · 날짜 정보 보완 엔진
  viewer_engine.py     사진뷰어 엔진 (색인 · 날짜/사람/지도/검색)
  takeout_common.py   공통 코드 (설정 받기, 폴더 스캔, 진행 상태, 작업 기록)
4개 파일과 parts/·ui/ 폴더를 같은 위치에 두고 메뉴만 실행하면 됩니다. 엔진은 메뉴가 알아서 켜고 끕니다.
  (코드는 parts/ 폴더에 기능별로, 화면은 ui/ 폴더에 나뉘어 있습니다. 자세한 지도는 README.txt)

준비:  py -m pip install pillow
실행:  py takeout_manager.py      -> 브라우저에 http://127.0.0.1:8765 가 자동으로 열림

* 한 엔진이 멈추거나 오류가 나도 다른 엔진과 메뉴는 계속 동작합니다. 화면 위쪽에 엔진 상태가 표시되고,
  꺼진 엔진은 [↻ 시작] 으로 다시 켤 수 있습니다(예기치 않게 꺼지면 메뉴가 자동으로 다시 켜 봅니다).
* 서로 다른 엔진의 작업(예: 중복 검사 + json 스캔)은 동시에 돌릴 수 있습니다.
* 사진 폴더와 폴더 확인 순서는 화면의 [⚙ 폴더설정] 탭에서 고르면 takeout_settings.json 에 저장되고, 엔진들에게 전달됩니다.
* 작업 기록은 takeout_action_log.jsonl 파일 '하나'로 관리됩니다. (엑셀용 CSV는 화면의 [⬇ 로그 CSV 받기]로 언제든 받기)
  메뉴와 엔진이 동시에 기록해도 겹치지 않게, 복원/영구삭제 표시도 기존 줄을 고치지 않고 덧붙입니다.
* 중복 검사 결과는 takeout_dupe_groups.json, 해시 캐시는 takeout_hash_cache.json / takeout_sha_cache.json 에 저장됩니다.
* 포트 번호(메뉴·엔진 2개), 삭제 대기함 폴더, 중복 검사 민감도 등 그 밖의 설정은 화면의 [🛠 환경설정] 탭에서 관리합니다.
* 삭제는 '진짜 삭제'가 아니라 Takeout 폴더 옆의 Takeout_삭제 대기함 폴더로 이동하며,
  화면의 '작업기록·복원' 탭에서 복원/영구삭제를 할 수 있습니다.
"""
import atexit
import subprocess
import urllib.error
import urllib.request
import webbrowser

import takeout_common as C
from takeout_common import *
from pathlib import Path

def _load_parts(group):
    """parts/{group} 폴더의 파일을 번호 순서대로, 이 파일과 '같은 공간'에서 실행합니다.
    (ROOT·OPTS 같은 공용 값을 서로 바꿔 쓰기 때문에 한 덩어리처럼 동작해야 합니다)"""
    d = Path(__file__).resolve().parent / "parts" / group
    for f in sorted(d.glob("*.py")):
        exec(compile(f.read_text(encoding="utf-8"), str(f), "exec"), globals())


_load_parts("menu")


if __name__ == "__main__":
    main()
