"""날짜 화면(9시간 어긋남) 브라우저 점검 — 가짜 사진 16장으로 목록·선택·적용 확인창을 실제 브라우저에서 확인합니다.
playwright 가 없으면 건너뜁니다. 임시 폴더만 사용합니다. 실행: python self_test_ui_date.py"""
import os, sys, json, tempfile, shutil, urllib.parse
from datetime import datetime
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
except Exception:
    print("playwright 가 없어 날짜 화면 점검을 건너뜁니다."); sys.exit(0)
import takeout_common as C
import json_engine as J

d = tempfile.mkdtemp()
C.LOG_JSONL = C.Path(d) / "log.jsonl"
C.OPTS.update(image_ext=".jpg", skip_json="metadata.json", auto_csv=False)
for k in ("dec", "tod", "fix"):
    J._G9[k] = None
J.GAP9_FILE = J.Path(d) / "dec.json"; J.GAP9_TOD_FILE = J.Path(d) / "tod.json"; J.GAP9_FIX_FILE = J.Path(d) / "fix.json"; J.GAP9_BAK_DIR = J.Path(d) / "bak"
T = lambda s: datetime.strptime(s, "%Y-%m-%d %H:%M:%S").timestamp()
root = os.path.join(d, "Takeout", "2004년의 사진"); os.makedirs(root)
times = ["2004-01-16 19:42:32", "2004-01-09 01:09:26", "2004-01-03 13:44:46", "2004-01-03 13:56:07", "2004-05-29 15:26:48", "2004-01-16 20:52:13", "2004-01-08 22:49:02", "2004-01-16 19:46:53"] * 2
rows = []
for i, t in enumerate(times):
    p = os.path.join(root, f"IMG_{i:04d}.jpg"); open(p, "wb").write(b"x"); jt = T(t) + i; m = jt - 9 * 3600; os.utime(p, (m, m))
    rows.append(dict(p=p, t=jt, s="json", why="", m=m, c=m, jp=p + ".json", dm=True, dc=True))
J.DATE.update(rows=rows, root=os.path.join(d, "Takeout"), tol=5, order=[])

rd = lambda p: (lambda s: s[:-1] if s.endswith("\n") else s)(p.read_text(encoding="utf-8"))
ui = HERE / "ui"
html = rd(ui / "index.html").replace("{{STYLE}}", rd(ui / "style.css")).replace("{{SCRIPT}}", "\n".join(rd(p) for p in sorted((ui / "js").glob("*.js"))))
for k in ("DUPE_BASE", "VIEWER_BASE", "IPHONE_BASE"):
    html = html.replace("{{%s}}" % k, "")
html = html.replace("{{VERSION}}", "vTEST")
posted = []


def api(route):
    u = urllib.parse.urlparse(route.request.url); path = u.path; qs = urllib.parse.parse_qs(u.query)
    try:
        if path == "/api/date/plan": body = dict(summary=J.date_summary() | dict(win=True), last={}, order=[])
        elif path == "/api/options": body = dict(schema=[], values=dict(ui_plan_page=40), running_port=0)
        elif path == "/api/date/gap9": body = J.g_date_gap9(qs)
        elif path == "/api/date/gap9-ids": body = J.g_date_gap9_ids(qs)
        elif path == "/api/date/thumb": return route.fulfill(status=200, content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" width="96" height="72"><rect width="96" height="72" fill="#cfd8ea"/></svg>')
        elif path == "/api/date/gap9-sel":
            posted.append(json.loads(route.request.post_data)); body = dict(ok=True, started=False, applied=1, failed=0)
        else: body = {}
    except Exception as e:
        body = dict(error=str(e))
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body, ensure_ascii=False))


try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1500, "height": 1100})
        pg.route("http://127.0.0.1:9/api/**", api)
        pg.route("http://127.0.0.1:9/", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
        pg.goto("http://127.0.0.1:9/"); pg.wait_for_timeout(400)
        pg.click(".tab[data-t=dt]"); pg.wait_for_timeout(800)
        chips = pg.eval_on_selector_all("#dtchips .chip", "e=>e.map(x=>x.textContent.trim())")
        print("[1] 칩·목록")
        check("칩 이름이 새 이름 (촬영일과 다름 / 9시간 어긋남 …)", chips[0].startswith("촬영일과 다름") and chips[1].startswith("⏱ 9시간 어긋남"), chips)
        pg.click("#dtchips .chip:nth-child(2)"); pg.wait_for_timeout(900)
        subs = pg.eval_on_selector_all("#dtg9 .tool .chip", "e=>e.map(x=>x.textContent.trim())")
        check("분류 칩: 전체 · json 추천 · 파일 날짜 추천 · 직접 확인 필요 · 결정함", [x.rsplit(" ", 1)[0] for x in subs] == ["전체", "json 추천", "파일 날짜 추천", "직접 확인 필요", "결정함"], subs)
        btns = pg.eval_on_selector_all("#dtlist .dtr:nth-child(2) .btn", "e=>e.map(x=>x.textContent.trim())")
        check("줄 버튼이 '무엇이 바뀌는지' 알 수 있는 문구", "촬영 날짜가 맞음 → 파일 날짜를 이걸로 바꿈" in btns and "파일 날짜가 맞음 → 그대로 둠" in btns, btns)
        print("[2] 선택 막대")
        cnt = lambda: pg.evaluate("()=>[document.querySelectorAll('.dtsel[data-k=json]:checked').length,document.querySelectorAll('.dtsel[data-k=file]:checked').length]")
        bar = lambda: pg.inner_text("#dtselbar").replace("\n", " ")
        pg.locator("#dtselbar button").nth(0).click()
        check("json 현재 화면 모두 선택", cnt() == [16, 0], cnt()); check("버튼이 [현재 화면 해제]로 바뀜", "json: 현재 화면 해제" in bar(), bar())
        pg.locator("#dtselbar button").nth(0).click()
        check("json 현재 화면 해제", cnt() == [0, 0], cnt())
        pg.locator("#dtselbar button").nth(3).click(); pg.wait_for_timeout(300)
        check("파일 전체 선택", cnt() == [0, 16], cnt()); check("버튼이 [전체 해제]로 바뀜", "파일: 현재 화면 해제 전체 해제" in bar(), bar())
        pg.locator(".dtsel[data-k=json]").first.check()
        check("개별 선택: 한 줄에는 하나만 (파일→json)", cnt() == [1, 15], cnt())
        print("[3] 적용")
        pg.locator("#dtselbar button", has_text="선택한 것 적용").click(); pg.wait_for_timeout(300)
        check("바꿀 날짜를 안 골랐으면 적용이 막힘", not pg.evaluate("()=>document.getElementById('modal').classList.contains('show')"))
        pg.check("#dtm"); pg.locator("#dtselbar button", has_text="선택한 것 적용").click(); pg.wait_for_timeout(300)
        shown = pg.evaluate("()=>document.getElementById('modal').classList.contains('show')")
        check("확인창이 뜨고 개수가 나옴", shown and "json 선택 1개" in pg.inner_text("#mb") and "파일 선택 15개" in pg.inner_text("#mb"))
        pg.click("#mok"); pg.wait_for_timeout(400)
        check("적용 요청: json 1개 · 파일 15개", len(posted) == 1 and len(posted[0]["json"]) == 1 and len(posted[0]["file"]) == 15 and posted[0]["m"] is True, posted and {k: (len(v) if isinstance(v, list) else v) for k, v in posted[0].items()})
        b.close()
except Exception as e:
    check("브라우저 점검 실행", False, str(e)[:200])
shutil.rmtree(d, ignore_errors=True)
print("\n" + "=" * 60)
print(f"결과: {OK}/{OK + FAIL} 통과" + ("  — 모두 정상입니다." if not FAIL else f"  — 실패 {FAIL}개"))
sys.exit(1 if FAIL else 0)
