"""화면(브라우저) 점검 — 완성된 화면을 실제 브라우저로 열어 이름·안내·도움말·저장 값이 맞는지 확인합니다.
playwright 와 크롬이 없으면 건너뜁니다. 실행: python self_test_ui.py"""
import os, sys, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OK = FAIL = 0


def check(name, cond, extra=""):
    global OK, FAIL
    OK += 1 if cond else 0
    FAIL += 0 if cond else 1
    print(("  [통과] " if cond else "  [실패] ") + name + ("" if cond or not extra else "  → " + str(extra)))


try:
    from playwright.sync_api import sync_playwright
except Exception:
    print("playwright 가 없어 화면 점검을 건너뜁니다."); sys.exit(0)

rd = lambda p: (lambda s: s[:-1] if s.endswith("\n") else s)(p.read_text(encoding="utf-8"))
ui = HERE / "ui"
html = rd(ui / "index.html").replace("{{STYLE}}", rd(ui / "style.css")).replace("{{SCRIPT}}", "\n".join(rd(p) for p in sorted((ui / "js").glob("*.js"))))
for k in ("DUPE_BASE", "VIEWER_BASE", "IPHONE_BASE"):
    html = html.replace("{{%s}}" % k, "")
html = html.replace("{{VERSION}}", "vTEST")
SAME = ["건너뜀 (출발 폴더에 그대로 둠)", "원본을 삭제대기 폴더로 이동"]     # 설정에 저장되는 값 (바뀌면 이전에 저장한 선택이 맞지 않게 됨)


def api(route):
    path = route.request.url.split("http://127.0.0.1:9")[1].split("?")[0]
    if path == "/api/options":
        body = dict(schema=[dict(key="move_same", type="choice", options=SAME, group="폴더 이동", label="같은 파일일 때"),
                            dict(key="move_diff", type="choice", options=["이름 뒤에 번호를 붙여 이동"], group="폴더 이동", label="다른 파일일 때")],
                    values=dict(move_same=SAME[1], move_diff="이름 뒤에 번호를 붙여 이동", ui_plan_page=40, move_json=True, move_recursive=False, move_create=False), running_port=0)
    else:
        body = {}
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body, ensure_ascii=False))


try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1500, "height": 900})
        pg.route("http://127.0.0.1:9/api/**", api)
        pg.route("http://127.0.0.1:9/", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
        pg.goto("http://127.0.0.1:9/"); pg.wait_for_timeout(600)
        tabs = pg.eval_on_selector_all(".tab", "els=>els.map(e=>e.textContent.replace(/^\\S+\\s/,'').trim())")
        print("[1] 이름")
        check("제목에 버전이 들어감", "vTEST" in pg.title(), pg.title())
        check("탭 이름이 새 이름", tabs == ["사진뷰어", "사진·json 정리", "중복관리", "작업기록·복원", "폴더 이동", "날짜 정보 보완", "아이폰·카톡 사진 검사", "폴더설정", "환경설정"], tabs)
        print("[2] 처음 쓰는 분 안내")
        check("6단계 목록", pg.eval_on_selector_all("#guidelist li", "e=>e.length") == 6)
        check("제목에 지금 화면과 끝낸 단계가 표시됨", "지금 화면" in pg.inner_text("#guidesum") and "끝낸 단계 0/6" in pg.inner_text("#guidesum"), pg.inner_text("#guidesum"))
        pg.evaluate("()=>{document.getElementById('guide').open=true}")
        pg.locator("#guidelist li input[type=checkbox]").first.check(); pg.wait_for_timeout(100)
        check("'끝냈어요' 체크 → 끝낸 단계 1/6 · 줄이 흐려짐", "끝낸 단계 1/6" in pg.inner_text("#guidesum") and pg.eval_on_selector_all("#guidelist li.done", "e=>e.length") == 1)
        pg.reload(); pg.wait_for_timeout(600)
        check("다시 열어도 체크가 기억됨", "끝낸 단계 1/6" in pg.inner_text("#guidesum"), pg.inner_text("#guidesum"))
        print("[3] 화면별 3줄 안내")
        check("9개 화면에 3줄 안내", pg.eval_on_selector_all(".hint3", "e=>e.length") == 9)
        check("각 안내에 '하는 일 / 언제 쓰나 / 되돌릴 수 있나'", all(all(k in t for k in ("이 화면이 하는 일", "언제 쓰나", "되돌릴 수 있나")) for t in pg.eval_on_selector_all(".hint3", "e=>e.map(x=>x.textContent)")))
        print("[4] 용어 도움말")
        pg.click("button[onclick='helpOpen()']"); pg.wait_for_timeout(150)
        check("전용 창이 열리고 용어가 15개 이상", pg.evaluate("()=>document.getElementById('helpm').classList.contains('show')") and pg.eval_on_selector_all("#helpm dt", "e=>e.length") >= 15)
        check("새 용어(촬영일과 다름 · 추천 · 미리보기)가 들어 있음", all(k in pg.inner_text("#helpm") for k in ("촬영일과 다름", "추천 · 직접 확인 필요", "미리보기")))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
        check("Esc 로 닫힘", pg.evaluate("()=>!document.getElementById('helpm').classList.contains('show')"))
        pg.evaluate("()=>{document.getElementById('guide').open=false}")
        pg.click("button[onclick='helpOpen()']"); pg.click(".helph button[onclick='helpGuide()']"); pg.wait_for_timeout(150)
        check("도움말에서 처음 쓰는 분 안내를 다시 열 수 있음", pg.evaluate("()=>document.getElementById('guide').open"))
        print("[5] 폴더 이동 화면")
        pg.click(".tab[data-t=mv]"); pg.wait_for_timeout(400)
        check("제목이 '연도별로 정리'", "연도별로 정리" in pg.inner_text("#p-mv h3"))
        check("이동 방식 버튼이 3개", pg.eval_on_selector_all("#mmp,#mms,#mmu", "e=>e.length") == 3)
        pg.click("#mmu"); pg.wait_for_timeout(100)
        check("세 번째 방식을 고르면 날짜 기준 선택 칸이 나옴", pg.evaluate("()=>document.getElementById('mmu').classList.contains('on')&&document.getElementById('mvbasesw').style.display!=='none'"))
        print("[6] 저장되는 값은 그대로")
        opts = pg.eval_on_selector_all("#mvsame option", "e=>e.map(x=>[x.value,x.textContent])")
        check("선택 목록의 값은 옛 글자 그대로 (저장 값 보존)", [o[0] for o in opts] == SAME, opts)
        check("보이는 글자는 새 이름(삭제 대기함)", "삭제 대기함" in opts[1][1] and "삭제대기" not in opts[1][1], opts)
        check("저장돼 있던 선택이 그대로 선택됨", pg.eval_on_selector("#mvsame", "e=>e.value") == SAME[1])
        print("[7] 아이폰 중복 묶음 — 중복관리 화면으로 합침")
        where = lambda cid: pg.evaluate("(id)=>{const e=document.getElementById(id);const p=e&&e.closest('.panel');return p?p.id:null}", cid)
        check("아이폰 중복 묶음 카드가 [중복관리] 화면에 있음", where("ipdupcard") == "p-dup", where("ipdupcard"))
        check("목록·칩도 함께 옮겨짐", all(where(i) == "p-dup" for i in ("ipchips", "iplist", "ippg", "ipcnt")))
        check("아이폰 화면에는 검사만 남음 (중복 카드 없음)", where("ipextra") == "p-ip" and where("ipres") == "p-ip" and where("ipsum") == "p-ip")
        pg.click(".tab[data-t=dup]"); pg.wait_for_timeout(400)
        check("검사 전에는 [아이폰 검사하러 가기] 안내가 보임", pg.evaluate("()=>getComputedStyle(document.getElementById('ipdupnote')).display!=='none'&&getComputedStyle(document.getElementById('ipdupcard')).display==='none'"))
        pg.click("#ipdupnote button"); pg.wait_for_timeout(300)
        check("안내 버튼이 아이폰 화면으로 이동", pg.evaluate("()=>document.getElementById('p-ip').classList.contains('on')"))
        b.close()
except Exception as e:
    check("브라우저 점검 실행", False, str(e)[:200])
print("\n" + "=" * 60)
print(f"결과: {OK}/{OK + FAIL} 통과" + ("  — 모두 정상입니다." if not FAIL else f"  — 실패 {FAIL}개"))
sys.exit(1 if FAIL else 0)
