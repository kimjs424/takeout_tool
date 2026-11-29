# [parts/viewer/v5_routes.py] 썸네일(디스크 보관)·원본/동영상(Range)·즐겨찾기·폴더 열기·API 경로·설정 받기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
import subprocess

RANGE_CHUNK = 8 << 20          # 동영상은 한 번에 최대 8MB 씩 (브라우저가 이어서 요청함)
THUMB_SIZES = (160, 240, 360, 480, 800, 1200, 1600)


def _thumb_size(s):
    try:
        s = int(s)
    except (TypeError, ValueError):
        s = int(opt("thumb_default"))
    s = min(s, int(opt("thumb_max")), 1600)
    return next((x for x in THUMB_SIZES if x >= s), THUMB_SIZES[-1])


def _video_frame(p, size):
    ff = shutil.which("ffmpeg")
    if not ff or not opt("viewer_video_thumb"):
        return None
    try:
        r = subprocess.run([ff, "-v", "error", "-ss", "1", "-i", str(p), "-frames:v", "1",
                            "-vf", f"scale='min({size},iw)':-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                           capture_output=True, timeout=25)
        if r.returncode != 0 or not r.stdout:      # 1초보다 짧은 영상이면 첫 장면
            r = subprocess.run([ff, "-v", "error", "-i", str(p), "-frames:v", "1",
                                "-vf", f"scale='min({size},iw)':-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                               capture_output=True, timeout=25)
        return r.stdout or None
    except Exception:
        return None


def _make_thumb(p, size):
    if p.suffix.lower() in VIDEO_EXT:
        return _video_frame(p, size)
    if Image is None:
        return None
    try:
        im = Image.open(p)
        try:
            im.draft("RGB", (size, size))          # JPEG 은 처음부터 줄여서 읽어 훨씬 빠름 (큰 사진 기준 약 2배 이상)
        except Exception:
            pass
        im = ImageOps.exif_transpose(im)
        im.thumbnail((size, size))
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=int(opt("thumb_quality")))
        return buf.getvalue()
    except Exception:
        return None


def g_vthumb(qs):
    try:
        pid = int(qs["id"][0])
    except (KeyError, ValueError, IndexError):
        return 400, "bad", "text/plain", None
    p = photo_path(pid)
    if not p:
        return 404, "no", "text/plain", None
    size = _thumb_size(qs.get("s", [None])[0])
    try:
        mt = int(p.stat().st_mtime)
    except OSError:
        return 404, "no", "text/plain", None
    f = VCACHE / f"{pid // 1000}" / f"{pid}_{size}_{mt}.jpg"
    hd = {"Cache-Control": f"max-age={int(opt('thumb_cache'))}"}
    if f.is_file():
        return 200, f.read_bytes(), "image/jpeg", hd
    data = _make_thumb(p, size)
    if not data:
        return 404, "no thumb", "text/plain", None
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(f)
    except OSError:
        pass
    return 200, data, "image/jpeg", hd


def g_vraw(qs):
    try:
        p = photo_path(int(qs["id"][0]))
    except (KeyError, ValueError, IndexError):
        p = None
    if not p:
        return 404, "no", "text/plain", None
    ct = mimetypes.guess_type(str(p))[0] or "application/octet-stream"
    size = p.stat().st_size
    rng = (getattr(REQ, "headers", None) or {}).get("Range", "") if hasattr(REQ, "headers") else ""
    m = re.match(r"bytes=(\d*)-(\d*)$", rng or "")
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            a = int(m.group(1))
            b = int(m.group(2)) if m.group(2) else size - 1
        else:                                         # bytes=-N : 끝에서 N바이트
            a, b = max(0, size - int(m.group(2))), size - 1
        b = min(b, size - 1, a + RANGE_CHUNK - 1)
        if a >= size or a > b:
            return 416, "range", "text/plain", {"Content-Range": f"bytes */{size}"}
        with open(p, "rb") as fh:
            fh.seek(a)
            data = fh.read(b - a + 1)
        return 206, data, ct, {"Content-Range": f"bytes {a}-{b}/{size}", "Accept-Ranges": "bytes"}
    if size > RANGE_CHUNK and ct.startswith("video/"):  # 범위 없이 큰 동영상을 달라고 하면 앞부분만 (206)
        with open(p, "rb") as fh:
            data = fh.read(RANGE_CHUNK)
        return 206, data, ct, {"Content-Range": f"bytes 0-{len(data) - 1}/{size}", "Accept-Ranges": "bytes"}
    return 200, p.read_bytes(), ct, {"Accept-Ranges": "bytes", "Cache-Control": "max-age=300"}


def p_fav(body):
    try:
        pid, on = int(body.get("id")), 1 if body.get("on") else 0
    except (TypeError, ValueError):
        return dict(ok=False, error="사진 번호가 올바르지 않습니다.")
    r = one("SELECT path FROM photos WHERE id=?", (pid,))
    if not r:
        return dict(ok=False, error="없는 사진입니다.")
    c = db()
    try:
        c.execute("INSERT INTO userfav VALUES(?,?) ON CONFLICT(path) DO UPDATE SET val=excluded.val", (r["path"], on))
        c.execute("UPDATE photos SET fav=? WHERE id=?", (on, pid))
        c.commit()
    finally:
        c.close()
    return dict(ok=True, fav=on)


def p_reveal(body):
    """탐색기에서 이 파일 위치를 열기 (사진 폴더 안의 파일만)"""
    try:
        p = photo_path(int(body.get("id")))
    except (TypeError, ValueError):
        p = None
    if not p:
        return dict(ok=False, error="파일을 찾을 수 없습니다.")
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(p)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p.parent)])
    except Exception as e:
        return dict(ok=False, error=str(e))
    return dict(ok=True)


def p_index(body):
    ok = index_start(bool(body.get("full")))
    return dict(ok=ok, error="" if ok else "다른 작업이 진행 중입니다.")


def p_clear_cache(body):
    n = 0
    if VCACHE.is_dir():
        for f in VCACHE.rglob("*.jpg"):
            try:
                f.unlink()
                n += 1
            except OSError:
                pass
    return dict(ok=True, removed=n)
