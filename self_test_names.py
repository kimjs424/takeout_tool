"""저장되는 값 보호 점검 — 화면 이름을 바꿔도 설정·작업 기록에 저장된 글자는 그대로여야 합니다. 실행: python self_test_names.py"""
import re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OK = FAIL = 0


def check(name, cond, extra=""):
    global OK, FAIL
    OK += 1 if cond else 0
    FAIL += 0 if cond else 1
    print(("  [통과] " if cond else "  [실패] ") + name + ("" if cond or not extra else "  → " + str(extra)))


rd = lambda p: (HERE / p).read_text(encoding="utf-8")
SAME = '"원본을 삭제대기 폴더로 이동"'
print("[1] 설정에 저장되는 선택지 글자")
for f in ("parts/common/c1_settings.py", "parts/menu/m1_options.py"):
    s = rd(f)
    check(f"{f}: '같은 파일' 선택지가 옛 글자 그대로", re.search(r"SAME_CHOICES\s*=\s*\[[^\]]*" + re.escape(SAME), s) is not None)
    check(f"{f}: '다른 파일' 선택지가 그대로", '"이름 뒤에 번호를 붙여 이동"' in s and '"건너뜀 (이동하지 않음)"' in s)
check("두 파일의 선택지 목록이 서로 같음", re.search(r"SAME_CHOICES\s*=.*", rd("parts/common/c1_settings.py")).group(0) == re.search(r"SAME_CHOICES\s*=.*", rd("parts/menu/m1_options.py")).group(0))
print("[2] 작업 기록에 저장되는 이름")
log = rd("ui/js/40_log.js")
check("되돌리기 판정에 쓰는 '복원 · 삭제대기'가 그대로", '"복원 · 삭제대기"' in log)
check("작업 기록 화면은 옛 이름을 새 이름으로 바꿔서만 보여 줌", "tt(e.action)" in log and "function tt(" in rd("ui/js/00_common.js"))
allpy = "\n".join(p.read_text(encoding="utf-8") for p in HERE.glob("parts/**/*.py"))
check("삭제 대기 폴더 기본 이름(삭제대기)이 그대로", re.search(r'TRASH_NAME\s*=\s*"삭제대기"', allpy) is not None or '"삭제대기"' in allpy)
check("저장되는 작업 이름 '삭제대기(같은 내용)'이 그대로", "삭제대기(같은 내용)" in allpy)
print("[3] 안내 문구에는 새 이름")
msgs = re.findall(r'(?:msg|job_end|phase)[^\n]*?f?"[^"\n]*"', allpy)
check("진행·오류 메시지에 옛 '확정' 표현이 남지 않음", not any("확정" in m for m in msgs), [m for m in msgs if "확정" in m][:2])
print("[4] 화면 파일에 옛 이름이 다시 나타나지 않음")
OLD = ["정리(json)", "폴더이동", "아이폰 검사·중복", "9시간 차이", "수정한 날짜", "확정", "엔진", "자동 분류", "사람 판단", "json 없음", "날짜가 다름"]
ui_files = [HERE / "ui/index.html"] + sorted(HERE.glob("ui/js/*.js"))
bad = []
trash_bad = []
for f in ui_files:
    for n, line in enumerate(f.read_text(encoding="utf-8").split("\n"), 1):
        st = line.lstrip()
        if st.startswith(("/*", "//", "*")):
            continue
        for t in OLD:
            if t in line:
                bad.append(f"{f.name}:{n} {t}")
        if "삭제대기" in line and not ('"복원 · 삭제대기"' in line or "function tt(" in line):
            trash_bad.append(f"{f.name}:{n}")
check("화면 파일(html·js)에 옛 이름이 없음", not bad, bad[:3])
check("'삭제대기'는 이름 변환 함수·되돌리기 판정에만 남음", not trash_bad, trash_bad[:3])
opts = rd("parts/menu/m1_options.py")
check("설정 화면 라벨에 '삭제대기 폴더 이름'이 없음", 'label="삭제대기 폴더 이름"' not in opts)
check("서버 오류 문구가 '파일 수정·파일 만든 날짜'로 통일됨", "파일 수정·만든 날짜" not in allpy)
check("삭제 대기함 검토 요약 문구가 새 이름", '"삭제대기 {len(items)' not in rd("parts/menu/m8_trash_review.py"))
check("설정 화면 묶음 이름에 옛 '아이폰 정리'가 없음", 'group="아이폰 정리"' not in opts)
check("아이폰 탭 3줄 설명이 '읽기 전용'을 안내함", "아무것도 옮기거나 지우지 않습니다" in rd("ui/js/96_help.js"))
print("\n" + "=" * 60)
print(f"결과: {OK}/{OK + FAIL} 통과" + ("  — 모두 정상입니다." if not FAIL else f"  — 실패 {FAIL}개"))
sys.exit(1 if FAIL else 0)
