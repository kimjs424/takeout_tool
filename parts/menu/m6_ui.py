# [parts/menu/m6_ui.py] 화면 조립: ui 폴더(index.html + style.css + js/*.js)를 합쳐 한 페이지로
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

APP_VERSION = "v21-6"      # 화면 제목·머리글에 표시되는 프로그램 버전 (적용 여부 확인용)
UI_DIR = Path(__file__).resolve().parent / "ui"


def _read_ui(p):
    s = p.read_text(encoding="utf-8")
    return s[:-1] if s.endswith("\n") else s


def build_html():
    """ui 폴더의 index.html + style.css + js/*.js 를 합쳐 한 페이지로 만든다.
    페이지를 열 때마다 파일을 새로 읽으므로, 화면 파일을 고친 뒤 브라우저 F5 만 눌러도 바로 반영된다.
    사진 미리보기(/thumb, /raw)는 메뉴를 거치지 않고 중복 엔진에서({{DUPE_BASE}}), 뷰어의 사진·동영상(/vthumb, /vraw)은 뷰어 엔진에서({{VIEWER_BASE}}) 바로 받도록 주소를 넣어 준다."""
    css = _read_ui(UI_DIR / "style.css")
    js = "\n".join(_read_ui(p) for p in sorted((UI_DIR / "js").glob("*.js")))
    html = _read_ui(UI_DIR / "index.html").replace("{{STYLE}}", css).replace("{{SCRIPT}}", js)
    base = f"http://127.0.0.1:{RUN_PORTS[1]}" if len(RUN_PORTS) > 1 else ""
    vbase = f"http://127.0.0.1:{RUN_PORTS[3]}" if len(RUN_PORTS) > 3 else ""
    ibase = f"http://127.0.0.1:{RUN_PORTS[4]}" if len(RUN_PORTS) > 4 else ""
    return html.replace("{{DUPE_BASE}}", base).replace("{{VIEWER_BASE}}", vbase).replace("{{IPHONE_BASE}}", ibase).replace("{{VERSION}}", APP_VERSION)
