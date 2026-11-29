"""아이폰 중복 묶음(중복관리 화면 안) 브라우저 점검 — 가짜 사진으로 검사한 실제 결과가 [중복관리] 화면에 그려지는지 확인합니다.
playwright 나 pillow 가 없으면 건너뜁니다. 임시 폴더만 사용합니다. 실행: python self_test_ui_dup.py"""
import importlib, json, os, shutil, sys, tempfile, time, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OK = FAIL = 0


def check(name, cond, extra=""):
    global OK, FAIL
    OK += 1 if cond else 0
    FAIL += 0 if cond else 1
    print(("  [통과] " if cond else "  [실패] ") + name + ("" if cond or not extra else "  → " + str(extra)))


try:
    from playwright.sync_api import sync_playwright
    from PIL import Image
except Exception:
    print("playwright 나 pillow 가 없어 건너뜁니다."); sys.exit(0)
C = importlib.import_module("takeout_common")
E = importlib.import_module("iphone_engine")
tmp = Path(tempfile.mkdtemp(prefix="takeout_ipdup_")); root = tmp / "Takeout"
for d in ("NEW/a", "NEW/b"):
    (root / d).mkdir(parents=True)
C.ROOT, C.ORDER = root, ["NEW"]
C.OPTS.update(image_ext=".jpg,.jpeg,.png", skip_json=",".join(sorted(C.SKIP_JSON)), date_tol=5, trash_name="Takeout_삭제대기", use_recycle=False,
              auto_csv=False, scan_threads=2, ip_match_dist=6, restore_folder="삭제복원", backup_keep=30)
im = Image.new("RGB", (160, 120), (40, 90, 160))
for x in range(160):
    for y in range(120):
        if (x // 20 + y // 20) % 2: im.putpixel((x, y), (200, 180, 60))
im.save(root / "NEW/a/IMG_0001.jpg", quality=92); shutil.copy(root / "NEW/a/IMG_0001.jpg", root / "NEW/b/IMG_0001 (1).jpg")   # 같은 사진 두 장
print("[1] 아이폰 검사 (읽기 전용)")
check("검사 시작", E.p_scan({"extra": []})["ok"])
t0 = time.time()
while C.JOB["running"] and time.time() - t0 < 60:
    time.sleep(0.05)
check("검사 끝남", not C.JOB["running"] and not C.JOB["error"], C.JOB["error"])
rd = lambda p: (lambda s: s[:-1] if s.endswith("\n") else s)(p.read_text(encoding="utf-8"))
ui = HERE / "ui"
html = rd(ui / "index.html").replace("{{STYLE}}", rd(ui / "style.css")).replace("{{SCRIPT}}", "\n".join(rd(p) for p in sorted((ui / "js").glob("*.js"))))
for k in ("DUPE_BASE", "VIEWER_BASE", "IPHONE_BASE"):
    html = html.replace("{{%s}}" % k, "")
html = html.replace("{{VERSION}}", "vTEST")


def api(route):
    u = urllib.parse.urlparse(route.request.url); qs = urllib.parse.parse_qs(u.query)
    try:
        if u.path == "/api/ip/state": body = E.g_state(qs)
        elif u.path == "/api/ip/groups": body = E.g_groups(qs)
        elif u.path == "/api/options": body = dict(schema=[], values=dict(ui_plan_page=40), running_port=0)
        elif u.path == "/api/ip/thumb":
            return route.fulfill(status=200, content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" width="96" height="72"><rect width="96" height="72" fill="#cfd8ea"/></svg>')
        else: body = {}
    except Exception as e:
        body = dict(error=str(e))
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body, ensure_ascii=False))


try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1500, "height": 1000}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
        pg.route("http://127.0.0.1:9/api/**", api)
        pg.route("http://127.0.0.1:9/", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
        pg.goto("http://127.0.0.1:9/"); pg.wait_for_timeout(500)
        print("[2] [중복관리] 화면에서 아이폰 중복 묶음")
        pg.click(".tab[data-t=dup]"); pg.wait_for_timeout(900)
        vis = lambda i: pg.evaluate("(i)=>getComputedStyle(document.getElementById(i)).display!=='none'", i)
        check("검사 결과가 있으면 묶음 카드가 보이고 안내는 숨음", vis("ipdupcard") and not vis("ipdupnote"))
        check("묶음 목록에 줄이 그려짐", pg.eval_on_selector_all("#iplist > *", "e=>e.length") >= 1, pg.inner_text("#ipcnt")[:60])
        check("분류 칩이 그려짐", pg.eval_on_selector_all("#ipchips .chip", "e=>e.length") >= 1)
        print("[3] 아이폰 화면")
        pg.click(".tab[data-t=ip]"); pg.wait_for_timeout(500)
        check("검사 보고서는 아이폰 화면에 남아 있음", pg.evaluate("()=>document.getElementById('ipres').closest('.panel').id==='p-ip'") and vis("ipres"))
        b.close()
except Exception as e:
    check("브라우저 점검 실행", False, str(e)[:200])
shutil.rmtree(tmp, ignore_errors=True)
print("\n" + "=" * 60)
print(f"결과: {OK}/{OK + FAIL} 통과" + ("  — 모두 정상입니다." if not FAIL else f"  — 실패 {FAIL}개"))
sys.exit(1 if FAIL else 0)
