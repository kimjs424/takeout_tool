# -*- coding: utf-8 -*-
"""
아이폰 정리(v16) 자체 점검 (self_test_iphone.py)

  py self_test_iphone.py

* 임시 폴더에 가짜 HEIC·MOV·JPG 를 직접 만들어(파일 구조까지 흉내) 새 기능을 점검합니다. 내 사진·설정은 건드리지 않습니다.
* HEIC 는 pillow-heif 없이 '파일 구조 읽기'로 날짜·카메라를 읽는지, 중복 묶기·카톡 원본 찾기·삭제대기·날짜 맞추기·폴더 정리까지 확인합니다.
* 끝에 [실패] 가 나오면 그 항목 이름을 AI 에게 알려 주세요.
"""
import importlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(("  [통과] " if ok else "  [실패] ") + name + (f"   -> {detail}" if (detail and not ok) else ""), flush=True)
    return bool(ok)


# ------------------------------------------------------------ 가짜 파일 만들기 (파일 구조까지 흉내)
def box(typ, payload):
    return struct.pack(">I4s", 8 + len(payload), typ) + payload


def fbox(typ, ver, payload):
    return box(typ, bytes([ver, 0, 0, 0]) + payload)


def exif_bytes(Image, make, model, dt, off, sub):
    ex = Image.Exif()
    ex[271], ex[272] = make, model
    ifd = {36867: dt}
    if off:
        ifd[36881] = off
    if sub:
        ifd[37521] = sub
    ex[0x8769] = ifd
    return ex.tobytes()


def make_heic(Image, path, make, model, dt, off, sub, w, h, body=b""):
    ex = struct.pack(">I", 6) + exif_bytes(Image, make, model, dt, off, sub)
    infe = lambda i, t: fbox(b"infe", 2, struct.pack(">HH4s", i, 0, t) + b"\x00")
    def meta(offset):
        iloc = fbox(b"iloc", 1, bytes([0x44, 0x00]) + struct.pack(">H", 1) + struct.pack(">HHH", 2, 0, 0)
                    + struct.pack(">H", 1) + struct.pack(">II", offset, len(ex)))
        ipco = box(b"ipco", fbox(b"ispe", 0, struct.pack(">II", 320, 240)) + fbox(b"ispe", 0, struct.pack(">II", w, h)))
        kids = (fbox(b"hdlr", 0, b"\0\0\0\0pict" + b"\0" * 12 + b"\0") + fbox(b"pitm", 0, struct.pack(">H", 1))
                + fbox(b"iinf", 0, struct.pack(">H", 2) + infe(1, b"hvc1") + infe(2, b"Exif")) + iloc + box(b"iprp", ipco))
        return fbox(b"meta", 0, kids)
    ftyp = box(b"ftyp", b"heic\0\0\0\0mif1heic")
    m0 = meta(0)
    off = len(ftyp) + len(m0) + 8                     # mdat 머리(8바이트) 뒤
    data = ftyp + meta(off) + box(b"mdat", ex + body)
    Path(path).write_bytes(data)


def make_mov(path, dt_local, off="+0900", make="Apple", model="iPhone 13", cid="CID-1", fullbox_meta=False, with_qt=True, mvhd_utc=None, w=1920, h=1080):
    def item(idx, val):
        return box(struct.pack(">I", idx), box(b"data", struct.pack(">II", 1, 0) + val.encode()))
    kv = [("com.apple.quicktime.creationdate", dt_local.strftime("%Y-%m-%dT%H:%M:%S") + off),
          ("com.apple.quicktime.make", make), ("com.apple.quicktime.model", model), ("com.apple.quicktime.content.identifier", cid)]
    keys = fbox(b"keys", 0, struct.pack(">I", len(kv)) + b"".join(box(b"mdta", k.encode())[0:0] + struct.pack(">I", 8 + len(k)) + b"mdta" + k.encode() for k, _ in kv))
    ilst = box(b"ilst", b"".join(item(i + 1, v) for i, (_k, v) in enumerate(kv)))
    meta_kids = box(b"hdlr", b"\0" * 8 + b"mdta" + b"\0" * 13) + keys + ilst
    meta = box(b"meta", (b"\0\0\0\0" if fullbox_meta else b"") + meta_kids)
    ct = int((mvhd_utc or datetime(2023, 5, 12, 5, 30, 22, tzinfo=timezone.utc)).timestamp()) + 2082844800
    mvhd = fbox(b"mvhd", 0, struct.pack(">IIII", ct, ct, 600, 6000) + b"\0" * 80)
    tkhd = fbox(b"tkhd", 0, b"\0" * 72 + struct.pack(">II", w << 16, h << 16))
    moov = box(b"moov", mvhd + box(b"trak", tkhd) + (meta if with_qt else b""))
    Path(path).write_bytes(box(b"ftyp", b"qt  \0\0\0\0qt  ") + moov + box(b"mdat", b"\0" * 2048))


def pattern(Image, seed, size=(400, 300)):
    """종이 접듯 그림 지문이 서로 다른 무늬 (seed 마다 다름)"""
    import random
    r = random.Random(seed)
    im = Image.new("RGB", size)
    px = im.load()
    bx = [(r.randint(0, size[0]), r.randint(0, size[1]), r.randint(30, 120), tuple(r.randint(0, 255) for _ in range(3))) for _ in range(14)]
    for x in range(size[0]):
        for y in range(size[1]):
            c = (x * 255 // size[0], y * 255 // size[1], (x + y) % 255)
            for cx, cy, rad, col in bx:
                if (x - cx) ** 2 + (y - cy) ** 2 < rad * rad:
                    c = col
            px[x, y] = c
    return im


def save_jpg(Image, im, path, exif=None, quality=92):
    kw = dict(quality=quality)
    if exif:
        kw["exif"] = exif
    im.save(path, "JPEG", **kw)


def wait_job(C, timeout=120):
    t0 = time.time()
    while C.JOB["running"] and time.time() - t0 < timeout:
        time.sleep(0.05)
    return not C.JOB["running"]


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    try:
        from PIL import Image
    except ImportError:
        print("Pillow 가 없어 점검할 수 없습니다.  py -m pip install pillow")
        sys.exit(1)
    tmp = Path(tempfile.mkdtemp(prefix="takeout_ip_"))
    root = tmp / "Takeout"
    sys.path.insert(0, str(HERE))
    try:
        C = importlib.import_module("takeout_common")
        for d in ("NEW/a", "NEW/b", "NEW/c", "NEW/d", "NEW/e", "NEW/f", "NEW/g", "NEW/h"):
            (root / d).mkdir(parents=True)
        C.ROOT, C.ORDER = root, ["NEW"]
        C.OPTS.update(image_ext=".jpg,.jpeg,.png,.gif,.webp,.bmp,.tif,.tiff", skip_json=",".join(sorted(C.SKIP_JSON)), date_tol=5,
                      trash_name="Takeout_삭제대기", use_recycle=False, auto_csv=False, scan_threads=2, ip_match_dist=6,
                      restore_folder="삭제복원", backup_keep=30)
        T1 = datetime(2023, 5, 12, 14, 30, 22, tzinfo=timezone(timedelta(hours=9))).timestamp()

        print("\n[1] 파일 안 촬영 정보 읽기 (pillow-heif 없이)")
        make_heic(Image, root / "NEW/a/IMG_0001.HEIC", "Apple", "iPhone 13", "2023:05:12 14:30:22", "+09:00", "123", 4032, 3024, b"X" * 5000)
        m = C.media_meta(root / "NEW/a/IMG_0001.HEIC")
        check("HEIC: 촬영일(시간대 포함)", m["ts"] == T1 and m["ts_src"] == "exif", m)
        check("HEIC: 제조사·모델·밀리초", (m["make"], m["model"], m["sub"]) == ("Apple", "iPhone 13", "123"), m)
        check("HEIC: 가로세로(가장 큰 것)", (m["w"], m["h"]) == (4032, 3024), m)
        make_mov(root / "NEW/a/IMG_0001.MOV", datetime(2023, 5, 12, 14, 30, 22))
        v = C.media_meta(root / "NEW/a/IMG_0001.MOV")
        check("MOV: 애플 촬영시각(+09:00)", v["ts"] == T1 and v["ts_src"] == "quicktime", v)
        check("MOV: 제조사·라이브 짝 번호·크기", (v["make"], v["cid"], v["w"], v["h"]) == ("Apple", "CID-1", 1920, 1080), v)
        make_mov(root / "NEW/h/x.mov", datetime(2023, 5, 12, 14, 30, 22), fullbox_meta=True)
        check("MOV: 다른 메타 머리 방식도 읽음", C.media_meta(root / "NEW/h/x.mov")["ts"] == T1)
        make_mov(root / "NEW/h/y.mp4", datetime(2023, 5, 12, 14, 30, 22), with_qt=False)
        y = C.media_meta(root / "NEW/h/y.mp4")
        check("영상: 애플 정보가 없으면 영상 기록시각(UTC→정확한 시각)", y["ts_src"] == "mvhd" and y["ts"] == T1, y)
        (root / "NEW/h/broken.heic").write_bytes(b"\0" * 10)
        check("깨진 HEIC: 오류 없이 빈 값", C.media_meta(root / "NEW/h/broken.heic")["ts"] is None)
        (root / "NEW/h/broken.heic").unlink()

        print("\n[2] 가짜 사진 모음 만들기")
        shutil.copy2(root / "NEW/a/IMG_0001.HEIC", root / "NEW/b/IMG_0001.HEIC")          # 완전 동일 복사본
        shutil.copy2(root / "NEW/a/IMG_0001.MOV", root / "NEW/b/IMG_0001.MOV")
        (root / "NEW/b/IMG_0001.AAE").write_text("<plist/>")
        base = pattern(Image, 1)
        ex1 = Image.Exif()
        ex1[271], ex1[272] = "Apple", "iPhone 13"
        ex1[0x8769] = {36867: "2023:05:12 14:30:22", 36881: "+09:00", 37521: "123"}
        save_jpg(Image, base.resize((400, 300)), root / "NEW/c/IMG_0001.jpg", ex1)              # HEIC 와 같은 촬영(JPG판)
        (root / "NEW/c/IMG_0001.jpg.json").write_text(json.dumps({"photoTakenTime": {"timestamp": str(int(T1))}}))
        save_jpg(Image, base, root / "NEW/f/IMG_E0001.JPG", ex1)                                # 편집본: 중복 아님
        orig = pattern(Image, 2)
        T2 = datetime(2022, 8, 1, 9, 0, 0, tzinfo=timezone(timedelta(hours=9))).timestamp()
        ex2 = Image.Exif()
        ex2[271], ex2[272] = "Apple", "iPhone 12"
        ex2[0x8769] = {36867: "2022:08:01 09:00:00", 36881: "+09:00", 37521: "500"}
        save_jpg(Image, orig, root / "NEW/e/IMG_0200.jpg", ex2)
        save_jpg(Image, orig.resize((200, 150)), root / "NEW/d/KakaoTalk_20230601_101010123.jpg", None, 60)   # 카톡: 정보 없음·작음
        save_jpg(Image, pattern(Image, 3), root / "NEW/d/KakaoTalk_20230602_111111111.jpg", None, 60)        # 원본 없는 카톡(유일본)
        Image.new("RGB", (390, 844), (10, 20, 30)).save(root / "NEW/g/Screenshot 2023-01-01.png")
        for i, sub in enumerate(("100", "200")):                                                # 연사: 밀리초가 다름 → 중복 아님
            e = Image.Exif()
            e[271], e[272] = "Apple", "iPhone 13"
            e[0x8769] = {36867: "2023:07:01 10:00:00", 36881: "+09:00", 37521: sub}
            save_jpg(Image, pattern(Image, 10 + i), root / f"NEW/g/IMG_{300 + i}.jpg", e)
        e = Image.Exif()
        e[271], e[272] = "Apple", "iPhone 13"
        e[0x8769] = {36867: "2023:07:03 10:00:00", 36881: "+09:00", 37521: "100"}
        save_jpg(Image, pattern(Image, 40), root / "NEW/g/IMG_500.jpg", e)                                 # 연사 첫 컷 (밀리초 100)
        for i in range(2):                                                                      # 밀리초 없음 → 연사 가능성 경고 묶음
            e = Image.Exif()
            e[271], e[272] = "Apple", "iPhone 13"
            e[0x8769] = {36867: "2023:07:02 10:00:00", 36881: "+09:00"}
            save_jpg(Image, pattern(Image, 20 + i), root / f"NEW/g/IMG_{400 + i}.jpg", e)

        def sub_exif(dt, sub=None):
            e = Image.Exif()
            e[271], e[272] = "Apple", "iPhone 13"
            e[0x8769] = {36867: dt, 36881: "+09:00", **({37521: sub} if sub else {})}
            return e
        # 연사 컷(밀리초 100·200) + 밀리초 없는 사본들: 501 의 복사본(502)은 그 컷에 붙고, 어느 컷도 아닌 사진(503)은 묶지 않음
        c501 = pattern(Image, 41)
        save_jpg(Image, c501, root / "NEW/g/IMG_501.jpg", sub_exif("2023:07:03 10:00:00", "200"))
        save_jpg(Image, c501.resize((200, 150)), root / "NEW/g/IMG_502.jpg", sub_exif("2023:07:03 10:00:00"), 60)
        save_jpg(Image, pattern(Image, 43), root / "NEW/g/IMG_503.jpg", sub_exif("2023:07:03 10:00:00"))
        # 밀리초 없는 백업·복사본 쌍 (같은 그림을 다시 저장)
        c410 = pattern(Image, 50)
        save_jpg(Image, c410, root / "NEW/g/IMG_410.jpg", sub_exif("2023:07:04 10:00:00"), 92)
        save_jpg(Image, c410, root / "NEW/g/IMG_411.jpg", sub_exif("2023:07:04 10:00:00"), 55)
        # 밀리초도 없고 그림도 비교 못 하는 HEIC 쌍 (pillow-heif 로 열 수 없는 가짜 HEIC → 연사 의심으로 남음)
        make_heic(Image, root / "NEW/g/IMG_600.HEIC", "Apple", "iPhone 13", "2023:07:05 10:00:00", "+09:00", None, 4032, 3024, b"A" * 3000)
        make_heic(Image, root / "NEW/g/IMG_601.HEIC", "Apple", "iPhone 13", "2023:07:05 10:00:00", "+09:00", None, 4032, 3024, b"B" * 4000)
        save_jpg(Image, pattern(Image, 60), root / "NEW/h/nodate_1234.jpg", None)                      # 날짜가 아무 데도 없는 사진
        save_jpg(Image, pattern(Image, 30), root / "NEW/h/plain_with_json.jpg", None)             # 정보 없는 JPG + 구글 json
        (root / "NEW/h/plain_with_json.jpg.json").write_text(json.dumps({"photoTakenTime": {"timestamp": str(int(T1) + 86400 * 40)}}))

        print("\n[3] 읽기 전용 검사 · 출처 판정 · 중복 묶기")
        E = importlib.import_module("iphone_engine")
        C.LOG_JSONL, C.SETTINGS_FILE, C.SHA_FILE = tmp / "log.jsonl", tmp / "settings.json", tmp / "sha.json"   # 내 기록·설정 파일은 건드리지 않음
        E.IP_CACHE_FILE = tmp / "ipc.json"
        E.IP_MANUAL_FILE = tmp / "manual.json"
        before = sorted(str(p) for p in root.rglob("*"))
        check("검사 시작", E.p_scan({"extra": []})["ok"])
        check("검사 종료", wait_job(C) and not C.JOB["error"], C.JOB["error"])
        s = E.ip_summary()
        check("검사는 파일을 바꾸지 않음", before == sorted(str(p) for p in root.rglob("*")))
        F = E.IP["files"]
        heic = F[str(root / "NEW/a/IMG_0001.HEIC")]
        check("출처: HEIC(애플)=apple · 라이브짝 인식", heic["src"] == "apple" and heic["live"], (heic["src"], heic["live"]))
        check("출처: KakaoTalk 이름=kakao", F[str(root / "NEW/d/KakaoTalk_20230601_101010123.jpg")]["src"] == "kakao")
        check("출처: PNG 스크린샷", F[str(root / "NEW/g/Screenshot 2023-01-01.png")]["src"] == "screenshot")
        check("구글 json 있음 인식", bool(F[str(root / "NEW/c/IMG_0001.jpg")]["json"]) and not heic["json"])
        check("편집본(IMG_E) 인식", F[str(root / "NEW/f/IMG_E0001.JPG")]["edited"])
        gk = {}
        for g in E.IP["groups"]:
            gk.setdefault(g["kind"], []).append(g)
        ex = [g for g in gk.get("exact", []) if g["members"][0]["ext"] == ".heic"]
        check("완전 동일 묶음(HEIC 복사본)", len(ex) == 1 and len(ex[0]["members"]) == 2)
        check("완전 동일: 남길 것=라이브 영상 짝이 있는 쪽", ex and ex[0]["members"][0]["p"].endswith(os.path.join("a", "IMG_0001.HEIC")))
        sh = [g for g in gk.get("shot", []) if not g["amb"] and any(m["name"] == "IMG_0001.jpg" for m in g["members"])]
        check("같은 촬영 묶음(HEIC↔JPG), 편집본은 제외", len(sh) == 1 and {m["ext"] for m in sh[0]["members"]} == {".heic", ".jpg"}
              and not any(m["edited"] for m in sh[0]["members"]), [[m["name"] for m in g["members"]] for g in gk.get("shot", [])])
        check("같은 촬영: 남길 것=HEIC 원본", sh and sh[0]["members"][0]["ext"] == ".heic")
        check("연사(밀리초 다름)는 묶지 않음", not any("IMG_300" in m["name"] or "IMG_301" in m["name"] for g in E.IP["groups"] for m in g["members"]))
        allm = [(g["kind"], m["name"]) for g in E.IP["groups"] for m in g["members"]]
        check("연사 두 컷(밀리초 100·200)을 밀리초 없는 사진이 한 묶음으로 이어 붙이지 않음",
              not any({"IMG_500.jpg", "IMG_501.jpg"} <= {m["name"] for m in g["members"]} for g in E.IP["groups"]))
        grp_of = lambda n: [{m["name"] for m in g["members"]} for g in E.IP["groups"] if n in {m["name"] for m in g["members"]}]
        check("연사 컷(501)의 밀리초 없는 복사본(502)은 그림 비교로 그 컷에 붙음", {"IMG_501.jpg", "IMG_502.jpg"} in grp_of("IMG_502.jpg"), grp_of("IMG_502.jpg"))
        g502 = next(g for g in E.IP["groups"] if "IMG_502.jpg" in {m["name"] for m in g["members"]})
        check("그 묶음은 '그림 비교로 확인'으로 표시되고 같은 촬영 칩에 들어감", g502["pix"] and not g502["amb"] and g502["kind"] == "shot" and g502["members"][0]["name"] == "IMG_501.jpg")
        check("어느 컷의 것도 아닌 밀리초 없는 사진(IMG_503)은 묶지 않음", grp_of("IMG_503.jpg") == [] and E.ip_summary()["burst_skip"] >= 1)
        check("밀리초 없는 그림 다른 두 장(IMG_400·401)은 연사로 보고 묶지 않음", grp_of("IMG_400.jpg") == [] and E.ip_summary()["burst_split"] >= 2, E.ip_summary()["burst_split"])
        g410 = next((g for g in E.IP["groups"] if {"IMG_410.jpg", "IMG_411.jpg"} <= {m["name"] for m in g["members"]}), None)
        check("밀리초 없는 백업·복사본 쌍(IMG_410·411)은 복사본으로 묶임", g410 and g410["pix"] and not g410["amb"] and g410["members"][0]["name"] == "IMG_410.jpg")
        amb = [g for g in gk.get("shot", []) if g["amb"]]
        amb = [g for g in E.IP["groups"] if g["amb"]]
        check("그림도 비교 못 하는 HEIC 쌍은 '연사 의심'으로 남음", len(amb) == 1 and {m["name"] for m in amb[0]["members"]} == {"IMG_600.HEIC", "IMG_601.HEIC"})
        sm = E.ip_summary()["groups"]
        check("요약: 같은 촬영·연사 의심을 따로 셈", sm.get("burst") == 1 and sm.get("shot") == 3, sm)
        check("요약: 복사본 판정 묶음 수", E.ip_summary()["burst_pix"] == 2, E.ip_summary()["burst_pix"])
        gb = E.g_groups({"kind": ["burst"], "p": ["0"], "n": ["12"]})
        gs = E.g_groups({"kind": ["shot"], "p": ["0"], "n": ["12"]})
        check("목록 거르기: 연사 의심 / 같은 촬영 이 서로 겹치지 않음", gb["total"] == 1 and gs["total"] == 3 and gb["groups"][0]["id"] not in {g["id"] for g in gs["groups"]})
        check("각 사진에 밀리초가 표시용으로 담김", all("sub" in m for g in E.IP["groups"] for m in g["members"]))
        rec = E.g_recommend({"kinds": ["exact,shot,match"]})
        check("추천: 연사 의심(비교 못 한) 묶음은 기본 추천에서 제외", str(amb[0]["id"]) not in {str(k) for k in rec["sel"]})
        check("추천: 그림으로 복사본 확인한 묶음은 기본 추천에 포함", str(g410["id"]) in {str(k) for k in rec["sel"]} and str(g502["id"]) in {str(k) for k in rec["sel"]}
              and rec["sel"][g410["id"]] == [next(m["p"] for m in g410["members"] if m["name"] == "IMG_411.jpg")])
        rec2 = E.g_recommend({"kinds": ["exact,shot,match"], "amb": ["1"]})
        check("추천(연사 의심 포함): 연사 의심 묶음도 추천됨", str(amb[0]["id"]) in {str(k) for k in rec2["sel"]} and rec2["n"] > rec["n"])

        print("\n[3b] 미리보기·재생 (영상 장면 · 원본 보내기 · 탐색기 열기)")
        mov = str(root / "NEW/a/IMG_0001.MOV")
        msize = os.path.getsize(mov)
        rr = E.g_raw({"p": [mov]})
        check("원본 보내기: 검사한 영상은 200 으로 전달", rr[0] == 200 and len(rr[1]) == msize and "video" in rr[2], (rr[0], rr[2]))
        C.REQ.headers = {"Range": "bytes=0-9"}
        rr = E.g_raw({"p": [mov]})
        check("영상 Range 요청 → 206 + Content-Range", rr[0] == 206 and len(rr[1]) == 10 and rr[3]["Content-Range"] == f"bytes 0-9/{msize}", rr[:1])
        C.REQ.headers = {"Range": "bytes=-5"}
        rr = E.g_raw({"p": [mov]})
        check("끝에서 N바이트 요청(MOV 정보는 파일 끝에 있는 경우가 많음)", rr[0] == 206 and len(rr[1]) == 5 and rr[3]["Content-Range"] == f"bytes {msize - 5}-{msize - 1}/{msize}")
        C.REQ.headers = {"Range": f"bytes={msize + 100}-"}
        check("범위를 벗어나면 416", E.g_raw({"p": [mov]})[0] == 416)
        C.REQ.headers = {}
        check("검사하지 않은 파일은 못 받음(경로 조작 방지)", E.g_raw({"p": [str(tmp / "log.jsonl")]})[0] == 404)
        check("모르는 파일은 탐색기 열기도 거절", not E.p_reveal({"p": str(tmp / "log.jsonl")})["ok"])
        if shutil.which("ffmpeg"):
            mp4 = tmp / "real.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=2:size=160x120:rate=10", "-pix_fmt", "yuv420p", str(mp4)], check=True)
            E.IP["files"][str(mp4)] = dict(kind="video", ext=".mp4", name="real.mp4")
            tr = E.g_thumb({"p": [str(mp4)]})
            check("MP4 썸네일: ffmpeg 가 있으면 영상 장면(JPEG)", tr[0] == 200 and tr[2] == "image/jpeg" and tr[1][:2] == b"\xff\xd8", (tr[0], tr[2]))
            C.REQ.headers = {"Range": "bytes=0-99"}
            check("진짜 MP4 Range 재생 요청 → 206", E.g_raw({"p": [str(mp4)]})[0] == 206)
            C.REQ.headers = {}
            del E.IP["files"][str(mp4)]
        else:
            print("  (ffmpeg 가 없어 영상 장면 썸네일은 건너뜀)")
        ph = E.g_thumb({"p": [mov]})
        check("장면을 못 뽑는 영상은 안내 그림(SVG)으로 대체", ph[0] == 200 and ph[2] == "image/svg+xml", (ph[0], ph[2]))

        print("\n[4] 날짜 판정")
        dr = {os.path.basename(r["p"]): r for r in E.ip_date_rows("all")}
        k1 = dr["KakaoTalk_20230601_101010123.jpg"]
        check("카톡 날짜=추정(받은 날)", k1["cat"] == "est" and "카톡" in k1["s"], k1)
        check("구글 json 날짜 인정", dr["IMG_0001.jpg"]["s"] in ("EXIF",), dr["IMG_0001.jpg"])
        check("EXIF 없는 사진은 구글 json 날짜 사용", dr["plain_with_json.jpg"]["s"] == "구글 json" and dr["plain_with_json.jpg"]["t"] == T1 + 86400 * 40, dr["plain_with_json.jpg"])
        check("HEIC 날짜=EXIF", dr["IMG_0001.HEIC"]["s"] == "EXIF" and dr["IMG_0001.HEIC"]["t"] == T1)
        check("MOV 날짜=QuickTime", dr["IMG_0001.MOV"]["s"] == "QuickTime")

        print("\n[5] 카톡 원본 찾기 (그림 지문)")
        check("원본 찾기 시작", E.p_match({})["ok"])
        check("원본 찾기 종료", wait_job(C) and not C.JOB["error"], C.JOB["error"])
        mg = [g for g in E.IP["groups"] if g["kind"] == "match"]
        check("카톡 사진이 원본(IMG_0200)과 짝지어짐", len(mg) == 1 and mg[0]["members"][0]["name"] == "IMG_0200.jpg"
              and {m["name"] for m in mg[0]["members"]} == {"IMG_0200.jpg", "KakaoTalk_20230601_101010123.jpg"}, [[m["name"] for m in g["members"]] for g in mg])
        check("원본 없는 카톡 사진은 그대로(유일본)", all("111111111" not in m["name"] for g in E.IP["groups"] for m in g["members"]))
        check("짝지은 카톡 사진은 원본의 촬영일을 물려받음", F[str(root / "NEW/d/KakaoTalk_20230601_101010123.jpg")].get("inherit_ts") == T2)
        dr = {os.path.basename(r["p"]): r for r in E.ip_date_rows("all")}
        check("물려받은 날짜는 '추정'이 아님", dr["KakaoTalk_20230601_101010123.jpg"]["cat"] in ("diff", "ok") and dr["KakaoTalk_20230601_101010123.jpg"]["t"] == T2)
        check("원본 못 찾은 카톡은 계속 '추정'", dr["KakaoTalk_20230602_111111111.jpg"]["cat"] == "est")

        print("\n[6] 삭제 대기함으로 보내기 (안전장치·짝 파일)")
        gid = ex[0]["id"] if ex else None
        gex = next(g for g in E.IP["groups"] if g["kind"] == "exact" and g["members"][0]["ext"] == ".heic")
        keep, dup = gex["members"][0]["p"], gex["members"][1]["p"]
        r0 = E.p_apply({"groups": [{"id": gex["id"], "trash": [keep]}]})
        check("남길 파일은 삭제 대기함으로 보낼 수 없음", not r0["ok"])
        r1 = E.p_apply({"groups": [{"id": gex["id"], "trash": [dup]}]})
        check("삭제대기 이동 시작", r1["ok"])
        check("삭제대기 이동 종료", wait_job(C) and not C.JOB["error"], C.JOB["error"])
        check("복사본(HEIC) 이동됨", not Path(dup).exists() and Path(keep).exists())
        check("복사본의 라이브 영상·AAE 도 함께 이동", not (root / "NEW/b/IMG_0001.MOV").exists() and not (root / "NEW/b/IMG_0001.AAE").exists())
        check("남길 파일의 라이브 영상은 그대로", (root / "NEW/a/IMG_0001.MOV").exists())
        log = [e for e in C.read_log() if e["action"].startswith("삭제(")]
        check("작업기록에 남음(복원 가능한 형식)", len(log) >= 3 and all(e["ok"] and Path(e["trash"]).exists() for e in log), log[:1])
        check("목록에서도 빠짐", all(m["p"] != dup for g in E.IP["groups"] for m in g["members"]))

        print("\n[6b] 직접 입력 촬영일 (추정·못 찾음 사진에 수동으로)")
        nd = str(root / "NEW/h/nodate_1234.jpg")
        T3 = datetime(2021, 3, 4, 12, 0, 0).timestamp()
        row = next(r for r in E.ip_date_rows("all") if r["p"] == nd)
        check("날짜가 아무 데도 없는 사진은 '못 찾음'", row["cat"] == "none", row)
        gd = E.g_dates({"f": ["none"], "p": ["0"], "n": ["40"]})
        r_nd = next(r for r in gd["rows"] if r["p"] == nd)
        check("앞·뒤 사진 날짜 힌트(같은 폴더, 이름 순서)", r_nd["nb"]["prev"] is None and r_nd["nb"]["next"][0] == "plain_with_json.jpg"
              and r_nd["nb"]["next"][1] == T1 + 86400 * 40, r_nd.get("nb"))
        est_rows = E.g_dates({"f": ["est"], "p": ["0"], "n": ["40"]})["rows"]
        check("추정 날짜 행에도 힌트가 붙음", est_rows and all("nb" in r for r in est_rows))
        bad = E.p_date_set({"items": [{"p": nd, "t": 1000}, {"p": "/없는/파일.jpg", "t": T3}]})
        check("말이 안 되는 날짜·없는 파일은 거절", bad["n"] == 0 and bad["bad"] == 2, bad)
        r = E.p_date_set({"items": [{"p": nd, "t": T3}], "json": True, "apply": True, "m": True, "c": False})
        check("직접 입력 저장(+json 만들기+파일 날짜 반영 시작)", r["ok"] and r["n"] == 1 and r["json"] == 1 and r.get("apply") is True, r)
        check("파일 날짜 반영 종료", wait_job(C) and not C.JOB["error"], C.JOB["error"])
        row = next(r for r in E.ip_date_rows("all") if r["p"] == nd)
        check("판정이 '직접 입력'(믿을 만함)으로 바뀜", row["s"] == "직접 입력" and row["t"] == T3 and row["cat"] == "ok", row)
        check("수정한 날짜가 입력한 날짜로 바뀜", abs(os.stat(nd).st_mtime - T3) < 2)
        jp = root / "NEW/h/nodate_1234.jpg.supplemental-metadata.json"
        check("사진 옆에 촬영일 json 이 만들어짐(구글 형식)", jp.exists() and json.loads(jp.read_text(encoding="utf-8"))["photoTakenTime"]["timestamp"] == str(int(T3)))
        check("json 만든 것이 작업기록에 남음(복원하면 삭제되는 형식)", any(e["action"] == "json 복사" and e["dst"] == str(jp) and e["ok"] for e in C.read_log()))
        check("직접 입력이 저장 파일에 남음", json.loads((tmp / "manual.json").read_text(encoding="utf-8")).get(nd) == T3)
        check("'직접 입력' 모음 거르기", [x["p"] for x in E.ip_date_rows("manual")] == [nd] and E.g_dates({"f": ["manual"]})["total"] == 1)
        E.p_scan({"extra": []})
        wait_job(C)
        row = next(r for r in E.ip_date_rows("all") if r["p"] == nd)
        check("다시 검사해도 직접 입력한 날짜가 유지됨", row["s"] == "직접 입력" and row["t"] == T3, row)
        E.p_date_set({"items": [{"p": nd, "t": None}]})
        row = next(r for r in E.ip_date_rows("all") if r["p"] == nd)
        check("직접 입력을 지우면 만들어 둔 json 날짜가 쓰임", row["s"] == "구글 json" and row["t"] == T3 and "직접 입력" not in {r["s"] for r in E.ip_date_rows("all")}, row)
        mfile = json.loads((tmp / "manual.json").read_text(encoding="utf-8"))
        check("지운 항목은 저장 파일에서도 사라짐", nd not in mfile)

        print("\n[7] 파일 날짜 맞추기 · 날짜별 폴더 정리")
        pk = str(root / "NEW/a/IMG_0001.HEIC")
        os.utime(pk, (time.time(), time.time()))
        r2 = E.p_date_apply({"m": True, "c": False, "est": False})
        check("날짜 맞추기 시작", r2["ok"], r2)
        check("날짜 맞추기 종료", wait_job(C) and not C.JOB["error"], C.JOB["error"])
        check("수정한 날짜가 촬영일로 바뀜", abs(os.stat(pk).st_mtime - T1) < 2)
        check("추정 날짜 파일(원본 없는 카톡)은 건드리지 않음", abs(os.stat(root / "NEW/d/KakaoTalk_20230602_111111111.jpg").st_mtime - time.time()) < 600)
        dest = tmp / "정리완료"
        r3 = E.p_organize({"dest": str(dest), "est": False})
        check("날짜별 폴더 정리 시작", r3["ok"], r3)
        check("날짜별 폴더 정리 종료", wait_job(C) and not C.JOB["error"], C.JOB["error"])
        check("연도/연-월 폴더로 이동(HEIC+라이브 영상)", (dest / "2023/2023-05/IMG_0001.HEIC").exists() and (dest / "2023/2023-05/IMG_0001.MOV").exists(),
              [str(p.relative_to(tmp)) for p in dest.rglob("*")][:8])
        check("추정 날짜 파일은 옮기지 않음", (root / "NEW/d/KakaoTalk_20230602_111111111.jpg").exists())
        check("이동도 작업기록에 남음", any(e["action"] == "폴더 이동" and e["ok"] for e in C.read_log()))

        print("\n[8] 기존 '날짜 정보 보완'이 HEIC·MOV 를 읽는지")
        J = importlib.import_module("json_engine")
        C.job_begin("date-plan", "t", indeterminate=True)
        J._date_plan_work(str(dest), True, 0, True, 5, 0)
        rows = {os.path.basename(r["p"]): r for r in J.DATE["rows"]}
        check("날짜 보완: HEIC 촬영일 찾음", rows["IMG_0001.HEIC"]["t"] == T1 and rows["IMG_0001.HEIC"]["s"] == "EXIF", rows.get("IMG_0001.HEIC"))
        check("날짜 보완: MOV 촬영일 찾음", rows["IMG_0001.MOV"]["t"] == T1, rows.get("IMG_0001.MOV"))
    finally:
        sys.path.remove(str(HERE))
        shutil.rmtree(tmp, ignore_errors=True)
    bad = [n for n, o, _ in RESULTS if not o]
    print("\n" + "=" * 60)
    print(f"결과: {len(RESULTS) - len(bad)}/{len(RESULTS)} 통과" + ("  — 모두 정상입니다." if not bad else ""))
    for n in bad:
        print("  [실패]", n)
    sys.exit(0 if not bad else 1)


if __name__ == "__main__":
    main()
