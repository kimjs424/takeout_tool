# [parts/common/c1_settings.py] 경로·전역 설정값·설정 파일(takeout_settings.json) 읽기/쓰기·configure
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

BASE = Path(__file__).resolve().parent
SETTINGS_FILE = BASE / "takeout_settings.json"
LOG_JSONL = BASE / "takeout_action_log.jsonl"
LOG_CSV = BASE / "takeout_action_log.csv"
LOCK = threading.RLock()

# 아래 값은 메뉴가 엔진에게 보내 주는 '현재 설정'으로 바뀝니다 (엔진이 혼자 켜졌을 때의 임시 기본값)
ROOT = Path(r"D:\photo\Takeout")
ORDER = ["최근년도별", "NEW", "OLD", "Google 포토"]
OPTS = {}              # 환경설정 값 전체 (메뉴가 기본값까지 합쳐서 보내 줌)
CONFIGURED = [False]   # 메뉴에게서 설정을 받았는지

ACTIONABLE = ("json 이동", "json 복사", "휴지통(예정)")
DUPJ = "json 중복(삭제 예정)"            # 같은 사진에 붙은 json 이 여러 개일 때, 같은 정보인 것을 삭제 대기함으로
DUPJ_CHK = "json 중복(정보가 다름·확인)"    # 같은 사진의 json 인데 촬영일·위치·사람 등이 달라 사람이 확인해야 하는 것
DATE_ORDERS = ["json → EXIF → 파일명", "EXIF → json → 파일명"]
DATE_FALLBACKS = ["사용 안 함 (찾지 못한 파일은 건드리지 않음)", "기존 파일 날짜 중 이른 쪽 (만든/수정 날짜 통일)",
                  "폴더 이름의 연도 (그해 1월 1일 낮 12시)"]
SAME_CHOICES = ["건너뜀 (출발 폴더에 그대로 둠)", "원본을 삭제대기 폴더로 이동"]
DIFF_CHOICES = ["이름 뒤에 번호를 붙여 이동", "건너뜀 (이동하지 않음)", "이름 뒤에 출발 폴더 연도를 붙여 이동 (예: IMG_1234_2020.jpg)"]


def opt(key):
    return OPTS[key]


def img_ext():
    return {e for e in str(opt("image_ext")).split(",") if e}


def skip_json():
    return {x.strip().lower() for x in str(opt("skip_json")).split(",") if x.strip()}


# ------------------------------------------------------------ 설정 파일 (takeout_settings.json)
def _read_settings():
    try:
        d = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _write_settings(update):
    """takeout_settings.json 에 일부 항목만 갱신 (메뉴·엔진이 각자 자기 항목만 고치고, 나머지는 그대로 둠)"""
    with LOCK:
        d = _read_settings()
        d.update(update)
        tmp = SETTINGS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(SETTINGS_FILE)


def configure(cfg):
    """메뉴가 보낸 설정을 적용. 반환: (처음 받는 것인지, 사진 폴더/순서가 바뀐 것인지)"""
    global ROOT, ORDER
    new_root, new_order = Path(cfg["root"]), [str(x) for x in cfg["order"]]
    first = not CONFIGURED[0]
    changed = (not first) and (new_root != ROOT or new_order != ORDER)
    ROOT, ORDER = new_root, new_order
    OPTS.clear()
    OPTS.update(cfg["opts"])
    CONFIGURED[0] = True
    return first, changed
