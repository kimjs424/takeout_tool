"""사진뷰어 선택 체크 표시 · 사진·json 정리 화면의 mp4 미리보기 점검 (임시 폴더만 사용). 실행: python self_test_ui_media.py
playwright 가 없으면 화면 점검은 건너뛰고, 서버 점검만 합니다."""
import importlib, os, sys, tempfile, shutil, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OK = FAIL = 0


def check(name, cond, extra=""):
    global OK, FAIL
    OK += 1 if cond else 0
    FAIL += 0 if cond else 1
    print(("  [통과] " if cond else "  [실패] ") + name + ("" if cond or not extra else "  → " + str(extra)))


rd = lambda p: (lambda s: s[:-1] if s.endswith("\n") else s)(p.read_text(encoding="utf-8"))
ui = HERE / "ui"
print("[1] 사진뷰어: 선택한 사진에 ✓ 표시가 실제로 그려짐 (화면 꾸밈 규칙 우선순위)")
try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None
css = rd(ui / "style.css")
check("선택 표시 규칙이 선택 모드 규칙보다 우선하는 형태", "body.vsel #vwgrid .vt.sel::after{content:\"✓\"" in css)
if sync_playwright:
    with sync_playwright() as pw:
        try:
            br = pw.chromium.launch()
        except Exception:
            br = None
        if br:
            pg = br.new_page()
            pg.set_content(f"<style>{css}</style><body class='vsel'><div id='vwgrid'><div class='vt sel' id='a'></div><div class='vt' id='b'></div></div></body>")
            ca = pg.evaluate("getComputedStyle(document.getElementById('a'),'::after').content")
            cb = pg.evaluate("getComputedStyle(document.getElementById('b'),'::after').content")
            check("선택한 사진: 동그라미 안에 ✓ 가 보임", "✓" in ca, ca)
            check("선택 안 한 사진: 빈 동그라미만 보임", "✓" not in cb, cb)
            br.close()
        else:
            print("  (브라우저를 열 수 없어 화면 점검은 건너뜀)")
else:
    print("  (playwright 가 없어 화면 점검은 건너뜀)")

print("[2] 사진·json 정리: mp4 미리보기(서버)")
C = importlib.import_module("takeout_common")
C.OPTS.update(image_ext=".jpg,.jpeg,.png", thumb_default=200, thumb_max=400, thumb_quality=80, thumb_cache=60)
d = Path(tempfile.mkdtemp(prefix="takeout_media_")); (d / "a").mkdir()
C.ROOT = d
E = importlib.import_module("dupe_engine"); E.C.ROOT = d
v = d / "a" / "v.mp4"; v.write_bytes(os.urandom(300_000))
(d / "a" / "t.txt").write_text("x"); (d / "a" / "p.jpg").write_bytes(b"x")
def call(f, name, hd=None, **q):
    E.REQ.headers = hd or {}
    qs = {"path": [str(d / "a" / name)]}; qs.update({k: [x] for k, x in q.items()})
    return f(qs)
r = call(E.g_thumb, "v.mp4", s="200")
check("영상도 미리보기 요청에 응답함 (불러오지 못해도 자리표시 그림)", r[0] == 200 and r[2] in ("image/jpeg", "image/svg+xml"), r[:3])
r = call(E.g_raw, "v.mp4", {"Range": "bytes=1000-1999"})
check("영상 원본: 이어 받기(Range) 응답 206 · 1000바이트", r[0] == 206 and len(r[1]) == 1000 and r[3]["Content-Range"] == "bytes 1000-1999/300000", r[:1])
check("영상 원본: 범위를 벗어나면 416", call(E.g_raw, "v.mp4", {"Range": "bytes=999999-"})[0] == 416)
check("영상 아닌 파일(txt)은 여전히 막힘", call(E.g_raw, "t.txt")[0] == 404 and call(E.g_thumb, "t.txt")[0] == 404)
o = Path(tempfile.mkdtemp()) / "o.mp4"; o.write_bytes(b"1"); E.REQ.headers = {}
check("사진 폴더 밖의 영상은 막힘", E.g_raw({"path": [str(o)]})[0] == 404)
check("사진은 그대로 200", call(E.g_raw, "p.jpg")[0] == 200)
if shutil.which("ffmpeg"):
    real = d / "a" / "r.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=1:size=160x120:rate=5", "-pix_fmt", "yuv420p", str(real)], capture_output=True)
    if real.exists():
        r = call(E.g_thumb, "r.mp4", s="200")
        check("ffmpeg 가 있으면 영상의 한 장면이 미리보기로 나옴", r[0] == 200 and r[2] == "image/jpeg", r[2])
print("\n[3] 화면 글자: 큰 화면에서 영상 재생 · 목록 ▶ 표시")
js = rd(ui / "js" / "00_common.js"); jj = rd(ui / "js" / "20_json.js")
check("큰 화면이 영상이면 <video> 로 재생하고, 닫을 때 멈춤", "lbClose" in js and "$(\"lbv\")" in js and "id=\"lbv\"" in rd(ui / "index.html"))
check("사진·json 정리 목록이 영상에 ▶ 표시를 붙임", "\" vid\"" in jj and ".th.vid::after" in css)
print("\n" + "=" * 60)
print(f"결과: {OK}/{OK + FAIL} 통과" + ("  — 모두 정상입니다." if not FAIL else f"  — 실패 {FAIL}개"))
sys.exit(1 if FAIL else 0)
