# -*- coding: utf-8 -*-
"""
⏱ 9시간 어긋남 — 국내/해외 위치 규칙(v20) 자체 점검 (self_test_gap9geo.py)

  py self_test_gap9geo.py

* 임시 폴더에 가짜 사진·json 을 만들어 점검합니다. 내 사진·설정·기록은 건드리지 않습니다.
* 끝에 [실패] 가 나오면 그 항목 이름을 AI 에게 알려 주세요.
"""
import importlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import self_test_iphone as T

check = T.check
SEOUL, BUSAN, PARIS, TOKYO, TSUSHIMA = (37.55, 127.0), (35.1, 129.0), (48.85, 2.35), (35.68, 139.69), (34.65, 129.3)


def main():
    try:
        from PIL import Image
    except ImportError:
        print("Pillow 가 없어 점검할 수 없습니다.  py -m pip install pillow")
        sys.exit(1)
    tmp = Path(tempfile.mkdtemp(prefix="takeout_g9_"))
    root = tmp / "Photos" / "모음"
    root.mkdir(parents=True)
    try:
        C = importlib.import_module("takeout_common")
        C.OPTS.update(image_ext=".jpg,.jpeg,.png,.gif,.webp,.bmp,.tif,.tiff", skip_json=",".join(sorted(C.SKIP_JSON)), date_tol=5,
                      trash_name="Takeout_삭제대기", use_recycle=False, auto_csv=False, scan_threads=2,
                      restore_folder="삭제복원", backup_keep=30)
        C.LOG_JSONL, C.SETTINGS_FILE, C.SHA_FILE = tmp / "log.jsonl", tmp / "settings.json", tmp / "sha.json"
        J = importlib.import_module("json_engine")
        J.GAP9_FILE, J.GAP9_TOD_FILE, J.GAP9_GEO_FILE, J.GAP9_FIX_FILE, J.GAP9_BAK_DIR = (
            tmp / "g9.json", tmp / "tod.json", tmp / "geo.json", tmp / "fix.json", tmp / "bak")
        J._G9.update(dec=None, tod=None, fix=None)
        J._G9G.update(geo=None, idx=None, sig=None)

        seed = [100]

        def photo(name, taken, mtime, geo=None, exif_gps=None):
            seed[0] += 1
            ex = None
            if exif_gps:
                e = Image.Exif()
                e[0x8825] = {1: "N", 2: (int(exif_gps[0]), int((exif_gps[0] % 1) * 60), 0), 3: "E", 4: (int(exif_gps[1]), int((exif_gps[1] % 1) * 60), 0)}
                ex = e.tobytes()
            T.save_jpg(Image, T.pattern(Image, seed[0]), root / name, ex)
            d = {"photoTakenTime": {"timestamp": str(int(taken.timestamp()))}}
            if geo:
                d["geoData"] = {"latitude": geo[0], "longitude": geo[1], "altitude": 0.0}
            (root / (name + ".json")).write_text(json.dumps(d))
            os.utime(root / name, (mtime.timestamp(), mtime.timestamp()))

        H9 = timedelta(hours=9)
        dt = lambda *a: datetime(*a)
        photo("k1_json_day.jpg", dt(2019, 6, 10, 14), dt(2019, 6, 10, 14) - H9, SEOUL)     # json 14:00(낮) / 수정일 05:00(새벽)
        photo("k2_file_day.jpg", dt(2019, 6, 11, 3), dt(2019, 6, 11, 3) + H9, SEOUL)       # json 03:00(밤) / 수정일 12:00(낮)
        photo("k3_paris.jpg", dt(2019, 6, 12, 14), dt(2019, 6, 12, 14) - H9, PARIS)
        photo("k4_nogps.jpg", dt(2019, 6, 13, 14), dt(2019, 6, 13, 14) - H9)
        photo("k5_nb_kr.jpg", dt(2019, 7, 1, 14), dt(2019, 7, 1, 14) - H9)                  # GPS 없음, 같은 날 국내 사진 있음
        photo("nb_seoul.jpg", dt(2019, 7, 1, 10), dt(2019, 7, 1, 10), SEOUL)
        photo("k6_mixed.jpg", dt(2019, 8, 1, 14), dt(2019, 8, 1, 14) - H9)                  # 같은 날 국내·해외 섞임
        photo("nb_seoul2.jpg", dt(2019, 8, 1, 11), dt(2019, 8, 1, 11), SEOUL)
        photo("nb_tokyo.jpg", dt(2019, 8, 1, 12), dt(2019, 8, 1, 12), TOKYO)
        photo("k7_bothday.jpg", dt(2019, 6, 14, 9), dt(2019, 6, 14, 9) + H9, BUSAN)         # 둘 다 낮
        photo("k8_tsushima.jpg", dt(2019, 6, 15, 14), dt(2019, 6, 15, 14) - H9, TSUSHIMA)  # 국내 박스 밖(쓰시마)
        photo("k9_exifgps.jpg", dt(2019, 6, 16, 14), dt(2019, 6, 16, 14) - H9, None, SEOUL) # json 에 위치 없음, 사진 EXIF GPS

        def scan():
            C.job_begin("date-plan", "t", indeterminate=True)
            J._date_plan_work(str(root.parent), True, 0, True, 5, 0)
            return {os.path.basename(r["p"]): r for r in J.DATE["rows"]}

        print("\n[1] 9시간 어긋남 줄 + 위치 확인")
        rows = scan()
        gap = sorted(os.path.basename(r["p"]) for r in J.g9_rows())
        check("9시간 어긋남 9줄 (주변 사진 3장은 해당 없음)", len(gap) == 9 and all(n.startswith("k") for n in gap), gap)
        for r in J.g9_rows():
            J.g9_tod()[r["p"]] = ["모름", "테스트"]
        r = J.p_date_gap9_scan({})
        check("위치 확인 시작", r["ok"] and not r.get("msg"), r)
        check("위치 확인 종료", T.wait_job(C, 60) and not C.JOB["error"], C.JOB["error"])
        geo = J.g9_geo()
        check("위치 저장 파일 생성", J.GAP9_GEO_FILE.exists())
        check("json GPS 읽음 (서울)", geo[str(root / "k1_json_day.jpg")] and abs(geo[str(root / "k1_json_day.jpg")][0] - 37.55) < 1e-6)
        check("json 에 위치가 없으면 사진 EXIF GPS 를 읽음", geo[str(root / "k9_exifgps.jpg")] and abs(geo[str(root / "k9_exifgps.jpg")][0] - 37.5) < 0.1, geo[str(root / "k9_exifgps.jpg")])
        check("GPS 없는 사진은 0 으로 기록(다시 읽지 않음)", geo[str(root / "k4_nogps.jpg")] == 0)

        print("\n[2] 판정 규칙")
        R = lambda n: J.g9_judge(rows[n])
        j = R("k1_json_day.jpg")
        check("국내 · json 14:00 이 낮 → json", j["pick"] == "json" and "낮인 쪽" in j["rule"], j)
        j = R("k2_file_day.jpg")
        check("국내 · 수정일 12:00 이 낮 → 파일", j["pick"] == "file" and "수정일" in j["rule"], j)
        j = R("k3_paris.jpg")
        check("해외(GPS) → 직접 확인 필요", j["pick"] == "human" and "해외" in j["rule"], j)
        j = R("k8_tsushima.jpg")
        check("쓰시마는 국내가 아님 → 직접 확인 필요", j["pick"] == "human", j)
        j = R("k4_nogps.jpg")
        check("위치를 모르면 기존 판정 그대로 (위치 규칙 안 씀)", j["geo"] is None and "국내" not in j["rule"] and "해외" not in j["rule"], j)
        j = R("k5_nb_kr.jpg")
        check("GPS 없음 + 같은 날 국내 사진 → 국내로 보고 낮인 쪽(json)", j["geo"] and j["geo"]["kind"] == "kr" and "같은 날" in j["geo"]["why"] and j["pick"] == "json", j)
        j = R("k6_mixed.jpg")
        check("같은 날 국내·해외 섞임 → 직접 확인 필요", j["geo"]["kind"] == "mixed" and j["pick"] == "human", j)
        j = R("k7_bothday.jpg")
        check("국내 · 둘 다 낮이면 낮 규칙을 쓰지 않고 기존 점수 판정", "둘 다 낮" in j["rule"] and "낮인 쪽 결정" not in j["rule"], j)
        j = R("k9_exifgps.jpg")
        check("EXIF GPS(서울) → 국내 · json", j["pick"] == "json", j)

        print("\n[3] 목록 API · 자동 결정")
        d = J.g_date_gap9({"g": ["all"], "p": ["0"], "n": ["40"]})
        check("목록 API: 위치 요약 (국내 · 해외 · 모름)", d["geo"]["kr"] >= 5 and d["geo"]["abroad"] >= 3 and d["geo"]["unk"] == 1, d["geo"])
        check("목록 API: 줄마다 위치 정보", all("geo" in x["j"] for x in d["rows"]))
        c = d["counts"]
        check("직접 확인 필요에 해외·섞임이 들어 있음", c["human"] >= 3, c)
        before = {n: r["m"] for n, r in rows.items()}
        ra = J.p_date_gap9_auto({"m": True, "c": False, "fixjson": False})
        check("자동 결정 시작", ra["ok"], ra)
        check("자동 결정 종료", T.wait_job(C, 60) and not C.JOB["error"], C.JOB["error"])
        dec = J.g9_dec()
        check("국내 · json 쪽: 파일 날짜(수정일)가 촬영 날짜로 맞춰짐", abs((root / "k1_json_day.jpg").stat().st_mtime - dt(2019, 6, 10, 14).timestamp()) < 2)
        check("국내 · 수정일 쪽: 파일은 그대로, 결정만 기록", dec.get(str(root / "k2_file_day.jpg")) == "file" and abs((root / "k2_file_day.jpg").stat().st_mtime - before["k2_file_day.jpg"]) < 2)
        for n in ("k3_paris.jpg", "k6_mixed.jpg", "k8_tsushima.jpg"):
            check(f"해외·섞임은 건드리지 않음 ({n})", str(root / n) not in dec and abs((root / n).stat().st_mtime - before[n]) < 2)

        print("\n[4] 화면 연결")
        ui = (HERE / "ui" / "js" / "80_date.js").read_text(encoding="utf-8")
        check("화면: 위치 요약·줄별 위치 표시", "jd.geo" in ui and "d.geo" in ui and "낮/밤·촬영 장소 확인" in ui)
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
