"""9시간 어긋남 선택 처리(gap9-ids / gap9-sel) 점검 — 임시 폴더만 사용합니다. 실행: python self_test_gap9sel.py"""
import os, sys, tempfile, time, json, shutil
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import takeout_common as C
import json_engine as J

OK = FAIL = 0


def check(name, cond, extra=""):
    global OK, FAIL
    OK += 1 if cond else 0
    FAIL += 0 if cond else 1
    print(("  [통과] " if cond else "  [실패] ") + name + ("" if cond or not extra else "  → " + extra))


d = tempfile.mkdtemp()
C.LOG_JSONL = C.Path(d) / "log.jsonl"
C.OPTS.update(image_ext=".jpg,.jpeg,.png", skip_json="metadata.json", auto_csv=False)
J.GAP9_FILE = J.Path(d) / "dec.json"; J.GAP9_TOD_FILE = J.Path(d) / "tod.json"; J.GAP9_FIX_FILE = J.Path(d) / "fix.json"
J.GAP9_BAK_DIR = J.Path(d) / "json_backup"
for k in ("dec", "tod", "fix"):
    J._G9[k] = None
T = lambda s: datetime.strptime(s, "%Y-%m-%d %H:%M:%S").timestamp()
root = os.path.join(d, "Takeout", "2004년의 사진"); os.makedirs(root)
rows = []
for i in range(45):                                    # 30개를 넘겨 백그라운드 작업 경로도 시험
    jt = T("2004-01-09 13:00:00") + i * 60
    p = os.path.join(root, f"p{i:02d}.jpg"); open(p, "wb").write(b"x"); m = jt - 9 * 3600; os.utime(p, (m, m))
    jp = p + ".json"; json.dump({"photoTakenTime": {"timestamp": str(int(jt)), "formatted": "x"}}, open(jp, "w"))
    rows.append(dict(p=p, t=jt, s="json", why="", m=m, c=m, jp=jp, dm=True, dc=True))
J.DATE.update(rows=rows, root=os.path.join(d, "Takeout"), tol=5)

print("[1] 구분 전체 목록")
ids = J.g_date_gap9_ids({"g": ["all"]})["paths"]
check("전체 구분에 9시간 어긋남 45개가 모두 나옴", len(ids) == 45, str(len(ids)))
check("없는 구분(done)은 비어 있음", J.g_date_gap9_ids({"g": ["done"]})["paths"] == [])
hum = J.g_date_gap9_ids({"g": ["human"]})["paths"]; jsn = J.g_date_gap9_ids({"g": ["json"]})["paths"]; fil = J.g_date_gap9_ids({"g": ["file"]})["paths"]
check("구분별 합이 전체와 같음", len(hum) + len(jsn) + len(fil) == 45, f"{len(hum)}+{len(jsn)}+{len(fil)}")

print("[2] 줄마다 선택 처리 (30개 이하는 바로 처리)")
r = J.p_date_gap9_sel({"json": [ids[0]], "file": [ids[1]], "m": True, "c": False, "fixjson": True})
check("json 1개 + 파일 1개 처리됨", r.get("ok") and r.get("json") == 1 and r.get("file") == 1, str(r))
check("json 선택은 파일 날짜가 촬영 날짜로 바뀜", abs(os.stat(ids[0]).st_mtime - rows[0]["t"]) < 2)
check("파일 선택은 json 촬영시각이 파일 날짜로 고쳐짐(fixjson)", abs(int(json.load(open(ids[1] + ".json"))["photoTakenTime"]["timestamp"]) - int(round(os.stat(ids[1]).st_mtime))) <= 1)
check("처리한 사진은 구분 전체 목록에서 빠짐", ids[0] not in J.g_date_gap9_ids({"g": ["all"]})["paths"] and ids[1] not in J.g_date_gap9_ids({"g": ["all"]})["paths"])
r = J.p_date_gap9_sel({"json": [ids[0]], "m": True})
check("이미 처리한 사진만 보내면 거절", not r.get("ok"))
r = J.p_date_gap9_sel({"json": [ids[2]], "m": False, "c": False})
check("json 선택인데 바꿀 날짜를 안 고르면 거절", not r.get("ok") and "날짜" in r.get("error", ""))

print("[3] 많이 선택 (백그라운드 작업)")
rest = J.g_date_gap9_ids({"g": ["all"]})["paths"]
r = J.p_date_gap9_sel({"json": rest[:20], "file": rest[20:], "m": True, "c": False, "fixjson": False})
check("30개 넘으면 작업으로 시작됨", r.get("ok") and r.get("started"), str(r))
while C.JOB["running"]:
    time.sleep(0.05)
check("작업이 끝나고 메시지가 나옴", "선택 결정" in (C.JOB.get("msg") or ""), str(C.JOB.get("msg") or C.JOB.get("error")))
check("json 선택 20개의 파일 날짜가 바뀜", all(abs(os.stat(p).st_mtime - next(x["t"] for x in rows if x["p"] == p)) < 2 for p in rest[:20]))
check("파일 선택 사진은 파일 날짜 그대로(결정만 기록)", all(J.g9_dec().get(p) == "file" for p in rest[20:]))
check("남은 9시간 어긋남 사진이 없음", J.g_date_gap9_ids({"g": ["all"]})["paths"] == [])
shutil.rmtree(d, ignore_errors=True)
print("\n" + "=" * 60)
print(f"결과: {OK}/{OK + FAIL} 통과" + ("  — 모두 정상입니다." if not FAIL else f"  — 실패 {FAIL}개"))
sys.exit(1 if FAIL else 0)
