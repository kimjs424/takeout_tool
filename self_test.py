# -*- coding: utf-8 -*-
"""
사진 관리 도우미 - 자체 점검 (self_test.py)

코드를 고친 뒤 '실제 사진에 쓰기 전에' 한 번 돌려 보는 점검 도구입니다.
  py self_test.py

* 임시 폴더에 가짜 사진(몇 장)과 프로그램 복사본을 만들어 메뉴·엔진을 실제로 켜고, 모든 기능을 차례로 호출합니다.
* 내 사진·설정·기록 파일은 전혀 건드리지 않습니다 (끝나면 임시 폴더는 지워짐).
* 끝에 '통과/실패' 목록이 나오고, 실패가 있으면 종료 코드가 1 입니다. 실패한 항목 이름을 AI에게 알려 주면 됩니다.
* 점검하는 것: 화면 조립, 엔진 켜짐, 사진뷰어(색인·날짜·사람·지도·검색·썸네일·동영상 Range, AI/지역 이름은 가짜 모듈로, 색인별 마지막 실행 기록), 사진·json 정리, 중복관리(완전 동일/비슷한 사진), 썸네일, 병렬 처리 결과 동일성,
  날짜 정보 보완, 폴더 이동, 삭제대기 → 복원(1장·일괄), 작업 기록 CSV, 엔진이 꺼졌을 때 자동 재시작
"""
import argparse
import json
from datetime import datetime
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None

ORDER = ["최근년도별", "NEW", "OLD", "Google 포토"]
RESULTS = []
_OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(("  [통과] " if ok else "  [실패] ") + name + (f"   -> {detail}" if (detail and not ok) else ""), flush=True)
    return bool(ok)


def free_ports(n):
    socks, ports = [], []
    for _ in range(n):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        socks.append(s)
        ports.append(s.getsockname()[1])
    for s in socks:
        s.close()
    return ports


# ------------------------------------------------------------------ 가짜 사진 만들기
def make_image(path, seed, size=(320, 240), exif_date=None, fmt=None):
    im = Image.new("RGB", size, ((seed * 37) % 200 + 20, (seed * 91) % 200 + 20, (seed * 53) % 200 + 20))
    d = ImageDraw.Draw(im)
    for k in range(7):
        x0 = (seed * 47 + k * 61) % (size[0] - 90)
        y0 = (seed * 29 + k * 43) % (size[1] - 90)
        w, h = 30 + (k * 13 + seed * 7) % 50, 30 + (k * 17 + seed * 11) % 50
        d.rectangle([x0, y0, x0 + w, y0 + h], fill=((seed * 17 + k * 40) % 255, (seed * 71 + k * 25) % 255, (seed * 13 + k * 90) % 255))
    kw = {}
    if exif_date:
        ex = Image.Exif()
        ex[306] = exif_date
        kw["exif"] = ex
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, fmt, **kw)
    return im


def write_json(path, ts, title=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"title": title or path.name[:-5], "photoTakenTime": {
        "timestamp": str(ts), "formatted": "test"}}), encoding="utf-8")


def build_tree(root):
    T = root
    a = make_image(T / "최근년도별/2023/IMG_0001.jpg", 1)
    write_json(T / "최근년도별/2023/IMG_0001.jpg.supplemental-metadata.json", 1685577600)      # 2023-06-01 (폴더 연도 2023 과 같음)
    make_image(T / "최근년도별/2023/PXL_20200315_101112.jpg", 2)                                  # 파일명 날짜
    make_image(T / "최근년도별/2023/IMG_0005.jpg", 5, exif_date="2019:07:08 09:10:11")           # EXIF 날짜
    (T / "NEW/2023").mkdir(parents=True, exist_ok=True)
    shutil.copy(T / "최근년도별/2023/IMG_0001.jpg", T / "NEW/2023/IMG_0001.jpg")                  # 완전 동일 복사본
    make_image(T / "NEW/2022/IMG_0002.jpg", 3)
    write_json(T / "NEW/2022/IMG_0002.jpg.supplemental-metadata.json", 1577836800)               # 2020-01-01
    (T / "OLD/2023").mkdir(parents=True, exist_ok=True)
    a.resize((160, 120)).save(T / "OLD/2023/IMG_0001_small.jpg")                                  # 비슷한 사진(축소본)
    make_image(T / "OLD/2022/IMG_0003.png", 4, fmt="PNG")
    shutil.copy(T / "OLD/2022/IMG_0003.png", T / "NEW/2022/IMG_0003.png")
    make_image(T / "Google 포토/Photos from 2021/IMG_0004.jpg", 6)
    (T / "Google 포토/Photos from 2021/clip.mp4").write_bytes(b"\x00" * 2048)
    (T / "Google 포토/metadata.json").write_text("{}", encoding="utf-8")


# ------------------------------------------------------------------ 프로그램 실행/호출
class App:
    def __init__(self, src_dir, tmp, tree_root):
        self.dir = tmp / "app"
        self.tmp = tmp
        self.root = tree_root
        self.ports = free_ports(5)
        ig = shutil.ignore_patterns("__pycache__", "takeout_*.json", "takeout_*.jsonl", "takeout_*.csv", "self_test.py")
        shutil.copytree(src_dir, self.dir, ignore=ig)
        (self.dir / "takeout_settings.json").write_text(json.dumps({
            "root": str(tree_root), "order": ORDER,
            "options": {"port": self.ports[0], "engine_port_dupe": self.ports[1], "engine_port_json": self.ports[2],
                        "engine_port_viewer": self.ports[3], "engine_port_iphone": self.ports[4],
                        "auto_open": False, "auto_scan": False, "dup_scan_limit": 0}}), encoding="utf-8")
        self.log = open(tmp / "menu.log", "w", encoding="utf-8")
        env = dict(os.environ)
        stubs = tmp / "stubs"            # 뷰어의 선택 기능(AI·지역 이름)을 가짜 모듈로 점검하기 위한 폴더
        write_stubs(stubs)
        env["PYTHONPATH"] = str(stubs) + os.pathsep + env.get("PYTHONPATH", "")
        self.proc = subprocess.Popen([sys.executable, "takeout_manager.py"], cwd=str(self.dir),
                                     stdout=self.log, stderr=subprocess.STDOUT, env=env)

    def url(self, path, port=None):
        return f"http://127.0.0.1:{port or self.ports[0]}{path}"

    def get(self, path, port=None, raw=False, timeout=30):
        try:
            with _OPEN.open(self.url(path, port), timeout=timeout) as r:
                data = r.read()
                return r.status, (data if raw else json.loads(data.decode("utf-8"))), dict(r.headers)
        except urllib.error.HTTPError as e:
            data = e.read()
            return e.code, data, dict(e.headers)

    def post(self, path, body=None, timeout=60):
        req = urllib.request.Request(self.url(path), data=json.dumps(body or {}).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with _OPEN.open(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return {"http_error": e.code}

    def wait_ready(self, timeout=40):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                st, j, _ = self.get("/api/jobs", timeout=3)
                if st == 200 and all(v["up"] for v in j["engines"].values()):
                    return True
            except Exception:
                pass
            if self.proc.poll() is not None:
                return False
            time.sleep(0.3)
        return False

    def job(self, channel):
        return self.get("/api/jobs")[1][channel]

    def run_job(self, channel, trigger, timeout=120):
        """trigger() 를 부른 뒤 해당 작업이 끝날 때까지 기다리고 (작업 정보, trigger 반환값) 을 돌려준다"""
        before = (self.job(channel) or {}).get("seq", 0)
        res = trigger()
        t0 = time.time()
        while time.time() - t0 < timeout:
            j = self.job(channel) or {}
            if j.get("seq", 0) > before and not j.get("running"):
                return j, res
            time.sleep(0.15)
        return {"error": "시간 초과"}, res

    def engine_pids(self):
        pids = []
        for p in self.ports[1:]:
            try:
                pids.append(self.get("/api/ping", port=p, timeout=2)[1]["pid"])
            except Exception:
                pass
        return pids

    def close(self):
        for pid in self.engine_pids():
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception:
                pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=8)
        except Exception:
            self.proc.kill()
        self.log.close()


def members(groups):
    """그룹 목록을 (종류, 정렬된 파일 상대경로들) 로 단순화 — 실행마다 달라지는 값은 뺌"""
    out = []
    for g in groups:
        out.append((g["kind"], sorted(Path(m["path"]).name + "@" + Path(m["dir"]).parent.name + "/" + Path(m["dir"]).name for m in g["members"])))
    return sorted(out)


# ------------------------------------------------------------------ 뷰어 점검
def write_stubs(d):
    """진짜 fastembed / reverse_geocoder 대신 쓰는 아주 단순한 가짜 모듈 (점검 전용, 내 PC 에 설치되지 않음)"""
    (d / "fastembed").mkdir(parents=True, exist_ok=True)
    (d / "fastembed" / "__init__.py").write_text(
        "import numpy as np\nfrom PIL import Image\n"
        "class ImageEmbedding:\n    def __init__(self, name, cache_dir=None): pass\n"
        "    def embed(self, paths):\n        for p in paths:\n"
        "            r, g, b = Image.open(p).convert('RGB').resize((1, 1)).getpixel((0, 0))\n"
        "            v = np.zeros(512, dtype='float32'); v[0], v[1], v[2], v[3] = r, g, b, 1\n            yield v\n"
        "class TextEmbedding:\n    def __init__(self, name, cache_dir=None): pass\n"
        "    def embed(self, texts):\n        for t in texts:\n            v = np.zeros(512, dtype='float32')\n"
        "            if 'flowers' in t: v[0] = 1\n            elif 'sea or a beach' in t: v[2] = 1\n"
        "            elif 'ordinary' in t: v[20] = 1\n            else: v[10 + (sum(map(ord, t)) % 8)] = 1\n            yield v\n", encoding="utf-8")
    (d / "cv2.py").write_text(
        "import numpy as np\n"
        "class FaceDetectorYN:\n    @staticmethod\n    def create(model, cfg, size, st=0.9, nms=0.3, top_k=5000): return FaceDetectorYN()\n"
        "    def setInputSize(self, s): pass\n"
        "    def detect(self, img):\n        h, w = img.shape[:2]\n        row = np.zeros((1, 15), dtype='float32')\n"
        "        row[0, :4] = [w * .25, h * .25, w * .5, h * .5]; row[0, 14] = .99\n        return 1, row\n"
        "class FaceRecognizerSF:\n    @staticmethod\n    def create(model, cfg): return FaceRecognizerSF()\n"
        "    def alignCrop(self, img, row): return img\n"
        "    def feature(self, a):\n        m = a.reshape(-1, 3).mean(axis=0)\n        q = (m // 32).astype(int)\n"
        "        v = np.zeros((1, 512), dtype='float32'); v[0, (q[0] * 8 + q[1]) * 8 + q[2]] = 1\n        return v\n", encoding="utf-8")
    (d / "reverse_geocoder.py").write_text(
        "def search(pts, mode=2):\n    return [dict(lat=a, lon=b, name='Haeundae-gu', admin1='Busan', admin2='', cc='KR') for a, b in pts]\n",
        encoding="utf-8")


def make_gps_image(path, seed, date, lat, lon):
    im = make_image(path, seed)
    ex = Image.Exif()
    ex[306] = date
    g = ex.get_ifd(0x8825)
    g[1], g[2], g[3], g[4] = "N", (float(int(lat)), float(int((lat % 1) * 60)), 0.0), "E", (float(int(lon)), float(int((lon % 1) * 60)), 0.0)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, exif=ex)


def solid(path, rgb):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (200, 150), rgb).save(path)


def vget(app, path, rng=None, port=None):
    """뷰어 엔진에 직접 요청 (썸네일·원본은 화면이 메뉴를 거치지 않고 여기서 바로 받음)"""
    req = urllib.request.Request(app.url(path, port or app.ports[3]), headers={"Range": rng} if rng else {})
    try:
        with _OPEN.open(req, timeout=30) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def viewer_checks(app, root, tmp):
    from urllib.parse import quote
    print("\n[12] 사진뷰어")
    V = root / "Google 포토" / "뷰어시험"
    # 날짜: json / EXIF / 파일명 / 수정일 — 위치: json / EXIF GPS — 사람·즐겨찾기·제목
    make_image(V / "A_json.jpg", 11)
    (V / "A_json.jpg.supplemental-metadata.json").write_text(json.dumps({
        "title": "A_json.jpg", "description": "바닷가 산책", "photoTakenTime": {"timestamp": "1500000000"},
        "geoData": {"latitude": 35.1587, "longitude": 129.1604, "altitude": 3.0}, "favorited": True,
        "people": [{"name": "홍길동"}, {"name": "김영희"}]}), encoding="utf-8")
    make_gps_image(V / "B_exif.jpg", 12, "2018:03:04 05:06:07", 37.5, 127.0)
    make_image(V / "IMG_20190102_030405.jpg", 13)
    make_image(V / "D_none.jpg", 14)
    make_image(V / "E_100%_x.jpg", 15)
    (V / "E_100%_x.jpg.json").write_text(json.dumps({"photoTakenTime": {"timestamp": "1500086400"},
        "people": [{"name": "홍길동"}], "geoData": {"latitude": 0.0, "longitude": 0.0}}), encoding="utf-8")
    solid(V / "red.png", (255, 0, 0))
    solid(V / "blue.png", (0, 0, 255))
    (V / "x.heic").write_bytes(b"\x00" * 64)
    has_ff = bool(shutil.which("ffmpeg"))
    mp4 = V / "clip.mp4"
    if has_ff:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10", "-t", "2",
                        "-pix_fmt", "yuv420p", str(mp4)], capture_output=True, timeout=60)
    if not mp4.is_file():
        mp4.write_bytes(b"\x00" * 4096)
    (V / "memo.txt").write_text("not media", encoding="utf-8")
    want = 9    # A, B, IMG_2019, D, E, red, blue, heic, mp4 (앞 단계에서 남은 다른 사진은 폴더 조건으로 제외)
    f = "folder=" + quote("Google 포토/뷰어시험")

    st, s0, _ = app.get("/api/v/status")
    check("뷰어 엔진이 메뉴를 거쳐 응답함", st == 200 and "caps" in s0, str(s0)[:200])
    check("선택 기능 감지(가짜 모듈): AI·지역 이름 사용 가능", s0.get("caps", {}).get("ai") and s0.get("caps", {}).get("geocode"), str(s0.get("caps")))
    j, r = app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=120)
    check("색인 완료(오류 없음)", not j.get("error") and r.get("ok"), str(j)[:300])
    check("색인 직후 지역 이름이 자동으로 붙음 (가짜 모듈)", "지역 이름 2곳" in j.get("msg", ""), j.get("msg", ""))
    st, a, _ = app.get("/api/v/photos?" + f + "&limit=50")
    names = {i["name"]: i for i in a["items"]}
    check("색인: 사진·동영상만 들어가고 json·txt 는 제외", a["total"] == want and "memo.txt" not in names and not any(n.endswith(".json") for n in names), f"{a['total']} {sorted(names)}")
    day = lambda n: names[n]["ymd"]
    check("날짜 우선순위: json > EXIF > 파일명 > 수정일",
          names["A_json.jpg"]["dsrc"] == "json" and day("A_json.jpg") == 20170714 and names["B_exif.jpg"]["dsrc"] == "exif" and day("B_exif.jpg") == 20180304
          and names["IMG_20190102_030405.jpg"]["dsrc"] == "파일명" and day("IMG_20190102_030405.jpg") == 20190102 and names["D_none.jpg"]["dsrc"] == "mtime",
          str({k: (v["dsrc"], v["ymd"]) for k, v in names.items()}))
    check("위치: json 위치 > EXIF GPS, 위도·경도 0,0 은 '위치 없음'",
          names["A_json.jpg"]["lat"] and abs(names["A_json.jpg"]["lat"] - 35.1587) < 1e-6 and names["B_exif.jpg"]["lat"] and abs(names["B_exif.jpg"]["lat"] - 37.5) < 0.01
          and names["E_100%_x.jpg"]["lat"] is None, str({k: v["lat"] for k, v in names.items()}))
    check("즐겨찾기가 json 에서 들어옴", names["A_json.jpg"]["fav"] == 1 and names["B_exif.jpg"]["fav"] == 0)
    check("깨진/미지원 파일(HEIC 가짜)도 색인이 멈추지 않음", "x.heic" in names and names["clip.mp4"]["kind"] == "video")

    st, ys, _ = app.get("/api/v/years?" + f)
    check("년·월 집계", {y["y"] for y in ys} >= {2017, 2018, 2019} and next(y for y in ys if y["y"] == 2017)["months"][0]["m"] == 7, str(ys)[:200])
    st, dd, _ = app.get("/api/v/photos?" + f + "&y=2017&m=7&d=14")
    check("날짜(년·월·일) 조건으로 찾기", dd["total"] == 1 and dd["items"][0]["name"] == "A_json.jpg", str(dd)[:200])
    st, pp, _ = app.get("/api/v/people")
    hong = next((p for p in pp if p["person"] == "홍길동"), None)
    check("사람 목록과 사진 수", hong and hong["n"] == 2 and any(p["person"] == "김영희" and p["n"] == 1 for p in pp), str(pp))
    st, ph, _ = app.get("/api/v/photos?person=" + quote("홍길동"))
    check("사람 조건으로 찾기", ph["total"] == 2, str(ph["total"]))

    st, mp, _ = app.get("/api/v/map?zoom=3&" + f)
    check("지도: 위치 있는 사진이 묶음으로 나옴 (2장)", mp["total"] == 2 and 1 <= len(mp["clusters"]) <= 2, str(mp))
    st, mp, _ = app.get("/api/v/map?zoom=3&bbox=34,128,36,130&" + f)
    check("지도: 보이는 범위(bbox)만 걸러냄", mp["total"] == 1, str(mp))
    st, mp, _ = app.get("/api/v/photos?bbox=34,128,36,130&" + f)
    check("지도 범위 안 사진 목록", mp["total"] == 1 and mp["items"][0]["name"] == "A_json.jpg")

    for q, n in (("바닷가", 1), ("홍길동", 2), ("뷰어시험", want), ("100%", 1), ("홍길동 김영희", 1), ("없는말", 0), ("%", 1)):
        st, r, _ = app.get("/api/v/photos?q=" + quote(q))
        check(f"검색 '{q}' → {n}장 (%·_ 는 글자 그대로)", r["total"] == n, str(r["total"]))
    st, fo, _ = app.get("/api/v/folders")
    check("폴더 목록", any(x["folder"] == "Google 포토/뷰어시험" and x["n"] == want for x in fo), str(fo)[:200])
    st, fo, _ = app.get("/api/v/photos?folder=" + quote("Google 포토"))
    check("폴더 조건은 하위 폴더까지 포함", fo["total"] >= want)
    st, bad, _ = app.get("/api/v/photos?folder=" + quote("Google 포"))
    check("폴더 조건은 이름 일부로 오인하지 않음", bad["total"] == 0, str(bad["total"]))
    st, ng, _ = app.get("/api/v/photos?nodate=1&" + f)
    check("점검: 날짜 불확실 사진 찾기(파일명·수정일 추정)", ng["total"] >= 2, str(ng["total"]))

    pid = names["A_json.jpg"]["id"]
    st, tb, hd = vget(app, f"/vthumb?id={pid}&s=240")
    check("썸네일(JPEG)을 받음", st == 200 and tb[:2] == b"\xff\xd8" and hd.get("Content-Type", "").startswith("image/jpeg"), str(st))
    check("썸네일이 보관함 폴더에 저장됨", any((app.dir / "takeout_viewer_cache").rglob("*.jpg")))
    st, tb2, _ = vget(app, f"/vthumb?id={pid}&s=240")
    check("같은 썸네일을 다시 받아도 동일", st == 200 and tb2 == tb)
    st, raw, _ = vget(app, f"/vraw?id={pid}")
    check("원본을 받음", st == 200 and raw == (V / "A_json.jpg").read_bytes())
    st, _, _ = vget(app, "/vthumb?id=99999999")
    check("없는 사진 번호는 404", st == 404, str(st))
    st, _, _ = vget(app, "/vraw?id=abc")
    check("잘못된 번호도 오류 없이 404", st == 404, str(st))
    st, _, _ = vget(app, f"/vthumb?id={names['x.heic']['id']}")
    check("미리보기가 안 되는 파일은 404 (뷰어는 아이콘으로 표시)", st == 404, str(st))
    vid = names["clip.mp4"]["id"]
    size = (V / "clip.mp4").stat().st_size
    st, part, hd = vget(app, f"/vraw?id={vid}", "bytes=0-99")
    check("동영상 Range 요청 → 206 과 정확한 범위", st == 206 and len(part) == 100 and hd.get("Content-Range") == f"bytes 0-99/{size}", f"{st} {hd.get('Content-Range')}")
    st, part, hd = vget(app, f"/vraw?id={vid}", "bytes=-50")
    check("동영상 끝에서 N바이트 요청", st == 206 and len(part) == 50, str(st))
    st, _, _ = vget(app, f"/vraw?id={vid}", f"bytes={size + 10}-")
    check("범위를 벗어난 요청은 416", st == 416, str(st))
    if has_ff:
        st, tb, _ = vget(app, f"/vthumb?id={vid}&s=240")
        check("동영상 첫 장면 미리보기(ffmpeg)", st == 200 and tb[:2] == b"\xff\xd8", str(st))
    r = app.post("/api/v/reveal", {"id": 99999999})
    check("탐색기 열기: 없는 파일은 오류로 응답", r.get("ok") is False)

    # 즐겨찾기 토글 → 다시 색인해도 유지
    r = app.post("/api/v/fav", {"id": names["B_exif.jpg"]["id"], "on": True})
    check("즐겨찾기 켜기", r.get("ok") and r.get("fav") == 1)
    app.post("/api/v/fav", {"id": pid, "on": False})
    st, fv, _ = app.get("/api/v/photos?fav=1&" + f)
    check("즐겨찾기 목록이 바뀐 대로", [i["name"] for i in fv["items"]] == ["B_exif.jpg"], str(fv)[:200])
    # 증분 색인
    j, _ = app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=60)
    check("바뀐 게 없으면 다시 읽지 않음", "새로 0" in j.get("msg", "") and "갱신 0" in j.get("msg", ""), j.get("msg", ""))
    st, fv, _ = app.get("/api/v/photos?fav=1&" + f)
    check("다시 색인해도 즐겨찾기 선택이 유지됨 (json 값을 덮어쓰지 않음)", [i["name"] for i in fv["items"]] == ["B_exif.jpg"], str(fv)[:200])
    make_image(V / "new_one.jpg", 77)
    (V / "D_none.jpg").unlink()
    j, _ = app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=60)
    check("파일이 늘고 줄면 그만큼만 반영(새로 1 · 없어진 1)", "새로 1" in j.get("msg", "") and "없어진 파일 1" in j.get("msg", ""), j.get("msg", ""))
    st, a2, _ = app.get("/api/v/photos?" + f)
    check("색인 총수 유지", a2["total"] == want, str(a2["total"]))

    # 장소
    st, pl, _ = app.get("/api/v/places")
    mine = [p for p in pl if p["n"] >= 1]
    check("장소 목록(약 5km 묶음)", len(mine) >= 2, str(pl)[:200])
    a_pk = next(p["pkey"] for p in pl if abs(p["lat"] - 35.1587) < 0.05)
    r = app.post("/api/v/place-name", {"key": a_pk, "name": "해운대 바닷가"})
    st, sr, _ = app.get("/api/v/photos?q=" + quote("해운대"))
    check("장소 이름을 직접 붙이면 그 이름으로 검색됨", r.get("ok") and sr["total"] >= 1 and any(i["name"] == "A_json.jpg" for i in sr["items"]), str(sr)[:200])
    r = app.post("/api/v/place-name", {"key": "x;DROP", "name": "z"})
    check("이상한 장소 번호는 거절", r.get("ok") is False)
    r = app.post("/api/v/geocode", {})
    check("지역 이름 자동 붙이기 실행(가짜 모듈)", r.get("ok"), str(r))
    time.sleep(1.5)
    st, pl, _ = app.get("/api/v/places")
    b_pk = next(p for p in pl if abs(p["lat"] - 37.5) < 0.05)
    check("자동 이름은 '시도(한글) + 도시' 형식", b_pk["name"] == "부산 Haeundae-gu" and b_pk["src"] == "auto", str([(p["name"], p["src"]) for p in pl]))
    check("직접 지은 이름은 자동 붙이기가 덮어쓰지 않음", next(p for p in pl if p["pkey"] == a_pk)["name"] == "해운대 바닷가")

    # 이 날의 사진
    st, od, _ = app.get("/api/v/onthisday?md=0714")
    check("'이 날의 사진' (7월 14일 → 2017년 1장 이상)", any(x["y"] == 2017 for x in od), str(od))

    # AI 키워드 (가짜 모델)
    r = app.post("/api/v/ai/start", {})
    check("AI 분석 시작", r.get("ok"), str(r))
    for _ in range(80):
        time.sleep(0.4)
        jj = app.job("viewer") or {}
        if not jj.get("running") and jj.get("kind") == "viewer-ai":
            break
    check("AI 분석 완료(오류 없음)", not jj.get("error") and "완료" in jj.get("msg", ""), str(jj)[:300])
    st, tg, _ = app.get("/api/v/photos?tag=" + quote("꽃"))
    st, tg2, _ = app.get("/api/v/photos?tag=" + quote("바다"))
    flowers, sea = [i["name"] for i in tg["items"]], [i["name"] for i in tg2["items"]]
    check("AI 키워드: 빨간 사진=꽃, 파란 사진=바다 (서로 바뀌지 않음)", "red.png" in flowers and "blue.png" in sea and "red.png" not in sea and "blue.png" not in flowers, f"{flowers} {sea}")
    st, ts, _ = app.get("/api/v/photos?q=" + quote("꽃"))
    check("검색창에 키워드를 쳐도 찾아짐", any(i["name"] == "red.png" for i in ts["items"]))
    st, ai, _ = app.get("/api/v/ai/search?q=" + quote("꽃"))
    check("AI 글 검색: 가장 비슷한 사진이 맨 앞", ai["items"] and ai["items"][0]["name"] == "red.png", str(ai)[:200])
    st, st2, _ = app.get("/api/v/status")
    check("상태에 AI 분석 수가 반영됨(HEIC·동영상 제외)", st2["embedded"] >= 2 and st2["tagged"] >= 2, str({k: st2[k] for k in ("embedded", "tagged")}))
    j, _ = app.run_job("viewer", lambda: app.post("/api/v/ai/retag", {}), timeout=30)
    check("키워드 다시 붙이기(사진을 다시 읽지 않음)", not j.get("error") and "태그" in j.get("msg", ""), str(j)[:200])
    # 키워드 추가/삭제
    st, ks, _ = app.get("/api/v/ai/keywords")
    kn = {k["name"] for k in ks}
    check("기본 키워드에 놀이공원·여권·꽃밭이 들어 있음", {"놀이공원", "여권", "꽃밭", "카페", "바다"} <= kn, str(len(kn)))
    r = app.post("/api/v/ai/keyword-add", {"name": "테마파크", "prompt": "한글만"})
    check("영어가 아닌 설명문은 거절", r.get("ok") is False)
    r = app.post("/api/v/ai/keyword-add", {"name": "테마파크", "prompt": "a photo of a theme park"})
    st, ks, _ = app.get("/api/v/ai/keywords")
    check("내 키워드 추가", r.get("ok") and any(k["name"] == "테마파크" and k["custom"] for k in ks))
    r = app.post("/api/v/ai/keyword-del", {"name": "테마파크"})
    st, ks, _ = app.get("/api/v/ai/keywords")
    check("내 키워드 삭제", r.get("ok") and not any(k["name"] == "테마파크" for k in ks))

    # ---- 얼굴 분류 (가짜 cv2: 사진 평균 색이 같으면 같은 얼굴)
    for i in (1, 2, 3):
        solid(V / f"face_red{i}.png", (255, 0, 0))
    for i in (1, 2):
        solid(V / f"face_blue{i}.png", (0, 0, 255))
    solid(V / "face_green1.png", (0, 255, 0))
    (app.dir / "takeout_viewer_models").mkdir(exist_ok=True)       # 모델 내려받기는 건너뛰도록 가짜 파일을 미리 둠
    (app.dir / "takeout_viewer_models" / "face_detection_yunet_2023mar.onnx").write_bytes(b"0" * 60_000)
    (app.dir / "takeout_viewer_models" / "face_recognition_sface_2021dec.onnx").write_bytes(b"0" * 5_100_000)
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=90)
    st, s1, _ = app.get("/api/v/status")
    check("얼굴 분류 사용 가능 감지(가짜 cv2)", s1.get("caps", {}).get("faces"), str(s1.get("caps")))
    j, r = app.run_job("viewer", lambda: app.post("/api/v/face/start", {}), timeout=180)
    check("얼굴 분류 완료(오류 없음)", not j.get("error") and "완료" in j.get("msg", ""), str(j)[:300])
    st, fc, _ = app.get("/api/v/face/clusters?min=1")
    def cluster_with(names):
        for cl in fc["clusters"]:
            st, fl, _ = app.get(f"/api/v/face/faces?cid={cl['cid']}&limit=300")
            got = {i["name"] for i in fl["items"]}
            if names & got:
                return cl, fl, got
        return None, None, set()
    cl_red, fl_red, got = cluster_with({"face_red1.png"})
    check("같은 얼굴 3장이 한 묶음으로 모임", cl_red and {"face_red1.png", "face_red2.png", "face_red3.png"} <= got and not any("blue" in n or "green" in n for n in got), str(got))
    cl_blue, fl_blue, got_b = cluster_with({"face_blue1.png"})
    check("다른 얼굴은 다른 묶음", cl_blue and cl_blue["cid"] != cl_red["cid"] and {"face_blue1.png", "face_blue2.png"} <= got_b)
    st, fc2, _ = app.get("/api/v/face/clusters?min=2")
    check("얼굴 1개짜리 묶음은 기본 목록에서 숨김(개수만 알려줌)", fc2["small"] >= 1 and all(x["n"] >= 2 for x in fc2["clusters"]), str(fc2.get("small")))
    st, fimg, hd = vget(app, f"/vface?id={cl_red['face']}&s=160")
    check("얼굴 잘라낸 이미지(JPEG)", st == 200 and fimg[:2] == b"\xff\xd8", str(st))
    st, _, _ = vget(app, "/vface?id=99999999")
    check("없는 얼굴 번호는 404", st == 404)

    r = app.post("/api/v/face/name", {"cid": cl_red["cid"], "name": "빨강이"})
    st, pp2, _ = app.get("/api/v/people")
    pr = next((p for p in pp2 if p["person"] == "빨강이"), None)
    check("묶음에 이름을 붙이면 사람 목록에 나옴 (대표 얼굴 포함)", r.get("ok") and pr and pr["n"] >= 3 and pr["face"], str(pr))
    st, ph, _ = app.get("/api/v/photos?person=" + quote("빨강이"))
    check("그 이름으로 사진 찾기", {"face_red1.png", "face_red2.png", "face_red3.png"} <= {i["name"] for i in ph["items"]})
    st, sq, _ = app.get("/api/v/photos?q=" + quote("빨강이"))
    check("검색창에 이름을 쳐도 찾아짐", sq["total"] == ph["total"], f"{sq['total']} {ph['total']}")
    # 잘못 들어간 얼굴 빼기
    st, fl, _ = app.get(f"/api/v/face/faces?cid={cl_red['cid']}&limit=300")
    victim = next(i for i in fl["items"] if i["name"] == "face_red3.png")
    r = app.post("/api/v/face/remove", {"fid": victim["fid"]})
    st, ph2, _ = app.get("/api/v/photos?person=" + quote("빨강이"))
    check("얼굴 하나를 빼면 그 사진만 사람에서 빠짐", r.get("ok") and "face_red3.png" not in {i["name"] for i in ph2["items"]} and ph2["total"] == ph["total"] - 1)
    # 같은 이름이면 합쳐짐 + json 사람 이름과도 합쳐 보임
    r = app.post("/api/v/face/name", {"cid": cl_blue["cid"], "name": "빨강이"})
    st, ph3, _ = app.get("/api/v/photos?person=" + quote("빨강이"))
    check("이미 있는 이름을 쓰면 두 묶음이 하나로 합쳐짐", r.get("ok") and r.get("merged") == 1 and {"face_blue1.png", "face_red1.png"} <= {i["name"] for i in ph3["items"]}, str(r))
    st, gr, _ = app.get("/api/v/face/clusters?name=" + quote("빨강이"))
    check("같은 이름의 묶음은 하나", len(gr["clusters"]) == 1)
    r = app.post("/api/v/face/name", {"cid": gr["clusters"][0]["cid"], "name": "홍길동"})
    st, ph4, _ = app.get("/api/v/photos?person=" + quote("홍길동"))
    names4 = {i["name"] for i in ph4["items"]}
    check("구글 json 의 같은 이름과 한 사람으로 합쳐 보임", {"A_json.jpg", "E_100%_x.jpg", "face_red1.png", "face_blue1.png"} <= names4, str(names4))
    st, pp3, _ = app.get("/api/v/people")
    check("사람 목록에 홍길동이 한 줄만", sum(1 for p in pp3 if p["person"] == "홍길동") == 1)
    # 새 사진은 이어서 자동 배정
    solid(V / "face_red4.png", (255, 0, 0))
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=90)
    j, _ = app.run_job("viewer", lambda: app.post("/api/v/face/start", {}), timeout=120)
    st, ph5, _ = app.get("/api/v/photos?person=" + quote("홍길동"))
    check("새 사진은 이어서 분석되어 이름 붙은 사람에 자동으로 들어감", "face_red4.png" in {i["name"] for i in ph5["items"]}, j.get("msg", ""))
    check("이미 분석한 사진은 다시 읽지 않음", "사진 1장" in j.get("msg", ""), j.get("msg", ""))
    # 숨기기 / 전부 지우기
    st, fc3, _ = app.get("/api/v/face/clusters?min=1")
    if fc3["clusters"]:
        cid0 = fc3["clusters"][0]["cid"]
        app.post("/api/v/face/hide", {"cid": cid0, "hidden": True})
        st, fc4, _ = app.get("/api/v/face/clusters?min=1")
        check("묶음 숨기기", all(x["cid"] != cid0 for x in fc4["clusters"]))
    r = app.post("/api/v/face/reset", {})
    check("확인 없이는 전부 지우기 거절", r.get("ok") is False)
    r = app.post("/api/v/face/reset", {"confirm": "yes"})
    st, s2, _ = app.get("/api/v/status")
    check("얼굴 분류 전부 지우기 (json 사람은 그대로)", r.get("ok") and s2["faces"] == 0 and s2["people"] >= 2, str({k: s2[k] for k in ("faces", "people")}))

    r = app.post("/api/v/clear-cache", {})
    check("썸네일 보관함 비우기", r.get("ok") and r.get("removed", 0) >= 1, str(r))

    # ---- 색인별 마지막 실행 기록
    print("\n[12-1] 색인별 마지막 실행 기록")
    import re as _re2
    runs = app.get("/api/v/status")[1].get("runs", {})
    fmt = lambda r: bool(_re2.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$", str((r or {}).get("at", ""))))
    check("파일 색인: 마지막 실행 시각·걸린 시간·결과가 기록됨", fmt(runs.get("index")) and isinstance(runs["index"].get("sec"), int) and runs["index"].get("msg"), str(runs.get("index")))
    for key, label in (("geocode", "지역 이름"), ("ai", "AI 키워드 분석"), ("retag", "키워드 다시 붙이기"), ("face", "얼굴 분류")):
        check(f"{label}: 마지막 실행 시각이 기록됨", fmt(runs.get(key)) and not runs[key].get("err"), str(runs.get(key)))
    t_before = runs["index"]["at"]
    time.sleep(1.1)
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=90)
    runs2 = app.get("/api/v/status")[1].get("runs", {})
    check("다시 실행하면 마지막 실행 시각이 새로 바뀜", runs2["index"]["at"] > t_before, f"{t_before} → {runs2['index']['at']}")

    # ---- 삭제대기 연결: 뷰어에서 삭제 → 삭제 대기함 폴더 → 작업 기록 → 복원 → 색인 갱신
    print("\n[12-2] 뷰어에서 삭제 대기함으로 보내기")
    TD = root / "Google 포토" / "삭제시험"
    make_image(TD / "t1.jpg", 31)
    write_json(TD / "t1.jpg.supplemental-metadata.json", 1500000000)
    make_image(TD / "t2.jpg", 32)
    make_image(TD / "t3.jpg", 33)
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=90)
    ft = "folder=" + quote("Google 포토/삭제시험") + "&limit=50"
    names_now = lambda: {i["name"]: i for i in app.get("/api/v/photos?" + ft)[1]["items"]}
    ids = {n: i["id"] for n, i in names_now().items()}
    check("시험용 사진 3장이 색인됨", set(ids) == {"t1.jpg", "t2.jpg", "t3.jpg"}, str(ids))
    app.post("/api/v/fav", {"id": ids["t1.jpg"], "on": True})        # 별표는 복원 뒤에도 남아야 함
    for bad, label in (([], "빈 목록"), (["x"], "이상한 번호"), (list(range(1, 400)), "300장 초과")):
        r = app.post("/api/v/trash", {"ids": bad})
        check(f"삭제대기: {label}은 거절", r.get("ok") is False and r.get("error"), str(r))
    r = app.post("/api/v/trash", {"ids": [999999]})
    check("삭제대기: 색인에 없는 번호는 실패로 알려 줌", r.get("ok") is False and r.get("failed"), str(r))
    r = app.post("/api/v/trash", {"ids": [ids["t1.jpg"], ids["t2.jpg"]]})
    check("삭제 대기함으로 2장 보내기", r.get("ok") and sorted(r.get("ids", [])) == sorted([ids["t1.jpg"], ids["t2.jpg"]]), str(r))
    check("사진이 원래 폴더에서 빠지고 t3 는 그대로", not (TD / "t1.jpg").exists() and not (TD / "t2.jpg").exists() and (TD / "t3.jpg").exists())
    check("짝이 되는 json 도 함께 삭제 대기함으로", not (TD / "t1.jpg.supplemental-metadata.json").exists())
    check("뷰어 목록에서 바로 빠짐", set(names_now()) == {"t3.jpg"})
    log = app.get("/api/log")[1]
    mine = [e for e in log if e.get("label") == "사진 뷰어 삭제" and e["ok"] and e["action"].startswith("삭제(")]
    check("작업 기록에 '사진 뷰어 삭제'로 남음 (이미지 2 + json 1)", len(mine) == 3, str(len(mine)))
    check("삭제 대기함 폴더로 실제 이동(복원 가능한 경로가 기록됨)", all(Path(e["trash"]).exists() for e in mine), str([e["trash"] for e in mine][:2]))
    j, r = app.run_job("menu", lambda: app.post("/api/restore", {"ids": [e["id"] for e in mine]}))
    check("[작업기록·복원]에서 복원하면 파일이 돌아옴", not j.get("error") and (TD / "t1.jpg").exists() and (TD / "t2.jpg").exists()
          and (TD / "t1.jpg.supplemental-metadata.json").exists(), j.get("error") or str(r))
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=90)
    back = names_now()
    check("색인 갱신하면 복원한 사진이 다시 보임", set(back) == {"t1.jpg", "t2.jpg", "t3.jpg"}, str(sorted(back)))
    check("복원 뒤에도 즐겨찾기 별표가 유지됨", back.get("t1.jpg", {}).get("fav") == 1, str(back.get("t1.jpg")))
    os.remove(TD / "t3.jpg")                                           # 색인엔 있는데 파일은 이미 없는 경우
    r = app.post("/api/v/trash", {"ids": [back["t3.jpg"]["id"]]})
    check("이미 없는 파일은 오류 없이 색인에서만 정리", r.get("ok") and r.get("gone") == 1 and back["t3.jpg"]["id"] in r.get("ids", []), str(r))

    # ---- 화면 선택·일괄 삭제: ids 직접 / 조건(filter)+제외(exclude) / 복원
    print("\n[12-3] 일괄 삭제 (여러 장을 한 번에 삭제 대기함으로)")
    BD = root / "Google 포토" / "대량시험"
    BD.mkdir(parents=True, exist_ok=True)
    for i in range(250):
        Image.new("RGB", (16, 16), (i % 255, (i * 7) % 255, (i * 13) % 255)).save(BD / f"b{i:03d}.jpg")
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=120)
    BF = "Google 포토/대량시험"

    def bulk_ids():
        out, off = [], 0
        while True:
            page = app.get("/api/v/photos?folder=" + quote(BF) + f"&limit=100&offset={off}")[1]
            out += [i["id"] for i in page["items"]]
            off += 100
            if off >= page["total"]:
                return out, page["total"]

    all_ids, total = bulk_ids()
    check("시험용 사진 250장이 색인됨", total == 250 and len(all_ids) == 250, str(total))
    for body, label in (({}, "대상 없음"), ({"ids": []}, "빈 목록"), ({"ids": ["x"]}, "이상한 번호"),
                        ({"filter": {}}, "조건이 하나도 없음"), ({"filter": {"sort": "new"}}, "정렬만 있고 조건 없음"),
                        ({"filter": {"folder": BF}, "expect": 7}, "선택 장수와 조건 결과가 다름")):
        r = app.post("/api/v/trash-bulk", body)
        check(f"일괄 삭제: {label}은 거절", r.get("ok") is False and r.get("error"), str(r))
    r = app.post("/api/v/trash-bulk", {"filter": {"folder": BF}, "expect": 7})
    check("장수가 다르면 실제 장수(250장)를 알려 줌", "250" in r.get("error", ""), r.get("error", ""))
    check("거절된 요청은 파일을 건드리지 않음", len(list(BD.glob("*.jpg"))) == 250)
    # (1) ids 직접 지정
    five = all_ids[:5]
    j, r = app.run_job("viewer", lambda: app.post("/api/v/trash-bulk", {"ids": five}), timeout=60)
    check("ids 5장 일괄 삭제 완료", r.get("ok") and r.get("count") == 5 and not j.get("error") and "삭제 대기함으로 5장" in j.get("msg", ""), f"{r} {j.get('msg')}")
    check("파일이 실제로 삭제 대기함으로 이동", len(list(BD.glob("*.jpg"))) == 245)
    # (2) 조건 + 제외: 245장 중 3장을 빼고 242장 (묶음 100장 단위로 3번에 나눠 처리)
    rest, _ = bulk_ids()
    keep3 = rest[:3]
    j, r = app.run_job("viewer", lambda: app.post("/api/v/trash-bulk", {"filter": {"folder": BF, "sort": "old"}, "exclude": keep3, "expect": 242}), timeout=120)
    check("조건+제외 242장 일괄 삭제 완료 (묶음 3번)", r.get("ok") and r.get("count") == 242 and not j.get("error") and "삭제 대기함으로 242장" in j.get("msg", ""), f"{r} {j.get('msg')}")
    left, lt = bulk_ids()
    check("제외한 3장만 폴더에 남음 (색인·파일 모두)", sorted(left) == sorted(keep3) and lt == 3 and len(list(BD.glob("*.jpg"))) == 3, f"{lt} {len(list(BD.glob('*.jpg')))}")
    log = app.get("/api/log")[1]
    mine = [e for e in log if e.get("label") == "사진 뷰어 삭제" and e["ok"] and e["action"].startswith("삭제(") and "/대량시험/" in e["src"].replace("\\", "/")]
    check("작업 기록에 247건(5 + 242)이 '사진 뷰어 삭제'로 남음", len(mine) == 247, str(len(mine)))
    j, r = app.run_job("menu", lambda: app.post("/api/restore", {"ids": [e["id"] for e in mine]}), timeout=120)
    check("[작업기록·복원]에서 247장 복원 → 폴더에 250장", not j.get("error") and len(list(BD.glob("*.jpg"))) == 250, j.get("error") or str(len(list(BD.glob("*.jpg")))))
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=120)
    check("색인 갱신하면 250장이 다시 보임", bulk_ids()[1] == 250)


def safety_checks(app, root, tmp):
    from urllib.parse import quote
    print("\n[13] 안전장치 (원위치 장부 · 기록 복구 · 자동 백업)")
    V = root / "Google 포토" / "뷰어시험"
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=90)
    victim = V / "safety_victim.jpg"
    make_image(victim, 91)
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=90)
    st, ph, _ = app.get("/api/v/photos?q=" + quote("safety_victim"))
    check("시험용 사진이 색인됨", ph["total"] == 1, str(ph["total"]))
    r = app.post("/api/v/trash", {"ids": [ph["items"][0]["id"]]})
    check("뷰어에서 삭제 대기함으로 보냄", r.get("ok") and not victim.exists(), str(r))
    st, t, _ = app.get("/api/trash")
    troot = Path(t["path"])
    jr = troot / "_origins.jsonl"
    lines = [json.loads(x) for x in jr.read_text(encoding="utf-8").splitlines() if x.strip()] if jr.is_file() else []
    mine = [d for d in lines if d["src"].endswith("safety_victim.jpg")]
    check("삭제 대기함 폴더에 원위치 장부가 남음 (원래 경로 + 삭제대기 위치)", len(mine) == 1 and Path(mine[0]["trash"]).is_file() and mine[0]["src"] == str(victim), str(lines[-2:]))
    n_files = sum(1 for p in troot.rglob("*") if p.is_file() and p.name != "_origins.jsonl")
    check("삭제대기 파일 수에 장부 파일은 세지 않음", t["count"] == n_files, f"{t['count']} {n_files}")
    check("기록이 있을 땐 경고가 없고, 장부와 기록이 어긋난 것도 없음", not t["log_empty"] and t["recoverable"] == 0, str({k: t[k] for k in ("log_empty", "recoverable", "unknown")}))
    # 기록 파일을 잃은 상황
    logf = app.dir / "takeout_action_log.jsonl"
    saved = logf.read_bytes()
    logf.unlink()
    st, t2, _ = app.get("/api/trash")
    check("작업 기록이 사라지면 화면에 알림 정보가 나옴 (기록 비었는데 삭제 대기함에 파일 있음)", t2["log_empty"] and t2["count"] > 0 and t2["base"] == str(app.dir), str({k: t2[k] for k in ("log_empty", "count", "base")}))
    check("장부로 되살릴 수 있는 파일을 찾아 알려 줌", t2["recoverable"] >= 1, str(t2["recoverable"]))
    j, r = app.run_job("menu", lambda: app.post("/api/trash/rebuild", {}), timeout=60)
    check("기록 복구 완료(오류 없음)", not j.get("error") and "복구했습니다" in j.get("msg", ""), str(j)[:200])
    st, lg, _ = app.get("/api/log")
    ent = next((e for e in lg if e["src"].endswith("safety_victim.jpg")), None)
    check("복구된 기록에 원래 경로와 삭제대기 위치가 들어 있음", ent and ent["action"].startswith("삭제(") and ent["ok"] and ent["trash"] == mine[0]["trash"], str(ent)[:200])
    st, t3, _ = app.get("/api/trash")
    check("복구 후에는 경고가 사라지고 더 복구할 것이 없음", not t3["log_empty"] and t3["recoverable"] == 0, str(t3))
    app.run_job("menu", lambda: app.post("/api/restore", {"ids": [ent["id"]]}), timeout=60)
    check("복구한 기록으로 파일이 원래 위치에 되살아남", victim.is_file() and victim.stat().st_size > 0)
    # 영구 삭제(비우기) 직전 자동 백업
    j, _ = app.run_job("menu", lambda: app.post("/api/purge", {}), timeout=90)
    st, tp, _ = app.get("/api/trash")
    check("삭제대기 비우기 실행 (임시 폴더)", not j.get("error") and tp["count"] == 0, str(j)[:200])
    # 자동 백업
    st, b0, _ = app.get("/api/backup")
    check("프로그램을 켤 때 자동 백업이 만들어졌고 '비우기 전' 백업도 있음", len(b0["items"]) >= 1 and any("비우기전" in x["why"] for x in b0["items"]), str([x["why"] for x in b0["items"]]))
    r = app.post("/api/backup/now", {})
    bk = Path(r.get("path", ""))
    check("지금 백업: 기록·설정 파일이 복사됨", r.get("ok") and (bk / "takeout_action_log.jsonl").is_file() and (bk / "takeout_settings.json").is_file(), str(r))
    check("백업한 기록이 현재 기록과 같음", (bk / "takeout_action_log.jsonl").read_bytes() == logf.read_bytes())
    check("뷰어 색인 DB 도 백업에 들어감 (사람 이름·즐겨찾기 보호)", (bk / "takeout_viewer.db").is_file() and (bk / "takeout_viewer.db").stat().st_size > 0)
    app.post("/api/options", {"values": {"backup_keep": 5}})
    for _ in range(8):
        app.post("/api/backup/now", {})
    st, b1, _ = app.get("/api/backup")
    protected = [x for x in b1["items"] if "비우기전" in x["why"]]
    check("보관 개수를 넘으면 오래된 백업부터 지움 ('비우기 전' 백업은 30일 보호)", len(b1["items"]) <= 5 + len(protected) and len(protected) >= 1, f"{len(b1['items'])} {len(protected)}")
    check("가장 최근 백업은 남아 있음", (Path(b1["dir"]) / b1["items"][0]["name"] / "takeout_action_log.jsonl").is_file())


def trash_review_checks(app, root, tmp):
    from urllib.parse import quote
    print("\n[14] 삭제 대기함 검토 · 복원 · 조건별 비우기")
    V = root / "Google 포토" / "뷰어시험"
    make_image(V / "tr_keep.jpg", 101)
    shutil.copy2(V / "tr_keep.jpg", V / "tr_dupcopy.jpg")              # 폴더에 똑같은 파일(tr_keep)이 남는 중복본
    make_image(V / "tr_unique.jpg", 102)                                # 폴더에 같은 파일이 없는 사진 + json
    (V / "tr_unique.jpg.supplemental-metadata.json").write_text(json.dumps({"title": "tr_unique.jpg", "photoTakenTime": {"timestamp": "1500000000"}}), encoding="utf-8")
    make_image(V / "tr_conflict.jpg", 103)
    make_image(V / "tr_twin1.jpg", 121)
    shutil.copy2(V / "tr_twin1.jpg", V / "tr_twin2.jpg")              # 같은 파일 두 장을 모두 지움 → 폴더에는 하나도 안 남음
    make_image(V / "tr_samename.jpg", 122)
    app.run_job("viewer", lambda: app.post("/api/v/index", {}), timeout=90)
    vid = {}
    for n in ("tr_dupcopy.jpg", "tr_unique.jpg", "tr_conflict.jpg", "tr_twin1.jpg", "tr_twin2.jpg", "tr_samename.jpg"):
        st, ph, _ = app.get("/api/v/photos?q=" + quote(n))
        vid[n] = ph["items"][0]["id"]
    r = app.post("/api/v/trash", {"ids": list(vid.values())})
    check("뷰어에서 6장을 삭제 대기함으로 보냄 (json 도 함께)", r.get("ok") and len(r.get("ids", [])) == 6, str(r)[:200])
    make_image(V / "tr_samename.jpg", 998)                              # 같은 이름의 '다른 파일'이 원래 자리에 생김
    gone_dir = root / "사라진폴더"
    st, t, _ = app.get("/api/trash")
    troot = Path(t["path"])
    # 원위치 기록이 전혀 없는 파일들 (예전 버전에서 지워진 것 흉내)
    make_image(troot / "aaaa000001" / "tr_mystery.jpg", 104)
    (troot / "aaaa000002").mkdir(parents=True, exist_ok=True)
    (troot / "aaaa000002" / "tr_mystery.jpg.json").write_text('{"title": "tr_mystery.jpg", "note": "only in trash"}', encoding="utf-8")
    (troot / "aaaa000004").mkdir(parents=True, exist_ok=True)
    shutil.copy2(V / "tr_keep.jpg", troot / "aaaa000004" / "tr_keepcopy.jpg")
    make_image(troot / "aaaa000009" / "tr_nofolder.jpg", 125)
    with open(troot / "_origins.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(id="aaaa000009", src=str(gone_dir / "tr_nofolder.jpg"), trash=str(troot / "aaaa000009" / "tr_nofolder.jpg"), kind="image", ts=datetime.now().strftime("%Y-%m-%d %H:%M:%S")), ensure_ascii=False) + "\n")
    make_image(troot / "aaaa000003" / "tr_old.jpg", 105)
    old_ts = time.time() - 60 * 86400
    os.utime(troot / "aaaa000003", (old_ts, old_ts))
    old_day = datetime.fromtimestamp(old_ts).strftime("%Y-%m-%d")
    today = datetime.now().strftime("%Y-%m-%d")

    jl = troot / "_origins.jsonl"
    info_a = {"photoTakenTime": {"timestamp": "1500000000"}, "geoData": {"latitude": 35.1, "longitude": 129.1}, "people": [{"name": "홍길동"}]}
    info_b = dict(info_a, photoTakenTime={"timestamp": "1600000000"})
    make_image(V / "tr_two.jpg", 111)
    (V / "tr_two.jpg.json").write_text(json.dumps(dict(info_a, title="남은 json")), encoding="utf-8")        # 사진에 이미 있는 json
    make_image(V / "tr_three.jpg", 112)
    (V / "tr_three.jpg.json").write_text(json.dumps(dict(info_a, title="남은 json 3")), encoding="utf-8")
    for eid, nm, src, body in (("aaaa000005", "orphan_photo.jpg.json", V / "orphan_photo.jpg.json", {"title": "o", "only": "5"}),
                               ("aaaa000006", "tr_keep.jpg.supplemental-metadata.json", V / "tr_keep.jpg.supplemental-metadata.json", {"title": "k", "only": "6"}),
                               ("aaaa000007", "tr_two.jpg.supplemental-metadata.json", V / "tr_two.jpg.supplemental-metadata.json", dict(info_a, title="삭제된 중복 json")),
                               ("aaaa000008", "tr_three.jpg.supplemental-metadata.json", V / "tr_three.jpg.supplemental-metadata.json", dict(info_b, title="삭제된 json 3"))):
        (troot / eid).mkdir(parents=True, exist_ok=True)
        (troot / eid / nm).write_text(json.dumps(body), encoding="utf-8")
        with open(jl, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(id=eid, src=str(src), trash=str(troot / eid / nm), kind="json", ts=datetime.now().strftime("%Y-%m-%d %H:%M:%S")), ensure_ascii=False) + "\n")
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/scan", {}), timeout=120)
    check("삭제 대기함 검토(스캔) 완료", not j.get("error") and "검토 완료" in j.get("msg", ""), str(j)[:300])
    def review(q=""):
        st, r, _ = app.get("/api/trash/review?limit=300" + ("&" + q if q else ""))
        return r
    names = lambda r: {i["name"] for i in r["items"]}
    dup, only = review("status=dup"), review("status=only")
    check("폴더에 같은 파일이 있는 것 = 중복본 (tr_dupcopy·tr_keepcopy)", names(dup) == {"tr_dupcopy.jpg", "tr_keepcopy.jpg"}, str(names(dup)))
    check("폴더에 같은 파일이 없는 것 = 확인 필요 (유일한 사진·json·충돌용·원위치 모르는 파일)",
          {"tr_unique.jpg", "tr_unique.jpg.supplemental-metadata.json", "tr_conflict.jpg", "tr_mystery.jpg", "tr_old.jpg"} <= names(only) and not (names(only) & names(dup)), str(names(only)))
    # 회귀 시험: 예전 방식으로 저장된 지문(이름표 없음)이 DB 에 남아 있어도, 다시 검토하면 같은 결과가 나와야 함
    #  (v10 에서 지문 방식을 바꾸면서 옛 지문을 그대로 쓰는 바람에 '폴더에 같은 파일이 있음' 14,886개가 168개로 줄었던 문제)
    import sqlite3 as _sq
    cdb = _sq.connect(str(app.dir / "takeout_trash.db"))
    cdb.execute("UPDATE titems SET qh='0123abcd0123abcd' WHERE qh IS NOT NULL")
    cdb.commit()
    cdb.close()
    app.run_job("menu", lambda: app.post("/api/trash/scan", {}), timeout=120)
    dup2, only2 = review("status=dup"), review("status=only")
    check("옛 방식 지문이 남아 있어도 다시 검토하면 같은 결과 (같은 파일 있음/없음이 뒤바뀌지 않음)", names(dup2) == names(dup) and names(only2) == names(only), f"{names(dup2)} vs {names(dup)}")
    st, sm0, _ = app.get("/api/trash/summary")
    check("검토에 비교한 사진 폴더 목록과 파일 수가 기록됨", sm0["lib"] and sm0["lib"]["files"] > 0 and len(sm0["lib"]["roots"]) >= 1, str(sm0["lib"]))
    byname = {i["name"]: i for i in review()["items"]}
    check("원위치: 기록·장부로 아는 것은 경로가 나오고 모르는 것은 빈 값", byname["tr_unique.jpg"]["src"] == str(V / "tr_unique.jpg") and byname["tr_mystery.jpg"]["src"] == "", str((byname["tr_unique.jpg"]["src"], byname["tr_mystery.jpg"]["src"])))
    check("사진과 json 짝을 찾음 (원위치를 알 때·모를 때 모두)",
          byname["tr_unique.jpg"]["pair"] == byname["tr_unique.jpg.supplemental-metadata.json"]["id"] and byname["tr_mystery.jpg"]["pair"] == byname["tr_mystery.jpg.json"]["id"], str((byname["tr_unique.jpg"]["pair"], byname["tr_mystery.jpg"]["pair"])))
    check("삭제한 날짜: 기록이 없으면 삭제 대기함 폴더가 만들어진 날짜", byname["tr_old.jpg"]["del_day"] == old_day and byname["tr_unique.jpg"]["del_day"] == today, str((byname["tr_old.jpg"]["del_day"], byname["tr_unique.jpg"]["del_day"])))
    check("삭제일 조건: 30일 이전 / 종류 json / 원위치 모름", names(review("older=30")) == {"tr_old.jpg"} and names(review(f"to={old_day}")) == {"tr_old.jpg"}
          and len(review("kind=json")["items"]) == 6 and {"tr_mystery.jpg", "tr_old.jpg", "tr_keepcopy.jpg"} <= names(review("src=unknown")), "")
    check("json 분류: json이 없어진 사진 / 이미 같은 정보의 json이 있음 / 다른 정보의 json이 있음 / 사진이 어디에도 없음 / 삭제대기 사진과 짝",
          names(review("kind=json&jstat=photo_no_json")) == {"tr_keep.jpg.supplemental-metadata.json"}
          and names(review("kind=json&jstat=same_json")) == {"tr_two.jpg.supplemental-metadata.json"} and names(review("kind=json&jstat=diff_json")) == {"tr_three.jpg.supplemental-metadata.json"} and names(review("kind=json&jstat=orphan")) == {"orphan_photo.jpg.json"}
          and {"tr_unique.jpg.supplemental-metadata.json", "tr_mystery.jpg.json"} <= names(review("kind=json&jstat=with_photo")), "")
    st, sm, _ = app.get("/api/trash/summary")
    check("요약에 json 분류별 개수가 나옴", {g["jstat"]: g["n"] for g in sm["jgroups"]}.get("orphan") == 1 and {g["jstat"]: g["n"] for g in sm["jgroups"]}.get("photo_no_json") == 1 and {g["jstat"]: g["n"] for g in sm["jgroups"]}.get("same_json") == 1 and {g["jstat"]: g["n"] for g in sm["jgroups"]}.get("diff_json") == 1, str(sm["jgroups"]))
    dj = review("kind=json&jstat=diff_json")["items"][0]
    check("정보가 다른 json 은 무엇이 다른지 표시 (촬영일)", "촬영일" in dj["jnote"] and "위치" not in dj["jnote"], dj["jnote"])
    check("사진·동영상 목록(kind=photo)에는 json 이 섞이지 않음", not any(n.endswith(".json") for n in names(review("kind=photo"))), "")
    why = {n: byname[n]["why"] for n in ("tr_twin1.jpg", "tr_twin2.jpg", "tr_samename.jpg", "tr_nofolder.jpg", "tr_unique.jpg", "tr_mystery.jpg")}
    check("'폴더에 없음' 이유를 밝힘: 삭제 대기함에 같은 파일 더 있음 / 같은 이름의 다른 파일 / 폴더 없어짐 / 폴더에 같은 사진 없음 / 원위치 모름",
          why == {"tr_twin1.jpg": "twin_trash", "tr_twin2.jpg": "twin_trash", "tr_samename.jpg": "same_name", "tr_nofolder.jpg": "no_folder", "tr_unique.jpg": "folder_other", "tr_mystery.jpg": "unknown_src"}, str(why))
    check("이유 설명문이 붙음 (같은 파일 개수·크기 정보)", "삭제 대기함에 같은 파일이 2개" in byname["tr_twin1.jpg"]["wnote"] and "원래 자리에 같은 이름" in byname["tr_samename.jpg"]["wnote"], str((byname["tr_twin1.jpg"]["wnote"], byname["tr_samename.jpg"]["wnote"])))
    st, smw, _ = app.get("/api/trash/summary")
    wt = {w["why"]: w for w in smw["whys"]}
    check("요약에 이유별 개수와 같은 파일 그룹 수가 나옴", wt["twin_trash"]["n"] == 2 and wt["twin_trash"]["g"] == 1, str(smw["whys"]))
    check("이유 조건으로 목록 보기", names(review("why=twin_trash")) == {"tr_twin1.jpg", "tr_twin2.jpg"}, "")
    pvo = app.post("/api/trash/preview", {"filter": {"why": "twin_trash"}, "one_per_group": True})
    check("그룹마다 1장만 복원 미리보기 (2장 중 1장)", pvo["photos"] == 1, str(pvo))
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/restore", {"filter": {"why": "twin_trash"}, "one_per_group": True}), timeout=60)
    back = [n for n in ("tr_twin1.jpg", "tr_twin2.jpg") if (V / n).is_file()]
    inside = [n for n in ("tr_twin1.jpg", "tr_twin2.jpg") if any(troot.rglob(n))]
    check("같은 파일은 그룹마다 한 장만 되살아나고 나머지는 삭제 대기함에 남음", len(back) == 1 and len(inside) == 1 and back != inside, f"{back} {inside} {str(j)[:150]}")
    st, th, _ = vget(app, f"/trash/thumb?id={byname['tr_unique.jpg']['id']}&s=160", port=app.ports[0])
    check("삭제대기 사진 미리보기(JPEG)", st == 200 and th[:2] == b"\xff\xd8", str(st))
    st, th, _ = vget(app, f"/trash/thumb?id={byname['tr_unique.jpg.supplemental-metadata.json']['id']}", port=app.ports[0])
    check("json 은 미리보기 없음(404), 잘못된 번호도 오류 없음", st == 404 and vget(app, "/trash/thumb?id=abc", port=app.ports[0])[0] == 400)

    j, _ = app.run_job("menu", lambda: app.post("/api/trash/verify", {"filter": {"status": "dup"}}), timeout=60)
    check("정밀 확인(파일 전체 비교) 완료", not j.get("error") and "2" in j.get("msg", ""), str(j)[:200])
    check("정밀 확인된 항목에 표시됨", all(i["full"] == 1 for i in review("status=dup")["items"]))

    # ---- 복원: 원위치를 아는 사진 + json 함께
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/restore", {"ids": [byname["tr_unique.jpg"]["id"]]}), timeout=60)
    check("사진을 복원하면 json 도 함께 원래 위치로", not j.get("error") and (V / "tr_unique.jpg").is_file() and (V / "tr_unique.jpg.supplemental-metadata.json").is_file(), str(j)[:200])
    st, lg, _ = app.get("/api/log")
    check("복원이 작업 기록에 남고, 예전 삭제 기록은 복원됨으로 표시", any(e["action"] == "복원 · 삭제(이미지)" for e in lg)
          and all(e.get("restored") for e in lg if e["action"].startswith("삭제(") and e["src"].endswith("tr_unique.jpg")), "")
    # ---- 복원: 사진은 폴더에 있는데 json 만 지워진 경우 → json 만 원래 자리로
    jid = byname["tr_keep.jpg.supplemental-metadata.json"]["id"]
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/restore", {"ids": [jid]}), timeout=60)
    check("사진은 있는데 json 만 삭제된 것을 복원하면 사진 옆 원위치로", (V / "tr_keep.jpg.supplemental-metadata.json").is_file() and (V / "tr_keep.jpg").is_file(), str(j)[:200])
    # ---- 복원: 원위치에 다른 파일이 있으면 복원 폴더로 (덮어쓰지 않음)
    make_image(V / "tr_conflict.jpg", 999)
    other = (V / "tr_conflict.jpg").read_bytes()
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/restore", {"ids": [byname["tr_conflict.jpg"]["id"]]}), timeout=60)
    rf = root / "삭제복원" / today
    check("원위치에 다른 파일이 있으면 복원 폴더로 가고 기존 파일은 그대로", (V / "tr_conflict.jpg").read_bytes() == other and (rf / "tr_conflict.jpg").is_file(), str(j)[:200])
    # ---- 복원: 원위치를 모르는 사진 + json → 복원 폴더에 함께
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/restore", {"ids": [byname["tr_mystery.jpg"]["id"]]}), timeout=60)
    check("원위치를 모르면 복원 폴더(삭제복원/삭제날짜)에 사진·json 이 함께", (rf / "tr_mystery.jpg").is_file() and (rf / "tr_mystery.jpg.json").is_file(), str(j)[:200])
    st, rfi, _ = app.get("/api/trash/restore-folder")
    check("복원 폴더가 사진 폴더 확인 순서에 없다고 알려 줌", rfi["name"] == "삭제복원" and rfi["in_order"] is False and rfi["exists"], str(rfi))
    # ---- 복원 되돌리기
    st, lg, _ = app.get("/api/log")
    ent = next(e for e in lg if e["action"] == "복원 · 삭제대기" and e["src"].endswith("tr_mystery.jpg"))
    entj = next(e for e in lg if e["action"] == "복원 · 삭제대기" and e["src"].endswith("tr_mystery.jpg.json"))
    j, _ = app.run_job("menu", lambda: app.post("/api/restore", {"ids": [ent["id"], entj["id"]]}), timeout=60)
    check("복원한 것을 [작업기록·복원]에서 되돌리면 삭제 대기함으로 돌아감", not (rf / "tr_mystery.jpg").exists() and Path(ent["src"]).is_file(), str(j)[:200])

    # ---- 사진을 비우면 짝 json 도 함께
    app.run_job("menu", lambda: app.post("/api/trash/scan", {}), timeout=120)
    app.run_job("menu", lambda: app.post("/api/trash/verify", {"filter": {"status": "dup"}}), timeout=60)
    by2 = {i["name"]: i for i in review()["items"]}
    pv = app.post("/api/trash/preview", {"ids": [by2["tr_mystery.jpg"]["id"]], "purge": True})
    check("비우기 미리보기에 짝 json 이 자동 포함됨 (사진 1 + json 1)", pv["count"] == 2 and pv["photos"] == 1 and pv["json"] == 1 and pv["pairs"] == 1, str(pv))
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/purge2", {"ids": [by2["tr_mystery.jpg"]["id"]], "confirm": "비우기"}), timeout=60)
    check("사진을 비우면 짝 json 도 함께 사라짐", not (troot / "aaaa000001" / "tr_mystery.jpg").exists() and not (troot / "aaaa000002" / "tr_mystery.jpg.json").exists(), str(j)[:200])
    r = app.post("/api/trash/preview", {"filter": {"kind": "json", "jstat": "orphan"}})
    check("사진 없는 json 만 골라 비우기 미리보기", r["count"] == 1 and r["orphan"] == 1 and r["photos"] == 0, str(r))
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/purge2", {"filter": {"kind": "json", "jstat": "orphan"}, "confirm": "비우기"}), timeout=60)
    check("사진 없는 json 비우기", not (troot / "aaaa000005").exists() and not (V / "orphan_photo.jpg.json").exists(), str(j)[:200])
    # ---- 비우기 (조건)
    st, bk0, _ = app.get("/api/backup")
    r = app.post("/api/trash/purge2", {"filter": {"older": "30"}})
    check("확인 글자 없이는 비우기 거절", r.get("ok") is False and "비우기" in r.get("error", ""), str(r))
    st, pv, _ = app.get("/api/trash/review?older=30")
    r = app.post("/api/trash/preview", {"filter": {"older": "30"}})
    check("비우기 미리보기: 30일 이전 1개", r["count"] == 1 and r["d0"] == old_day, str(r))
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/purge2", {"filter": {"older": "30"}, "confirm": "비우기"}), timeout=60)
    check("삭제일 조건으로 비우기: 오래된 것만 사라짐", not j.get("error") and not (troot / "aaaa000003").exists() and (troot / "aaaa000004" / "tr_keepcopy.jpg").is_file(), str(j)[:200])
    st, bk1, _ = app.get("/api/backup")
    check("비우기 직전 자동 백업이 만들어짐", any("비우기전" in x["why"] for x in bk1["items"]) and bk1["items"][0]["name"] != bk0["items"][0]["name"], "")
    r = app.post("/api/trash/preview", {"filter": {"status": "dup"}})
    check("미리보기: 폴더에 같은 파일 있는 것 3개 (중복본 2 + 한 장만 되살린 뒤 남은 같은 파일 1, 정밀 확인 3개, 폴더에 없는 것 0개)", r["count"] == 3 and r["dupfull"] == 3 and r["only"] == 0, str(r))
    keep_before = (V / "tr_keep.jpg").read_bytes()
    j, _ = app.run_job("menu", lambda: app.post("/api/trash/purge2", {"filter": {"status": "dup"}, "confirm": "비우기"}), timeout=60)
    check("'폴더에 같은 파일 있는 것'만 비우기 (사진 폴더의 원본은 그대로)", not (troot / "aaaa000004").exists() and (V / "tr_keep.jpg").read_bytes() == keep_before
          and not any(d.get("src", "").endswith("tr_dupcopy.jpg") for d in [json.loads(x) for x in (troot / "_origins.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]), str(j)[:200])
    st, lg2, _ = app.get("/api/log")
    check("비운 항목은 작업 기록에서 '영구삭제됨'으로 표시", any(e.get("purged") and e["src"].endswith("tr_dupcopy.jpg") for e in lg2), "")
    rest = review()
    check("폴더에 같은 파일이 없는 사진은 그대로 남음 (tr_old 는 날짜 조건으로만 사라짐)", "tr_keepcopy.jpg" not in names(rest) and (troot / "aaaa000001").exists() is False, str(names(rest)))
    # 복원 폴더를 확인 순서에 추가
    r = app.post("/api/trash/restore-folder", {})
    st, rfi, _ = app.get("/api/trash/restore-folder")
    check("복원 폴더를 확인 순서에 추가", r.get("ok") and rfi["in_order"], str((r, rfi)))


# ------------------------------------------------------------------ 점검 본체
def run(src_dir, dump=None, keep=False):
    tmp = Path(tempfile.mkdtemp(prefix="takeout_selftest_"))
    root = tmp / "photos" / "Takeout"
    build_tree(root)
    app = App(src_dir, tmp, root)
    dumped = {}
    try:
        print("\n[1] 실행·화면")
        ready = app.wait_ready()
        check("메뉴와 엔진 3개가 켜짐", ready, (tmp / "menu.log").read_text(encoding="utf-8", errors="replace")[-600:] if not ready else "")
        if not ready:
            return False
        st, html, _ = app.get("/", raw=True)
        html = html.decode("utf-8")
        check("화면(HTML)이 조립됨", st == 200 and "<!doctype html>" in html and "{{STYLE}}" not in html and "{{SCRIPT}}" not in html)
        check("화면에 자바스크립트·스타일이 들어감", "<script>" in html and "<style>" in html and len(html) > 30000)
        if (src_dir / "ui").is_dir():
            tabs = ["사진뷰어", "사진·json 정리", "중복관리", "작업기록·복원", "폴더 이동", "날짜 정보 보완", "아이폰·카톡 사진 검사", "폴더설정", "환경설정"]
            import re as _re
            labels = [_re.sub(r"^\S+\s", "", t).strip() for t in _re.findall(r'<button class="tab[^"]*"[^>]*>([^<]+)</button>', html)]
            # 화면 파일이 쓰는 id 가 HTML 에 모두 있는지 (없으면 그 화면의 스크립트가 멈춰 버튼이 반응하지 않음)
            import glob as _glob
            _ids = set(_re.findall(r'\sid="([^"]+)"', html))
            for _f in ("70_move.js", "80_date.js"):
                _js = (src_dir / "ui" / "js" / _f).read_text(encoding="utf-8")
                _dyn = set(_re.findall(r'id="([A-Za-z0-9_]+)"', _js))
                _miss = sorted(u for u in set(_re.findall(r'\$\("([A-Za-z0-9_]+)"\)', _js)) if u not in _ids and u not in _dyn)
                check(f"{_f} 가 쓰는 화면 요소(id)가 모두 HTML 에 있음", not _miss, str(_miss))
            check("제목이 '사진 관리 도우미'이고 탭 이름이 새 이름으로 바뀜", "<title>사진 관리 도우미 v" in html and "{{VERSION}}" not in html and labels == tabs, str(labels))
        has_eb = "{{DUPE_BASE}}" in (src_dir / "ui" / "js" / "00_common.js").read_text(encoding="utf-8") if (src_dir / "ui").is_dir() else False
        if has_eb:
            check("사진 미리보기 주소가 중복 엔진 주소로 채워짐", f"http://127.0.0.1:{app.ports[1]}" in html and "{{DUPE_BASE}}" not in html)

        print("\n[2] 사진·json 정리")
        j, _ = app.run_job("json", lambda: app.post("/api/rescan"))
        check("폴더 스캔 완료(오류 없음)", not j.get("error"), j.get("error"))
        st, plan, _ = app.get("/api/plan")
        check("json 정리 계획 목록을 받음", st == 200 and isinstance(plan, list) and len(plan) > 0, f"{type(plan)}")
        dumped["plan"] = sorted((r["action"], Path(r["image"]).name, Path(r["json"]).name if r["json"] != "None" else "", Path(r["dest"]).parent.name) for r in plan) if isinstance(plan, list) else []

        print("\n[3] 중복관리 (완전 동일)")
        st, opts, _ = app.get("/api/options")
        has_threads = '"scan_threads"' in json.dumps(opts)
        j, r = app.run_job("dupe", lambda: app.post("/api/dupes/start", {"mode": "exact"}))
        check("완전 동일 검사 완료(오류 없음)", not j.get("error") and r.get("ok"), j.get("error") or str(r))
        st, groups, _ = app.get("/api/dupes/groups")
        mg = members(groups)
        check("IMG_0001 복사본 · IMG_0003 복사본을 완전 동일로 찾음",
              len(mg) == 2 and all(k == "완전 동일" for k, _ in mg), str(mg))
        dumped["exact"] = mg
        exact_groups = groups

        if Image is not None:
            print("\n[4] 중복관리 (비슷한 사진)")
            j, r = app.run_job("dupe", lambda: app.post("/api/dupes/start", {"threshold": 10}))
            check("비슷한 사진 검사 완료(오류 없음)", not j.get("error") and r.get("ok"), j.get("error") or str(r))
            st, groups, _ = app.get("/api/dupes/groups")
            mg2 = members(groups)
            small = [x for x in mg2 if any("IMG_0001_small" in n for n in x[1])]
            check("축소본(IMG_0001_small)이 원본과 한 그룹으로 묶임", bool(small) and any("IMG_0001.jpg" in n for n in small[0][1]), str(mg2))
            check("서로 다른 사진은 묶이지 않음 (그룹 2개: IMG_0001 계열, IMG_0003 쌍)", len(mg2) == 2, str(mg2))
            dumped["similar"] = mg2

            if has_threads:
                print("\n[5] 병렬 처리 (동시에 읽을 사진 수) — 결과가 하나씩 처리할 때와 같은지")
                out = {}
                for n in (1, 4):
                    for f in ("takeout_hash_cache.json",):
                        (app.dir / f).unlink(missing_ok=True)
                    r = app.post("/api/options", {"values": {"scan_threads": n}})
                    check(f"동시 {n}개로 설정 저장", r.get("ok"), str(r))
                    j, _ = app.run_job("dupe", lambda: app.post("/api/dupes/start", {"threshold": 10}))
                    out[("s", n)] = members(app.get("/api/dupes/groups")[1])
                    j2, _ = app.run_job("dupe", lambda: app.post("/api/dupes/start", {"mode": "exact"}))
                    out[("e", n)] = members(app.get("/api/dupes/groups")[1])
                    check(f"동시 {n}개: 검사 오류 없음", not j.get("error") and not j2.get("error"), j.get("error") or j2.get("error"))
                check("비슷한 사진 결과: 동시 1개 = 동시 4개", out[("s", 1)] == out[("s", 4)])
                check("완전 동일 결과: 동시 1개 = 동시 4개", out[("e", 1)] == out[("e", 4)])
                exact_groups = app.get("/api/dupes/groups")[1]

            print("\n[6] 썸네일·원본 보기")
            any_path = exact_groups[0]["members"][0]["path"]
            from urllib.parse import quote
            for label, port in (("중복 엔진에서 바로", app.ports[1]), ("메뉴를 거쳐", app.ports[0])):
                st, data, hd = app.get(f"/thumb?path={quote(any_path)}&s=100", port=port, raw=True)
                check(f"썸네일 ({label})", st == 200 and hd.get("Content-Type", "").startswith("image/") and len(data) > 100, f"{st}")
            st, data, hd = app.get(f"/raw?path={quote(any_path)}", port=app.ports[1], raw=True)
            check("원본 보기", st == 200 and len(data) > 100, str(st))
            st, data, _ = app.get(f"/thumb?path={quote(str(tmp / 'app' / 'takeout_manager.py'))}", port=app.ports[1], raw=True)
            check("사진 폴더 밖 파일은 열어 주지 않음", st == 404, str(st))
        else:
            print("\n(Pillow 가 없어 비슷한 사진·썸네일 점검은 건너뜀)")

        print("\n[7] 날짜 정보 보완")
        body = {"root": str(root), "recursive": True, "order": "json → EXIF → 파일명", "tol": 5, "use_name": True,
                "fallback": "사용 안 함 (찾지 못한 파일은 건드리지 않음)"}
        j, r = app.run_job("json", lambda: app.post("/api/date/plan", body))
        check("날짜 계획 완료(오류 없음)", not j.get("error") and r.get("ok"), j.get("error") or str(r))
        st, dp, _ = app.get("/api/date/plan")
        s = dp.get("summary", {})
        check("대상 파일 수가 맞음 (사진 9장 + 영상 1개)", s.get("total") == 10, str(s))
        st, rows, _ = app.get("/api/date/rows?f=all&n=100")
        by = {Path(r["p"]).name: r for r in rows["rows"]}
        check("날짜 출처: json / 파일명 / EXIF 가 각각 맞게 인식됨",
              by.get("IMG_0001.jpg", {}).get("s") == "json" and by.get("PXL_20200315_101112.jpg", {}).get("s", "").startswith("파일명")
              and by.get("IMG_0005.jpg", {}).get("s") == "EXIF", str({k: v["s"] for k, v in by.items() if v["s"]}))
        dumped["date"] = sorted((n, r["s"], r["t"]) for n, r in by.items())

        print("\n[8] 폴더 이동 계획")
        j, r = app.run_job("json", lambda: app.post("/api/move/plan", {
            "mode": "parent", "src": str(root / "OLD"), "dst": str(root / "NEW"), "json": True, "create": True,
            "recursive": False}))
        check("이동 계획 완료(오류 없음)", not j.get("error") and r.get("ok"), j.get("error") or str(r))
        st, mp, _ = app.get("/api/move/plan")
        pairs = mp.get("pairs", [])
        check("연도 폴더 2022·2023 이 짝지어짐", sorted(p["label"] for p in pairs) == ["2022년", "2023년"], str([p["label"] for p in pairs]))
        dumped["move"] = sorted((p["label"], p["move"], p["numbered"], p["same"], p["jsons"]) for p in pairs)

        print("\n[9] 실제 파일 작업 (임시 폴더에서만)")
        # 9-1 날짜 적용
        j, r = app.run_job("json", lambda: app.post("/api/date/apply", {"m": True, "c": False}))
        check("파일 날짜 맞추기 적용(오류 없음)", not j.get("error") and r.get("ok"), j.get("error") or str(r))
        m1 = (root / "최근년도별/2023/IMG_0001.jpg").stat().st_mtime
        check("IMG_0001 수정 날짜가 json 의 촬영 시각(2023-06-01)으로 바뀜", abs(m1 - 1685577600) < 2, str(m1))
        # 9-2 중복 정리 -> 삭제대기 -> 복원
        j, r = app.run_job("dupe", lambda: app.post("/api/dupes/start", {"mode": "exact"}))
        groups = app.get("/api/dupes/groups")[1]
        ids = [m["id"] for g in groups for m in g["members"] if not m["keep"]]
        victims = [m["path"] for g in groups for m in g["members"] if not m["keep"]]
        j, r = app.run_job("dupe", lambda: app.post("/api/dupes/apply", {"ids": ids}))
        check("중복 정리(삭제 대기함으로 이동) 완료", not j.get("error") and r.get("ok") and not any(Path(p).exists() for p in victims), j.get("error") or str(r))
        st, tr, _ = app.get("/api/trash")
        check("삭제 대기함 폴더에 파일이 들어감", st == 200 and (tr.get("count") or 0) >= len(victims), str(tr))
        log = app.get("/api/log")[1]
        eids = [e["id"] for e in log if e["action"].startswith("삭제(") and e["ok"]]
        check("작업 기록에 삭제가 남음", len(eids) >= len(victims), str(len(eids)))
        j, r = app.run_job("menu", lambda: app.post("/api/restore", {"ids": eids}))
        check("복원 완료: 지웠던 파일이 원래 자리로 돌아옴", not j.get("error") and all(Path(p).exists() for p in victims), j.get("error") or str(r))
        log2 = app.get("/api/log")[1]
        check("복원한 기록에 '복원됨' 표시", all(e.get("restored") for e in log2 if e["id"] in eids))
        # 9-3 json 정리 적용
        j, _ = app.run_job("json", lambda: app.post("/api/rescan"))
        plan = app.get("/api/plan")[1]
        todo = [r["id"] for r in plan if r["action"] in ("json 이동", "json 복사")]
        if todo:
            j, r = app.run_job("json", lambda: app.post("/api/apply", {"ids": todo}))
            check("json 정리 적용 완료", not j.get("error") and r.get("ok"), j.get("error") or str(r))
        # 9-3b 같은 사진에 붙은 json 이 여러 개 -> 같은 정보면 하나만 남기고 삭제 대기함으로
        j1_dir = root / "최근년도별/2023"
        keep_j = j1_dir / "IMG_0001.jpg.supplemental-metadata.json"
        extra_j = j1_dir / "IMG_0001.jpg.json"
        diff_j = j1_dir / "IMG_0001.jpg.supplemental-metad.json"
        shutil.copy(keep_j, extra_j)
        diff_j.write_text(json.dumps({"title": "IMG_0001.jpg", "photoTakenTime": {"timestamp": "1234567890"}}), encoding="utf-8")
        j, _ = app.run_job("json", lambda: app.post("/api/rescan"))
        plan = app.get("/api/plan")[1]
        dups = {Path(r["json"]).name: r for r in plan if r["action"].startswith("json 중복")}
        check("같은 사진의 중복 json: 같은 정보는 '삭제 예정', 촬영일이 다른 것은 '확인'으로 분류",
              dups.get(extra_j.name, {}).get("action") == "json 중복(삭제 예정)" and dups.get(diff_j.name, {}).get("action") == "json 중복(정보가 다름·확인)", str({k: v["action"] for k, v in dups.items()}))
        check("남길 json 은 최신 구글 이름(.supplemental-metadata.json)", all(Path(r["dest"]).name == keep_j.name for r in dups.values()))
        dj_ids = [r["id"] for r in plan if r["action"] == "json 중복(삭제 예정)"]
        j, r = app.run_job("json", lambda: app.post("/api/apply", {"ids": dj_ids}))
        check("중복 json 삭제 적용: 같은 정보 json 만 삭제 대기함으로, 남길 json·확인 필요한 json 은 그대로",
              not j.get("error") and not extra_j.exists() and keep_j.exists() and diff_j.exists(), j.get("error") or str(r))
        chk = [r for r in app.get("/api/plan")[1] if r["action"] == "json 중복(정보가 다름·확인)" and Path(r["json"]).name == diff_j.name]
        check("정보가 다른 중복 json 도 선택해서 적용할 수 있고, 다른 항목(촬영일)이 설명에 나옴",
              len(chk) == 1 and "촬영일" in chk[0]["title"] and "↔" in chk[0]["title"], str(chk))
        j, r = app.run_job("json", lambda: app.post("/api/apply", {"ids": [c["id"] for c in chk]}))
        check("정보가 다른 중복 json 을 선택해 적용하면 삭제 대기함으로 이동(남길 json 은 그대로)", not j.get("error") and not diff_j.exists() and keep_j.exists(), j.get("error") or str(r))
        # 9-4 폴더 이동 적용
        j, r = app.run_job("json", lambda: app.post("/api/move/apply", {"pairs": [p["i"] for p in pairs]}))
        check("폴더 이동 적용 완료", not j.get("error") and r.get("ok"), j.get("error") or str(r))
        check("OLD 의 축소본이 NEW/2023 으로 옮겨짐", (root / "NEW/2023/IMG_0001_small.jpg").exists() and not (root / "OLD/2023/IMG_0001_small.jpg").exists())

        print("\n[10] 작업 기록 CSV")
        st, data, hd = app.get("/log.csv", raw=True)
        check("CSV 를 내려받을 수 있음 (엑셀용 한글 BOM)", st == 200 and data.startswith(b"\xef\xbb\xbf") and len(data) > 50, str(st))

        viewer_checks(app, root, tmp)
        safety_checks(app, root, tmp)
        trash_review_checks(app, root, tmp)

        print("\n[11] 엔진이 갑자기 꺼졌을 때")
        pid = app.get("/api/ping", port=app.ports[1])[1]["pid"]
        os.kill(pid, signal.SIGTERM)
        time.sleep(0.5)
        back = False
        for _ in range(60):          # 메뉴가 5초마다 확인하며 자동으로 다시 켬
            time.sleep(0.5)
            try:
                j = app.get("/api/jobs", timeout=3)[1]
                if j["engines"]["dupe"]["up"] and j["engines"]["dupe"]["restarts"] >= 1:
                    back = True
                    break
            except Exception:
                pass
        check("메뉴가 꺼진 엔진을 자동으로 다시 켬", back)
        if back:
            for _ in range(20):          # 켜진 직후 메뉴가 설정을 보내는 짧은 틈(수십 ms)이 있어서 잠깐 기다림
                st, g, _ = app.get("/api/dupes/info")
                if st == 200:
                    break
                time.sleep(0.3)
            check("다시 켜진 엔진도 설정을 받아 정상 응답", st == 200, str(st))

        if dump:
            Path(dump).write_text(json.dumps(dumped, ensure_ascii=False, indent=1, default=str).replace(str(tmp), "<TMP>"), encoding="utf-8")
        return all(ok for _, ok, _ in RESULTS)
    finally:
        app.close()
        if keep:
            print(f"\n(임시 폴더 보관: {tmp})")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def unit_checks(src_dir):
    """엔진을 켜지 않고 공통 코드만 직접 불러 확인: scan() 이 예전 방식(rglob)과 같은 결과인지, pmap 동작"""
    print("\n[0] 공통 코드 단독 점검")
    tmp = Path(tempfile.mkdtemp(prefix="takeout_unit_"))
    root = tmp / "Takeout"
    build_tree(root)
    (root / "NEW/2023/깊은/폴더/하나").mkdir(parents=True)
    (root / "NEW/2023/깊은/폴더/하나/x.jpg").write_bytes(b"1")
    (root / "NEW/2023/깊은/폴더/하나/x.jpg.json").write_text("{}", encoding="utf-8")
    sys.path.insert(0, str(src_dir))
    try:
        import importlib
        C = importlib.import_module("takeout_common")
        C.ROOT, C.ORDER = root, list(ORDER)
        C.OPTS["skip_json"] = ",".join(sorted(C.SKIP_JSON))
        imgs, jsons = C.scan()
        # 예전 방식(Path.rglob) 으로 같은 일을 해서 비교
        from collections import defaultdict
        ri, rj = defaultdict(list), defaultdict(dict)
        for top in ORDER:
            base = root / top
            if not base.is_dir():
                continue
            for p in base.rglob("*"):
                if not p.is_file():
                    continue
                if p.suffix.lower() == ".json":
                    if p.name.lower() in C.skip_json():
                        continue
                    rj[p.parent][C.json_key(p.name)] = p
                else:
                    ri[p.parent].append(p)
        check("scan() 결과가 예전 방식(rglob)과 같음 (폴더별 파일 목록·순서 포함)",
              dict(imgs) == dict(ri) and dict(jsons) == dict(rj), f"{len(imgs)} vs {len(ri)}")
        if hasattr(C, "pmap"):
            C.OPTS["scan_threads"] = 4
            res = list(C.pmap(lambda x: (_ for _ in ()).throw(ValueError("x")) if x == 7 else x * 2, range(50)))
            check("pmap: 결과가 입력 순서 그대로", [x for x, _, _ in res] == list(range(50)))
            check("pmap: 값이 맞고, 오류 난 항목만 오류로 돌려줌", all((r == x * 2 and e is None) for x, r, e in res if x != 7)
                  and res[7][2] is not None and res[7][1] is None)
            C.OPTS["scan_threads"] = 1
            check("pmap: 1개로 설정하면 하나씩 처리해도 같은 결과", [(x, r) for x, r, e in C.pmap(lambda x: x + 1, range(10))] == [(x, x + 1) for x in range(10)])
            C.OPTS["scan_threads"] = 4
            g = C.pmap(lambda x: x, range(100000), window=8)
            next(g)
            g.close()
            check("pmap: 중간에 멈춰도 정상 종료(멈춤 없음)", True)
    finally:
        sys.path.remove(str(src_dir))
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    for stream in (sys.stdout, sys.stderr):      # 콘솔이 표현 못 하는 글자가 있어도 멈추지 않게
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", default=str(HERE), help="점검할 프로그램 폴더 (기본: 이 파일이 있는 폴더)")
    ap.add_argument("--dump", default="", help="(개발용) 결과를 파일로 저장")
    ap.add_argument("--keep", action="store_true", help="실패 원인을 보려고 임시 폴더를 남김")
    a = ap.parse_args()
    if Image is None:
        print("※ Pillow 가 없어 일부 점검(비슷한 사진·썸네일)은 건너뜁니다.  py -m pip install pillow")
    src = Path(a.app).resolve()
    if Image is not None:
        unit_checks(src)
    ok = run(src, a.dump or None, a.keep)
    bad = [n for n, o, _ in RESULTS if not o]
    print("\n" + "=" * 60)
    print(f"결과: {len(RESULTS) - len(bad)}/{len(RESULTS)} 통과" + ("  — 모두 정상입니다." if not bad else ""))
    for n in bad:
        print("  [실패]", n)
    sys.exit(0 if (ok and not bad) else 1)


if __name__ == "__main__":
    main()
