"""
사진·json 정리 · 폴더 이동 · 날짜 정보 보완 엔진 (json_engine.py)

구글 포토 Takeout 의 json 정리 계획/적용, 연도별 폴더 이동, 촬영 날짜로 파일 날짜 맞추기(날짜 정보 보완)를 맡는 '별도 프로세스'입니다.
직접 실행하지 말고 메뉴(takeout_manager.py)를 켜면 메뉴가 알아서 실행합니다.
이 엔진이 멈추거나 오류가 나도 중복관리 엔진과 메뉴는 영향을 받지 않습니다.

* 사진 폴더·환경설정은 메뉴가 보내 줍니다.
* 코드는 parts/json/ 폴더에 기능별로 나뉘어 있고, 이 파일이 불러옵니다.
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


_load_parts("json")


if __name__ == "__main__":
    run_engine("json", "json·이동·날짜 엔진", 8767,
               {"/api/plan": g_plan, "/api/date/plan": g_date_plan, "/api/date/none.csv": g_date_none_csv,
                "/api/date/rows": g_date_rows, "/api/date/thumb": g_date_thumb, "/api/date/gap9": g_date_gap9, "/api/date/gap9-ids": g_date_gap9_ids, "/api/date/fy": g_date_fy, "/api/date/tz": g_date_tz, "/api/date/raw": g_date_raw, "/api/date/mkjson": g_date_mkjson, "/api/move/plan": g_move_plan, "/api/move/rows": g_move_rows},
               {"/api/rescan": p_rescan, "/api/apply": p_apply, "/api/date/plan": p_date_plan,
                "/api/date/apply": p_date_apply, "/api/date/reveal": p_date_reveal, "/api/date/mkjson": p_date_mkjson, "/api/date/gap9-scan": p_date_gap9_scan,
                "/api/date/gap9-decide": p_date_gap9_decide, "/api/date/gap9-auto": p_date_gap9_auto, "/api/date/gap9-sel": p_date_gap9_sel, "/api/date/gap9-unfix": p_date_gap9_unfix, "/api/date/fy-apply": p_date_fy_apply, "/api/date/fy-move": p_date_fy_move, "/api/date/tz-apply": p_date_tz_apply, "/api/move/plan": p_move_plan, "/api/move/apply": p_move_apply},
               on_config)
