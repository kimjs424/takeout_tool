# [parts/json/j5_preview.py] 날짜 정보 보완 목록의 사진 미리보기·큰 화면·폴더에서 보기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
import subprocess

_DVID = {".mp4", ".mov", ".m4v", ".3gp", ".avi", ".mkv", ".mpg", ".mpeg", ".wmv"}
_DVF = {}


def _date_row(p):
    """날짜 확인 목록에 있는 파일만 허용 (그 밖의 경로는 열어 주지 않음)"""
    return next((r for r in DATE["rows"] if r["p"] == p), None) if DATE["rows"] else None


def _dph(label):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="160" height="120"><rect width="160" height="120" fill="#e8ebf2"/>'
           f'<text x="80" y="66" font-size="20" text-anchor="middle" fill="#667085" font-family="sans-serif">{label}</text></svg>')
    return 200, svg.encode("utf-8"), "image/svg+xml", {"Cache-Control": "max-age=600"}


def _dframe(p):
    if p in _DVF:
        return _DVF[p]
    ff = shutil.which("ffmpeg")
    data = None
    if ff:
        try:
            for ss in ("1", "0"):
                r = subprocess.run([ff, "-v", "error", "-ss", ss, "-i", str(p), "-frames:v", "1", "-vf", "scale='min(240,iw)':-2",
                                    "-f", "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True, timeout=25)
                if r.returncode == 0 and r.stdout:
                    data = r.stdout
                    break
        except Exception:
            data = None
    if len(_DVF) > 300:
        _DVF.clear()
    _DVF[p] = data
    return data


def g_date_thumb(qs):
    p = qs.get("p", [""])[0]
    if not _date_row(p):
        return 404, b"not found", "text/plain", {}
    ext = os.path.splitext(p)[1].lower()
    if ext in _DVID:
        fr = _dframe(p)
        return (200, fr, "image/jpeg", {"Cache-Control": "max-age=3600"}) if fr else _dph("🎞 " + ext[1:].upper())
    if (ext in HEIC_EXT and not HEIF_OK) or Image is None:
        return _dph("HEIC" if ext in HEIC_EXT else "사진")
    try:
        im = Image.open(p)
        try:
            im.draft("RGB", (320, 320))
        except Exception:
            pass
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((240, 240))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=78)
        return 200, buf.getvalue(), "image/jpeg", {"Cache-Control": "max-age=3600"}
    except Exception:
        return _dph("미리보기 불가")


def g_date_raw(qs):
    """큰 화면용 사진 (영상은 '폴더에서 보기'로 기본 플레이어에서 열도록 안내)"""
    p = qs.get("p", [""])[0]
    if not _date_row(p) or not os.path.isfile(p):
        return 404, "파일을 찾을 수 없습니다. 다시 확인해 주세요.", "text/plain", None
    ext = os.path.splitext(p)[1].lower()
    if ext in _DVID:
        return 415, "영상은 폴더에서 보기로 열어 주세요.", "text/plain", None
    if ext in HEIC_EXT or ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"):
        if Image is None or (ext in HEIC_EXT and not HEIF_OK):
            return 415, "이 형식은 브라우저에서 바로 볼 수 없습니다.", "text/plain", None
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
            im.thumbnail((1800, 1800))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=88)
            return 200, buf.getvalue(), "image/jpeg", {"Cache-Control": "max-age=300"}
        except Exception as e:
            return 415, f"열지 못했습니다: {e}", "text/plain", None
    with open(p, "rb") as fh:
        return 200, fh.read(), mimetypes.guess_type(p)[0] or "image/jpeg", {"Cache-Control": "max-age=300"}


def p_date_reveal(body):
    p = str(body.get("p", ""))
    if not _date_row(p) or not os.path.exists(p):
        return dict(ok=False, error="파일을 찾을 수 없습니다. 다시 확인해 주세요.")
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", p])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", p])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(p)])
    except Exception as e:
        return dict(ok=False, error=str(e))
    return dict(ok=True)
