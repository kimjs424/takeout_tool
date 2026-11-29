# -*- coding: utf-8 -*-
"""
json 없는 사진 → 촬영일 json 만들기(v20) 자체 점검 (self_test_mkjson.py)

  py self_test_mkjson.py

* 임시 폴더에 가짜 사진을 만들어 점검합니다. 내 사진·설정·기록은 건드리지 않습니다.
* 끝에 [실패] 가 나오면 그 항목 이름을 AI 에게 알려 주세요.
"""
import importlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import self_test_iphone as T          # 가짜 HEIC·JPG 만들기 도구를 가져다 씀 (점검은 실행되지 않음)

check = T.check


def main():
    try:
        from PIL import Image
    except ImportError:
        print("Pillow 가 없어 점검할 수 없습니다.  py -m pip install pillow")
        sys.exit(1)
    tmp = Path(tempfile.mkdtemp(prefix="takeout_mk_"))
    root = tmp / "Photos" / "모음"
    fyd = root / "2019년의 사진"
    fyd.mkdir(parents=True)
    try:
        C = importlib.import_module("takeout_common")
        C.OPTS.update(image_ext=".jpg,.jpeg,.png,.gif,.webp,.bmp,.tif,.tiff", skip_json=",".join(sorted(C.SKIP_JSON)), date_tol=5,
                      trash_name="Takeout_삭제대기", use_recycle=False, auto_csv=False, scan_threads=2,
                      restore_folder="삭제복원", backup_keep=30)
        C.LOG_JSONL, C.SETTINGS_FILE, C.SHA_FILE = tmp / "log.jsonl", tmp / "settings.json", tmp / "sha.json"
        J = importlib.import_module("json_engine")

        def jpg(name, seed, exif=None):
            T.save_jpg(Image, T.pattern(Image, seed), root / name, exif)

        ex = Image.Exif()
        ex[0x8769] = {36867: "2019:05:05 10:20:30"}
        jpg("exif_photo.jpg", 1, ex.tobytes())                                   # EXIF 날짜, json 없음
        jpg("IMG_20180304_091500.jpg", 2)                                        # 파일명(시각 포함), json 없음
        jpg("scan_20170102.jpg", 3)                                              # 파일명(날짜만)
        jpg("nothing.jpg", 4)                                                    # 어디서도 날짜를 못 찾음
        T.save_jpg(Image, T.pattern(Image, 6), fyd / "IMG_20150101_101010.jpg")   # 폴더 연도(2019)와 날짜 연도(2015)가 다름
        jpg("has_json.jpg", 5, ex.tobytes())                                     # json 있음 → 대상 아님
        (root / "has_json.jpg.json").write_text(json.dumps({"photoTakenTime": {"timestamp": "1500000000"}}))
        T.make_heic(Image, root / "IMG_9000.HEIC", "Apple", "iPhone 13", "2023:05:12 14:30:22", "+09:00", "123", 4032, 3024, b"X" * 3000)
        T1 = datetime(2023, 5, 12, 14, 30, 22, tzinfo=timezone(timedelta(hours=9))).timestamp()
        old = datetime(2001, 1, 1, 3, 0, 0).timestamp()
        for p in root.rglob("*.jpg"):
            os.utime(p, (old, old))                                              # 파일 날짜는 모두 같은 옛날 값
        before_files = sorted(p.name for p in root.rglob('*'))

        def scan(fb=0, use_name=True):
            C.job_begin("date-plan", "t", indeterminate=True)
            J._date_plan_work(str(root.parent), True, 0, use_name, 5, fb)
            return {os.path.basename(r["p"]): r for r in J.DATE["rows"]}

        print("\n[1] 날짜 확인 → json 없는 사진 후보")
        rows = scan()
        s = J.date_summary()
        check("요약에 'json 없음' 수가 있음 (6장: json 있는 1장 제외)", s.get("nojson") == 6, s.get("nojson"))
        c = J.mkj_counts()
        check("출처별 개수: EXIF 2(JPG+HEIC) · 파일명 2 · 파일명(날짜만) 1", c["by"]["EXIF"] == 2 and c["by"]["파일명"] == 2 and c["by"]["파일명(날짜만)"] == 1, c)
        check("날짜 못 찾은 1장은 만들 수 없음으로 셈", c["none"] == 1, c)
        check("json 이 있는 사진은 후보가 아님", "has_json.jpg" not in [os.path.basename(r["p"]) for r in J._mkj_cand()[0]])
        d = J.g_date_mkjson({"s": ["EXIF,파일명"], "p": ["0"], "n": ["30"]})
        check("목록 API: 기본 출처(EXIF·파일명) 4장", d["total"] == 4 and len(d["rows"]) == 4, d["total"])
        check("목록 API: 만들 json 이름 표시", all(r["jn"].endswith(".supplemental-metadata.json") for r in d["rows"]))
        check("목록 API: 출처를 늘리면 날짜만 있는 파일명도 포함", J.g_date_mkjson({"s": ["EXIF,파일명,파일명(날짜만)"]})["total"] == 5)
        check("확인은 파일을 바꾸지 않음", before_files == sorted(p.name for p in root.rglob('*')))

        print("\n[2] 한 장 만들기")
        one = str(root / "exif_photo.jpg")
        r = J.p_date_mkjson({"items": [one]})
        jp = root / "exif_photo.jpg.supplemental-metadata.json"
        check("한 장 만들기 성공", r["ok"] and r["made"] == 1 and jp.exists(), r)
        data = json.loads(jp.read_text(encoding="utf-8"))
        want = datetime(2019, 5, 5, 10, 20, 30).timestamp()
        check("json 촬영시각 = EXIF 날짜", int(data["photoTakenTime"]["timestamp"]) == int(want) and data["title"] == "exif_photo.jpg", data)
        check("작업기록에 'json 복사'로 남음 (복원하면 삭제되는 형식)", any(e["action"] == "json 복사" and e["dst"] == str(jp) and e["ok"] for e in C.read_log()))
        check("같은 사진을 또 만들면 건너뜀 (후보에서 빠짐)", not J.p_date_mkjson({"items": [one]})["ok"] or J.p_date_mkjson({"items": [one]}).get("made", 0) == 0)
        st = (root / "exif_photo.jpg").stat()
        check("파일 날짜는 바뀌지 않음", abs(st.st_mtime - old) < 2)

        print("\n[3] 다시 확인하면 만든 json 을 구글 json 처럼 읽음")
        rows = scan()
        check("다시 확인: 그 사진은 json 출처로 읽힘", rows["exif_photo.jpg"]["s"] == "json" and rows["exif_photo.jpg"]["t"] == int(want), rows["exif_photo.jpg"]["s"])
        check("다시 확인: json 없음 수가 줄어 5", J.date_summary()["nojson"] == 5, J.date_summary()["nojson"])

        print("\n[4] 선택한 출처 모두 만들기 (파일 날짜도 함께)")
        r = J.p_date_mkjson({"all": True, "src": ["EXIF", "파일명"], "fixfile": True, "m": True, "c": False})
        check("일괄 만들기 시작", r["ok"] and r.get("started"), r)
        check("일괄 만들기 종료", T.wait_job(C) and not C.JOB["error"], C.JOB["error"])
        names = {p.name for p in root.iterdir()}
        check("HEIC·파일명 사진에 json 생김", "IMG_9000.HEIC.supplemental-metadata.json" in names and "IMG_20180304_091500.jpg.supplemental-metadata.json" in names, sorted(names))
        check("추정 출처(파일명 날짜만)·못 찾은 사진은 만들지 않음", "scan_20170102.jpg.supplemental-metadata.json" not in names and "nothing.jpg.supplemental-metadata.json" not in names)
        hj = json.loads((root / "IMG_9000.HEIC.supplemental-metadata.json").read_text(encoding="utf-8"))
        check("HEIC json 촬영시각 = 파일 안 촬영일", int(hj["photoTakenTime"]["timestamp"]) == int(T1), hj)
        nj = json.loads((root / "IMG_20180304_091500.jpg.supplemental-metadata.json").read_text(encoding="utf-8"))
        check("파일명 사진 json = 파일명 날짜", int(nj["photoTakenTime"]["timestamp"]) == int(datetime(2018, 3, 4, 9, 15, 0).timestamp()), nj)
        check("파일 날짜(수정)가 촬영 날짜로 맞춰짐", abs((root / "IMG_20180304_091500.jpg").stat().st_mtime - datetime(2018, 3, 4, 9, 15, 0).timestamp()) < 2)
        check("'날짜 변경' 기록도 남음", any(e["action"] == "날짜 변경" and e["ok"] and "IMG_20180304" in e["src"] for e in C.read_log()))
        fj = fyd / "IMG_20150101_101010.jpg.supplemental-metadata.json"
        check("폴더 연도와 다른 사진도 json 은 만들되 파일 날짜는 안 바꿈 (폴더 기준 화면에서 따로 판단)", fj.exists() and abs((fyd / "IMG_20150101_101010.jpg").stat().st_mtime - old) < 2)
        check("json 이 있던 사진은 그대로", json.loads((root / "has_json.jpg.json").read_text())["photoTakenTime"]["timestamp"] == "1500000000")
        check("사진 파일 자체는 바뀌지 않음 (크기 그대로)", (root / "IMG_9000.HEIC").stat().st_size > 3000)

        print("\n[5] 복원(되돌리기)")
        ents = [e for e in C.read_log() if e["action"] == "json 복사" and e["ok"]]
        check("만든 json 이 모두 기록됨 (4개)", len(ents) == 4, len(ents))
        for e in ents:
            Path(e["dst"]).unlink()                                  # 복원 = 복사본 제거 (메뉴 복원과 같은 동작)
        check("지운 뒤 다시 확인하면 다시 후보로 나옴", scan() and J.date_summary()["nojson"] == 6, J.date_summary()["nojson"])

        print("\n[6] '못 찾았을 때 대신' 규칙 이어받기")
        rows = scan(fb=1)
        check("대신 규칙(이른 쪽 파일 날짜): 못 찾은 사진도 날짜가 생김", rows["nothing.jpg"]["s"] == "파일 날짜(이른 쪽)")
        c = J.mkj_counts()
        check("추정 출처로 분류됨 (기본 선택에는 없음)", c["by"]["파일 날짜(이른 쪽)"] == 1 and c["none"] == 0, c)
        r = J.p_date_mkjson({"all": True, "src": ["파일 날짜(이른 쪽)"]})
        T.wait_job(C)
        check("추정 출처를 골라야만 만들어짐", (root / "nothing.jpg.supplemental-metadata.json").exists())

        print("\n[8] 이름에 ' (2)' 가 들어 있는 사진 (Windows 복사본 이름) — json 짝 맞추기·무한 반복 방지")
        for f in root.rglob("*.supplemental-metadata.json"):
            f.unlink()
        jpg("pic (2).jpg", 7, ex.tobytes())                                      # json 없음
        jpg("old (2).jpg", 8, ex.tobytes())                                      # 구글 json 이 '이름 그대로' 붙어 있음
        (root / "old (2).jpg.supplemental-metadata.json").write_text(json.dumps({"photoTakenTime": {"timestamp": "1400000000"}}))
        check("키: 'X (2).jpg' 는 json 'X (2).jpg.supplemental-metadata.json' 과 짝", C.json_key("old (2).jpg.supplemental-metadata.json") in C.image_keys("old (2).jpg"), C.image_keys("old (2).jpg"))
        check("키: 기존 규칙 'X(1).jpg' ↔ 'X.jpg(1).json' 은 그대로", C.json_key("X.jpg(1).json") in C.image_keys("X(1).jpg"))
        check("키: 평범한 이름은 키가 늘지 않음", len(C.image_keys("plain.jpg")) == 1)
        rows = scan()
        check("날짜 확인: 이름 그대로인 json 을 찾음 (json 출처)", rows["old (2).jpg"]["s"] == "json" and rows["old (2).jpg"]["t"] == 1400000000, rows["old (2).jpg"]["s"])
        check("날짜 확인: json 없는 ' (2)' 사진은 만들기 후보", "pic (2).jpg" in [os.path.basename(r["p"]) for r in J._mkj_cand()[0]])
        r = J.p_date_mkjson({"items": [str(root / "pic (2).jpg")]})
        check("' (2)' 사진 json 만들기 성공", r["ok"] and r["made"] == 1, r)
        rows = scan()
        check("다시 확인하면 만든 json 을 찾음 → 다시 만들기 후보로 안 나옴", rows["pic (2).jpg"]["s"] == "json", rows["pic (2).jpg"]["s"])
        C.ROOT, C.ORDER = root.parent, ["모음"]
        J.build_plan()
        T.wait_job(C, 30)
        bad = [x for x in J.PLAN if "pic (2).jpg.supplemental" in x["json"] or "old (2).jpg.supplemental" in x["json"]]
        check("사진·json 정리: 만든 json·이름 그대로인 json 을 '사진 없는 json/중복'으로 잡지 않음 (지우기→다시 만들기 반복 없음)", not bad, [(x["action"], x["json"]) for x in bad])

        print("\n[7] 화면 파일 연결")
        ui = (HERE / "ui" / "js" / "80_date.js").read_text(encoding="utf-8")
        check("화면: 칩·분기 연결", 'chip("mkj"' in ui and 'return dtRowsMKJ()' in ui)
        check("엔진: 경로 등록", "/api/date/mkjson" in (HERE / "json_engine.py").read_text(encoding="utf-8"))
    finally:
        sys.path.remove(str(HERE))
        shutil.rmtree(tmp, ignore_errors=True)
    bad = [n for n, o, _ in T.RESULTS if not o]
    print("\n" + "=" * 60)
    print(f"결과: {len(T.RESULTS) - len(bad)}/{len(T.RESULTS)} 통과" + ("  — 모두 정상입니다." if not bad else ""))
    for n in bad:
        print("  [실패]", n)
    sys.exit(0 if not bad else 1)


if __name__ == "__main__":
    main()
