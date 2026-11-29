# [parts/menu/m1_options.py] 기본 설정값·환경설정 항목(OPT_SCHEMA)·저장
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# =============================================================== 설정
# 아래 값은 '처음 실행할 때의 기본값'입니다. (ROOT / ORDER = 사진 폴더 / 폴더 확인 순서: 위에 있을수록 우선)
# 화면의 [⚙ 폴더설정] 에서 바꾸면 takeout_settings.json 에 저장되고, 다음 실행부터는 그 값이 우선합니다.
C.ROOT = Path(r"D:\photo\Takeout")
C.ORDER = ["최근년도별", "NEW", "OLD", "Google 포토"]   # 폴더 확인 순서 (위에 있을수록 우선)
TRASH_NAME = "Takeout_삭제대기"
AUTO_CSV = False   # True 면 작업할 때마다 takeout_action_log.csv 파일도 같이 갱신 (기본은 로그 파일 하나만 유지)
PORT = 8765
USE_WINDOWS_RECYCLE = False   # True 면 Windows 휴지통 사용 (pip install send2trash 필요, 복원은 휴지통에서 직접)
IMG_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff"}
ENGINE_PORT_DUPE = 8766   # 처리 프로그램이 쓰는 포트 (메뉴 포트 +1, +2)
ENGINE_PORT_JSON = 8767
ENGINE_PORT_VIEWER = 8768
ENGINE_PORT_IPHONE = 8769

# ------------------------------------------------------------ 환경설정
# 위쪽 '설정' 상수들(PORT, TRASH_NAME 등)은 '처음 실행할 때의 기본값'입니다.
# 화면의 [🛠 환경설정] 에서 바꾸면 takeout_settings.json 의 "options" 에 '바뀐 것만' 저장됩니다.
# 새 설정을 추가하려면 OPT_SCHEMA 에 항목을 하나 넣고, 코드에서 opt("키") 로 읽으면 화면에 자동으로 나타납니다.
# type: int(숫자) | bool(켜짐/꺼짐) | multi(여러 개 선택) | str(글자)
DATE_ORDERS = ["json → EXIF → 파일명", "EXIF → json → 파일명"]
DATE_FALLBACKS = ["사용 안 함 (찾지 못한 파일은 건드리지 않음)", "기존 파일 날짜 중 이른 쪽 (만든/수정 날짜 통일)",
                  "폴더 이름의 연도 (그해 1월 1일 낮 12시)"]
SAME_CHOICES = ["건너뜀 (출발 폴더에 그대로 둠)", "원본을 삭제대기 폴더로 이동"]
DIFF_CHOICES = ["이름 뒤에 번호를 붙여 이동", "건너뜀 (이동하지 않음)", "이름 뒤에 출발 폴더 연도를 붙여 이동 (예: IMG_1234_2020.jpg)"]
OPT_SCHEMA = [
    # ---- 기본 동작
    dict(key="actions", group="기본 동작", label="적용할 작업 종류", type="multi",
         default=list(ACTIONABLE), options=list(ACTIONABLE), required=True,
         desc="[사진·json 정리] 탭의 '선택 적용'으로 실제 실행할 작업 종류입니다. 체크를 뺀 종류는 목록에 보여도 실행되지 않고 건수에서도 빠집니다."),
    dict(key="auto_scan", group="기본 동작", label="시작할 때 자동 스캔", type="bool", default=True,
         desc="프로그램을 켜면 바로 폴더를 스캔해 사진·json 정리 목록을 만듭니다. 사진이 아주 많으면 꺼 두고 필요할 때만 '다시 스캔'을 누르세요."),
    dict(key="auto_open", group="기본 동작", label="시작할 때 브라우저 자동 열기", type="bool", default=True,
         desc="프로그램을 켜면 기본 브라우저로 화면을 엽니다. 끄면 주소(http://127.0.0.1:포트)를 직접 입력해 접속하세요."),
    dict(key="port", group="기본 동작", label="포트 번호", type="int", default=PORT, min=1024, max=65535, restart=True,
         desc="브라우저 접속 주소의 포트입니다. 다른 프로그램과 겹칠 때 바꾸세요. 프로그램을 껐다 켜야 적용됩니다."),
    dict(key="engine_port_dupe", group="기본 동작", label="중복관리 처리 프로그램 포트", type="int", default=ENGINE_PORT_DUPE,
         min=1024, max=65535, restart=True,
         desc="중복관리 처리 프로그램(별도 프로세스)이 쓰는 포트입니다. 메뉴·다른 처리 프로그램과 겹치면 안 됩니다. 프로그램을 껐다 켜야 적용됩니다."),
    dict(key="engine_port_json", group="기본 동작", label="json·이동·날짜 처리 프로그램 포트", type="int", default=ENGINE_PORT_JSON,
         min=1024, max=65535, restart=True,
         desc="사진·json 정리·폴더 이동·날짜 정보 보완 처리 프로그램(별도 프로세스)이 쓰는 포트입니다. 메뉴·다른 처리 프로그램과 겹치면 안 됩니다. 프로그램을 껐다 켜야 적용됩니다."),
    dict(key="engine_port_viewer", group="기본 동작", label="사진뷰어 처리 프로그램 포트", type="int", default=ENGINE_PORT_VIEWER,
         min=1024, max=65535, restart=True,
         desc="사진뷰어 처리 프로그램(별도 프로세스)이 쓰는 포트입니다. 메뉴·다른 처리 프로그램과 겹치면 안 됩니다. 프로그램을 껐다 켜야 적용됩니다."),
    dict(key="engine_port_iphone", group="기본 동작", label="아이폰 처리 프로그램 포트", type="int", default=ENGINE_PORT_IPHONE,
         min=1024, max=65535, restart=True,
         desc="아이폰·카톡 사진 처리 프로그램(별도 프로세스)이 쓰는 포트입니다. 메뉴·다른 처리 프로그램과 겹치면 안 됩니다. 프로그램을 껐다 켜야 적용됩니다."),
    dict(key="ip_copy_diff", group="아이폰·카톡 사진", label="연사 의심 묶음에서 '같은 사진(복사본)'으로 보는 그림 차이", type="int", default=3, min=0, max=20,
         desc="밀리초 정보가 없는 사진끼리(또는 밀리초가 있는 컷과) 그림을 비교해, 차이가 이 값 이하면 같은 사진의 백업·복사본으로 판단합니다(0~20, 0=완전 같음). "
              "값이 크면 더 많이 복사본으로 보지만 서로 다른 연사 컷을 같은 사진으로 잘못 볼 수 있습니다. 보통 3 이면 충분합니다."),
    dict(key="ip_match_dist", group="아이폰·카톡 사진", label="카톡·정보 없는 사진 원본 찾기 민감도", type="int", default=6, min=0, max=7,
         desc="촬영일이 없는 사진(카톡 저장본 등)을 그림이 같은 원본과 짝지을 때 허용하는 차이입니다(0~7). 클수록 더 많이 찾지만 다른 사진을 잘못 짝지을 수 있습니다. 보통 6 이면 충분합니다."),
    # ---- 삭제 · 기록
    dict(key="trash_name", group="삭제 · 기록", label="삭제 대기함 폴더 이름", type="str", default=TRASH_NAME, check="name",
         desc="삭제한 파일을 영구 삭제 전까지 보관하는 폴더 이름입니다(사진 폴더 바로 옆에 생김). "
              "이름을 바꾸면 기존 폴더에 남은 파일은 새 폴더로 옮겨지지 않으니, 바꾸기 전에 복원/영구삭제를 먼저 정리하세요."),
    dict(key="restore_folder", group="삭제 · 기록", label="삭제 대기함 복원 폴더 이름", type="str", default="삭제복원",
         desc="삭제 대기함에서 복원할 때 원래 위치를 모르는 파일(또는 원위치에 다른 파일이 있는 파일)을 넣을 폴더 이름입니다. 사진 폴더 안에 '이름/삭제한 날짜/' 로 만들어집니다."),
    dict(key="backup_keep", group="삭제 · 기록", label="자동 백업 보관 개수", type="int", default=30, min=5, max=200,
         desc="작업 기록·설정 파일을 takeout_backup 폴더에 자동으로 백업해 두는 개수입니다 (프로그램을 켤 때, 켜 둔 동안 12시간마다, 삭제 대기함 비우기 직전). "
              "내용이 바뀌지 않았으면 새로 만들지 않고, 개수를 넘으면 오래된 것부터 지웁니다. '비우기 전' 백업은 30일 동안 따로 보관합니다."),
    dict(key="backup_viewer_db", group="삭제 · 기록", label="백업에 뷰어 색인 DB 포함", type="bool", default=True,
         desc="사람 이름·즐겨찾기·장소 이름이 들어 있는 사진뷰어 색인(takeout_viewer.db)도 백업합니다 (최근 3개만 보관). 용량이 크면 끄세요."),
    dict(key="use_recycle", group="삭제 · 기록", label="Windows 휴지통 사용", type="bool", default=USE_WINDOWS_RECYCLE,
         desc="켜면 삭제 파일을 삭제 대기함 대신 Windows 휴지통으로 보냅니다. send2trash 설치가 필요하고, "
              "복원은 이 프로그램이 아니라 휴지통에서 직접 해야 합니다."),
    dict(key="auto_csv", group="삭제 · 기록", label="작업할 때마다 CSV 파일도 갱신", type="bool", default=AUTO_CSV,
         desc="켜면 takeout_action_log.csv 파일을 매번 같이 갱신합니다. 끄면 기록은 jsonl 하나만 유지하고, CSV는 [로그 CSV 받기]로 그때그때 받습니다."),
    dict(key="log_limit", group="삭제 · 기록", label="작업 기록 최대 표시 건수", type="int", default=5000, min=100, max=100000,
         desc="[작업기록·복원] 탭에 최근 것부터 불러올 최대 건수입니다. 기록 파일 자체와 CSV 내보내기는 전체가 유지됩니다."),
    # ---- 중복 사진 검사
    dict(key="dup_loose", group="중복관리 검사", label="'비슷한 것까지 찾기' 기준", type="int", default=7, min=0, max=20,
         desc="값이 클수록 더 많이 비슷한 사진으로 묶습니다(그만큼 엉뚱하게 묶일 가능성도 커짐). 0이면 거의 똑같은 것만."),
    dict(key="dup_strict", group="중복관리 검사", label="'아주 비슷한 것만' 기준", type="int", default=3, min=0, max=20,
         desc="더 엄격한 검사 기준입니다. '비슷한 것까지 찾기' 값보다 크면 안 됩니다."),
    dict(key="exact_all_files", group="중복관리 검사", label="'완전 동일만' 검사에 모든 파일 포함", type="bool", default=False,
         desc="꺼짐: 이미지 확장자 파일만 비교합니다. 켜짐: 동영상 등 json 이 아닌 모든 파일을 비교합니다(파일이 커서 오래 걸리고, "
              "동영상은 미리보기가 나오지 않습니다). '완전 동일만 찾기'에만 적용됩니다."),
    # ---- 폴더 이동 (📦 폴더 이동 탭의 처음 선택값)
    dict(key="move_json", group="폴더 이동", label="json 도 함께 이동", type="bool", default=True,
         desc="사진과 짝이 되는 json(촬영 날짜 등 정보)을 사진과 같이 옮깁니다. 끄면 json 파일은 출발 폴더에 그대로 남습니다."),
    dict(key="move_recursive", group="폴더 이동", label="하위 폴더까지 포함", type="bool", default=False,
         desc="켜면 출발 폴더 안의 하위 폴더 파일도 같은 구조로 옮깁니다. 끄면 출발 폴더 바로 안의 파일만 옮깁니다."),
    dict(key="move_same", group="폴더 이동", label="도착에 같은 이름·같은 내용이 이미 있을 때", type="choice",
         default=SAME_CHOICES[0], options=SAME_CHOICES,
         desc="같은 이름의 파일이 도착에 있고 내용도 완전히 같을 때의 처리입니다. '삭제대기'를 고르면 출발 쪽 원본을 삭제 대기함 폴더로 보내 중복이 사라집니다(복원 가능)."),
    dict(key="move_diff", group="폴더 이동", label="도착에 같은 이름·다른 내용이 이미 있을 때", type="choice",
         default=DIFF_CHOICES[0], options=DIFF_CHOICES,
         desc="이름만 같고 내용이 다른 파일은 덮어쓰지 않습니다. '번호 붙여 이동'은 IMG_1(1).jpg 처럼, '연도를 붙여 이동'은 IMG_1_2020.jpg 처럼 이름을 바꿔 옮기고(연도는 출발 폴더 이름에서 가져옴), 짝 json 이름도 맞춰 바꿉니다."),
    dict(key="move_create", group="폴더 이동", label="도착에 없는 연도 폴더 새로 만들기", type="bool", default=False,
         desc="'상위 폴더 기준'에서 출발에만 있는 연도를 도착 폴더 안에 출발 폴더 이름 그대로 새로 만들어 옮깁니다. 끄면 그 연도는 건너뜁니다."),
    # ---- 날짜 정보 보완 (🕒 날짜 정보 보완 탭의 처음 선택값)
    dict(key="date_order", group="날짜 정보 보완", label="촬영 날짜를 찾는 순서", type="choice", default=DATE_ORDERS[0], options=DATE_ORDERS,
         desc="json: 구글 Takeout 의 photoTakenTime(촬영 시각). EXIF: 사진 파일 안에 든 촬영 시각(카메라·폰 사진). 앞의 것에서 못 찾으면 다음 것을 씁니다."),
    dict(key="date_fallback", group="날짜 정보 보완", label="촬영 날짜를 못 찾았을 때 대신 쓸 날짜", type="choice",
         default=DATE_FALLBACKS[0], options=DATE_FALLBACKS,
         desc="json·EXIF·파일 이름 어디에도 촬영 날짜가 없는 파일의 처리입니다. '이른 쪽'은 복사로 파일 만든 날짜만 늦어진 경우에 파일 만든 날짜를 "
              "파일 수정 날짜(원본 날짜)에 맞춥니다. '폴더 연도'는 정확한 날짜가 아니라 그해 1월 1일로 정하는 임시값입니다."),
    dict(key="date_use_name", group="날짜 정보 보완", label="파일 이름의 날짜도 사용", type="bool", default=True,
         desc="json 과 EXIF 가 모두 없을 때 IMG_20190301_123456 같은 파일 이름에서 날짜를 읽습니다. 날짜만 있으면 낮 12시로 정합니다."),
    dict(key="date_recursive", group="날짜 정보 보완", label="하위 폴더까지 포함", type="bool", default=True,
         desc="켜면 고른 폴더 안의 모든 하위 폴더를 함께 확인합니다."),
    dict(key="date_set_mtime", group="날짜 정보 보완", label="파일 수정 날짜 정보 보완", type="bool", default=True,
         desc="파일의 '파일 수정 날짜'를 촬영 날짜로 바꿉니다. 탐색기에서 날짜순으로 정렬할 때 기준이 되는 값입니다."),
    dict(key="date_set_ctime", group="날짜 정보 보완", label="파일 만든 날짜 정보 보완 (Windows 만)", type="bool", default=True,
         desc="파일의 '파일 만든 날짜'도 촬영 날짜로 바꿉니다. Windows 에서만 동작하고, 다른 운영체제에서는 무시됩니다."),
    dict(key="date_tol", group="날짜 정보 보완", label="같은 날짜로 보는 오차(초)", type="int", default=5, min=0, max=3600,
         desc="현재 파일 날짜와 촬영 날짜의 차이가 이 값 이하면 이미 맞는 것으로 보고 건드리지 않습니다."),
    dict(key="dup_scan_limit", group="중복관리 검사", label="한 번에 만들 그룹 수 (검사 한도)", type="int", default=100, min=0, max=100000,
         desc="[🔍 검사 시작]과 [➕ 다음 그룹 불러오기]가 한 번에 만들 그룹 수입니다. 그룹 만들기가 가장 오래 걸리므로 100이면 금방 끝나고, "
              "정리한 뒤 다음 그룹을 이어서 불러옵니다. 나머지 그룹은 기억해 두었다가(저장 파일에도 보관) 다시 검사하지 않아도 됩니다. "
              "0이면 끝까지 전부 만듭니다."),
    dict(key="dup_save", group="중복관리 검사", label="검사 결과 저장 · 자동 불러오기", type="bool", default=True,
         desc="켜면 중복 검사 결과(그룹)를 takeout_dupe_groups.json 에 저장하고, 프로그램을 다시 켤 때 자동으로 불러와 이어서 정리할 수 있습니다. "
              "불러올 때 이미 없어진 사진은 목록에서 빠집니다. 끄면 저장도 불러오기도 하지 않습니다(새로 검사해야 함)."),
    dict(key="dup_batch", group="중복관리 검사", label="한 번에 삭제 선택할 그룹 수", type="int", default=100, min=0, max=5000,
         desc="[📁 이 순서대로 삭제 선택]과 [⭐ 추천대로 선택]을 누를 때 현재 목록의 '앞에서 몇 그룹까지' 삭제로 선택할지 정합니다(목록이 이보다 짧으면 전부). "
              "삭제한 그룹은 목록에서 빠지므로 다음에 누르면 그다음 그룹이 선택됩니다. 0이면 현재 목록 전체를 한 번에 선택합니다. "
              "숫자를 쓰면 누를 때마다 기존 선택은 해제되고 이번 묶음만 선택됩니다."),
    dict(key="dup_bucket_max", group="중복관리 검사", label="후보 묶음 최대 크기", type="int", default=400, min=50, max=5000,
         desc="비슷해 보이는 후보 사진이 이 개수보다 많이 몰린 묶음은 계산에서 건너뜁니다(속도 보호). 올리면 더 꼼꼼하지만 훨씬 느려질 수 있습니다."),
    dict(key="scan_threads", group="중복관리 검사", label="동시에 읽을 사진 수 (속도)", type="int",
         default=min(4, os.cpu_count() or 1), min=1, max=16,
         desc="중복 검사에서 사진을 분석하고 파일 내용을 비교할 때 동시에 처리할 개수입니다. 올리면 빨라지지만 디스크를 더 바쁘게 읽습니다. "
              "SSD·내장 디스크는 4~8, 외장 HDD는 1~2 를 권장합니다. 1 이면 예전처럼 하나씩 처리합니다."),
    # ---- 이미지 · 썸네일
    dict(key="image_ext", group="이미지 · 썸네일", label="이미지로 취급할 확장자", type="str",
         default=",".join(sorted(IMG_EXT)), check="ext",
         desc="중복 검사와 미리보기에서 사진으로 인식할 확장자입니다. 쉼표로 구분하세요(예: .jpg,.png)."),
    dict(key="thumb_default", group="이미지 · 썸네일", label="썸네일 기본 크기(px)", type="int", default=240, min=80, max=1200,
         desc="크기가 따로 지정되지 않은 미리보기의 크기입니다. 클수록 선명하지만 느립니다."),
    dict(key="thumb_max", group="이미지 · 썸네일", label="썸네일 최대 크기(px)", type="int", default=1200, min=200, max=4000,
         desc="화면이 더 큰 미리보기를 요청해도 이 크기까지만 만들어 줍니다(메모리·속도 보호)."),
    dict(key="thumb_quality", group="이미지 · 썸네일", label="썸네일 JPEG 품질", type="int", default=80, min=30, max=95,
         desc="높을수록 화질이 좋고 용량이 큽니다. 보통 70~85면 충분합니다."),
    dict(key="thumb_cache", group="이미지 · 썸네일", label="썸네일 브라우저 보관 시간(초)", type="int", default=3600, min=0, max=86400,
         desc="같은 썸네일을 다시 받지 않고 브라우저에 보관하는 시간입니다. 0이면 매번 새로 받습니다."),
    # ---- json 찾기
    dict(key="skip_json", group="json 찾기", label="건드리지 않을 json 파일명", type="str",
         default=", ".join(sorted(SKIP_JSON)), check="names",
         desc="앨범 메타데이터처럼 사진용이 아닌 json 파일명입니다. 쉼표로 구분하며, 여기 적힌 파일은 짝 맞추기에서 제외됩니다(대소문자 무시)."),
    # ---- 사진 뷰어
    dict(key="viewer_page_size", group="사진뷰어", label="한 번에 불러올 사진 수", type="int", default=120, min=30, max=500,
         desc="뷰어에서 스크롤할 때 한 번에 가져오는 사진 수입니다. 클수록 화면이 덜 끊기지만 처음 표시가 느려집니다."),
    dict(key="viewer_geocode", group="사진뷰어", label="색인 뒤 지역 이름 자동 붙이기", type="bool", default=True,
         desc="사진 위치(GPS)로 '부산 해운대' 같은 지역 이름을 붙입니다. reverse_geocoder 가 설치돼 있을 때만 동작하며 "
              "(py -m pip install reverse_geocoder), 없으면 건너뜁니다. 직접 지은 이름은 바뀌지 않습니다."),
    dict(key="viewer_video_thumb", group="사진뷰어", label="동영상 미리보기 만들기 (ffmpeg)", type="bool", default=True,
         desc="ffmpeg 가 설치돼 있으면 동영상의 첫 장면을 미리보기로 만듭니다. 없으면 동영상 아이콘으로 표시됩니다."),
    dict(key="viewer_map_tiles", group="사진뷰어", label="지도 타일 주소", type="str",
         default="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
         desc="지도 그림을 받아 오는 주소입니다(인터넷 필요). 기본은 OpenStreetMap 이며, 다른 지도 서비스의 {z}/{x}/{y} 형식 주소로 바꿀 수 있습니다. "
              "지도 화면 자체는 브라우저가 CDN 에서 Leaflet 을 받아 그립니다."),
    dict(key="viewer_ai_min", group="사진뷰어", label="AI 키워드 확신도 기준(%)", type="int", default=25, min=10, max=90,
         desc="AI 키워드(카페·문서·자동차 등)를 붙일 최소 확신도입니다. 낮추면 태그가 많아지고 틀린 것도 늘고, 높이면 정확하지만 적어집니다. "
              "바꾼 뒤 [키워드 다시 붙이기]를 누르면 사진을 다시 분석하지 않고 바로 반영됩니다."),
    dict(key="viewer_face_sim", group="사진뷰어", label="얼굴 같은 사람 판단 기준(%)", type="int", default=45, min=30, max=80,
         desc="두 얼굴이 같은 사람이라고 볼 최소 닮음 정도입니다. 낮추면 다른 사람이 한 묶음에 섞이고, 높이면 같은 사람이 여러 묶음으로 쪼개집니다. "
              "바꾼 뒤 [비슷한 얼굴 다시 합치기]를 누르면 이름 없는 묶음에 바로 반영됩니다."),
    dict(key="viewer_face_min", group="사진뷰어", label="얼굴 최소 크기(픽셀)", type="int", default=36, min=20, max=200,
         desc="사진을 긴 변 1280픽셀로 줄인 뒤 이 크기보다 작은 얼굴(멀리 있는 사람)은 무시합니다. 작은 얼굴은 잘못 묶이기 쉽습니다."),
    dict(key="viewer_ai_batch", group="사진뷰어", label="AI 분석 한 번에 읽을 사진 수", type="int", default=16, min=1, max=128,
         desc="AI 분석에서 한 번에 모델에 넣는 사진 수입니다. 메모리가 부족하면 줄이세요."),
    # ---- 화면
    dict(key="ui_plan_page", group="화면", label="[사진·json 정리] 한 페이지 표시 개수", type="int", default=40, min=10, max=200,
         desc="사진·json 정리 목록을 한 페이지에 몇 건씩 보여 줄지 정합니다."),
    dict(key="ui_dup_page", group="화면", label="[중복 사진] 한 페이지 그룹 수", type="int", default=20, min=4, max=60,
         desc="중복 사진 그룹을 한 페이지에 몇 개씩 보여 줄지 정합니다. 클수록 화면이 무거워집니다."),
    dict(key="ui_log_step", group="화면", label="[작업 기록] 처음 표시/더 보기 단위", type="int", default=100, min=20, max=1000,
         desc="작업 기록을 처음에 몇 건 보여 줄지 정합니다([더 보기]는 이 값의 2배씩 늘어납니다)."),
]
_OPT_BY_KEY = {it["key"]: it for it in OPT_SCHEMA}
_OPT_DEFAULTS = {it["key"]: (list(it["default"]) if isinstance(it["default"], list) else it["default"])
                 for it in OPT_SCHEMA}
OPTS.update({k: (list(v) if isinstance(v, list) else v) for k, v in _OPT_DEFAULTS.items()})   # OPTS 는 공통 모듈과 같은 것
RUN_PORT = PORT   # 지금 실제로 열려 있는 포트 (main 에서 갱신)
RUN_PORTS = ()    # (메뉴, 중복 처리 프로그램, json 처리 프로그램, 뷰어 처리 프로그램, 아이폰 처리 프로그램) 포트


def _opt_coerce(it, raw):
    t = it["type"]
    if t == "int":
        try:
            v = int(str(raw).strip())
        except ValueError:
            raise ValueError("숫자를 입력하세요")
        if v < it["min"] or v > it["max"]:
            raise ValueError(f"{it['min']} ~ {it['max']} 사이여야 합니다")
        return v
    if t == "bool":
        if isinstance(raw, bool):
            return raw
        raise ValueError("켜짐/꺼짐 중에서 고르세요")
    if t == "multi":
        if not isinstance(raw, list) or any(x not in it["options"] for x in raw):
            raise ValueError("선택할 수 있는 항목만 고르세요")
        v = [x for x in it["options"] if x in raw]
        if it.get("required") and not v:
            raise ValueError("하나 이상 선택하세요")
        return v
    if t == "choice":
        if raw not in it["options"]:
            raise ValueError("목록에 있는 값 중에서 고르세요")
        return raw
    v = str(raw).strip()
    chk = it.get("check")
    if chk == "name":
        if not v or v in (".", "..") or any(c in v for c in '/\\:*?"<>|'):
            raise ValueError('폴더 이름으로 쓸 수 없는 값입니다 (비어 있거나 / \\ : * ? " < > | 포함)')
    elif chk == "ext":
        ex = [e.strip().lower() for e in v.split(",") if e.strip()]
        ex = [e if e.startswith(".") else "." + e for e in ex]
        if not ex:
            raise ValueError("확장자를 하나 이상 입력하세요")
        v = ",".join(ex)
    elif chk == "names":
        v = ", ".join(x.strip() for x in v.split(",") if x.strip())
    return v


def load_options(saved):
    OPTS.clear()
    OPTS.update({k: (list(v) if isinstance(v, list) else v) for k, v in _OPT_DEFAULTS.items()})
    if isinstance(saved, dict):
        for k, raw in saved.items():
            it = _OPT_BY_KEY.get(k)
            if it:
                try:
                    OPTS[k] = _opt_coerce(it, raw)
                except Exception:
                    pass  # 잘못 저장된 값은 기본값 유지


def _persist_options():
    _write_settings(dict(options={k: v for k, v in OPTS.items() if v != _OPT_DEFAULTS[k]}))


def save_options(patch):
    """{키: 값} 을 검사해서 저장. 하나라도 잘못되면 아무것도 저장하지 않고 {키: 오류문장} 을 돌려줌"""
    errs, clean = {}, {}
    for k, raw in (patch or {}).items():
        it = _OPT_BY_KEY.get(k)
        if not it:
            continue
        try:
            clean[k] = _opt_coerce(it, raw)
        except Exception as e:
            errs[k] = str(e)
    merged = dict(OPTS, **clean)
    if "dup_strict" not in errs and merged["dup_strict"] > merged["dup_loose"]:
        errs["dup_strict"] = "'비슷한 것까지 찾기' 값보다 클 수 없습니다"
    ports = [merged["port"], merged["engine_port_dupe"], merged["engine_port_json"], merged["engine_port_viewer"],
             merged["engine_port_iphone"]]
    if len(set(ports)) < 5 and not ({"port", "engine_port_dupe", "engine_port_json", "engine_port_viewer", "engine_port_iphone"} & set(errs)):
        errs["port"] = "메뉴와 처리 프로그램 네 개의 포트 번호는 서로 달라야 합니다"
    if clean.get("use_recycle") and "use_recycle" not in errs:
        try:
            import send2trash  # noqa: F401
        except ImportError:
            errs["use_recycle"] = "send2trash 가 없습니다:  py -m pip install send2trash"
    if errs:
        return errs
    OPTS.update(clean)
    _persist_options()
    return {}


def reset_options(keys=None):
    for k, v in _OPT_DEFAULTS.items():
        if keys is None or k in keys:
            OPTS[k] = list(v) if isinstance(v, list) else v
    _persist_options()


def options_payload():
    return dict(schema=OPT_SCHEMA, values=OPTS, running_port=RUN_PORT)
