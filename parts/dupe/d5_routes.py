# [parts/dupe/d5_routes.py] 썸네일·API 경로(메뉴가 호출)·설정 받기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ------------------------------------------------------------ 썸네일
def thumb(p: Path, size=None):
    size = size or opt("thumb_default")
    if Image:
        try:
            im = ImageOps.exif_transpose(Image.open(p))
            im.thumbnail((size, size))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=opt("thumb_quality"))
            return buf.getvalue(), "image/jpeg"
        except Exception:
            pass
    return p.read_bytes(), mimetypes.guess_type(str(p))[0] or "application/octet-stream"


def safe_image(path_str):
    p = Path(path_str).resolve()
    if C.ROOT.resolve() not in p.parents or p.suffix.lower() not in img_ext() or not p.is_file():
        return None
    return p


# ===============================================================
# 서버 (메뉴가 이 경로들로 요청을 보냅니다)
# ===============================================================
def g_groups(qs):
    return GROUPS


def g_info(qs):
    return dict(saved_at=GROUPS_META.get("saved_at", ""), threshold=GROUPS_META.get("threshold"),
                pending=len(PENDING), limit=opt("dup_scan_limit"))


def g_folders(qs):
    return dict(folders=dup_folders(qs.get("default", [""])[0] == "1"), saved=bool(DUP_FOLDER_ORDER))


_VID_EXT = {".mp4", ".mov", ".m4v", ".3gp", ".avi", ".mkv", ".mpg", ".mpeg", ".wmv"}
_VID_RANGE = 8 << 20            # 동영상은 한 번에 최대 8MB 씩 (브라우저가 이어서 요청함)
_VID_FRAMES = {}


def safe_media(path_str):
    """사진 폴더 안의 사진·영상만 허용 (json 정리 화면의 미리보기용)"""
    p = Path(path_str).resolve()
    if C.ROOT.resolve() not in p.parents or not p.is_file():
        return None
    if p.suffix.lower() in img_ext() or p.suffix.lower() in _VID_EXT:
        return p
    return None


def _vid_placeholder(p):
    label = "🎞 " + p.suffix[1:].upper()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="160" height="120"><rect width="160" height="120" fill="#e8ebf2"/>'
           f'<text x="80" y="66" font-size="20" text-anchor="middle" fill="#667085" font-family="sans-serif">{label}</text></svg>')
    return 200, svg.encode("utf-8"), "image/svg+xml", {"Cache-Control": "max-age=600"}


def _vid_frame(p, size):
    key = (str(p), size)
    if key in _VID_FRAMES:
        return _VID_FRAMES[key]
    import subprocess
    ff = shutil.which("ffmpeg")
    data = None
    if ff:
        try:
            for ss in ("1", "0"):
                r = subprocess.run([ff, "-v", "error", "-ss", ss, "-i", str(p), "-frames:v", "1",
                                    "-vf", f"scale='min({size},iw)':-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                                   capture_output=True, timeout=25)
                if r.returncode == 0 and r.stdout:
                    data = r.stdout
                    break
        except Exception:
            data = None
    if len(_VID_FRAMES) > 300:
        _VID_FRAMES.clear()
    _VID_FRAMES[key] = data
    return data


def g_thumb(qs):
    p = safe_media(qs["path"][0])
    if not p:
        return 404, "no", "text/plain", None
    if p.suffix.lower() in _VID_EXT:
        fr = _vid_frame(p, min(int(qs.get("s", [240])[0]), 400))
        if fr:
            return 200, fr, "image/jpeg", {"Cache-Control": "max-age=3600"}
        return _vid_placeholder(p)
    data, ct = thumb(p, min(int(qs.get("s", [opt("thumb_default")])[0]), opt("thumb_max")))
    return 200, data, ct, {"Cache-Control": f"max-age={opt('thumb_cache')}"}


def g_raw(qs):
    p = safe_media(qs["path"][0])
    if not p:
        return 404, "no", "text/plain", None
    ct = mimetypes.guess_type(str(p))[0] or "application/octet-stream"
    if p.suffix.lower() not in _VID_EXT:
        return 200, p.read_bytes(), ct, None
    # 영상: Range(이어 받기)를 지원해야 브라우저에서 재생·탐색이 됩니다
    size = p.stat().st_size
    hd = getattr(REQ, "headers", None)
    rng = (hd.get("Range", "") if hd else "") or ""
    m = re.match(r"bytes=(\d*)-(\d*)$", rng)
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            a = int(m.group(1))
            b = int(m.group(2)) if m.group(2) else size - 1
        else:
            a, b = max(0, size - int(m.group(2))), size - 1
        b = min(b, size - 1, a + _VID_RANGE - 1)
        if a >= size or a > b:
            return 416, "range", "text/plain", {"Content-Range": f"bytes */{size}"}
    else:
        a, b = 0, min(size - 1, _VID_RANGE - 1)
    with open(p, "rb") as fh:
        fh.seek(a)
        data = fh.read(b - a + 1)
    if a == 0 and b == size - 1 and not m:
        return 200, data, ct, {"Accept-Ranges": "bytes"}
    return 206, data, ct, {"Content-Range": f"bytes {a}-{b}/{size}", "Accept-Ranges": "bytes"}


def p_start(body):
    r = dupes_scan_start(int(body.get("threshold", opt("dup_loose"))), body.get("mode") == "exact")
    return {"ok": r is True, "error": r if isinstance(r, str) else ""}


def p_more(body):
    r = dupes_more_start()
    return {"ok": r is True, "error": "더 불러올 그룹이 없습니다." if r == "none" else ""}


def p_folder_order(body):
    err = set_dup_folder_order(body.get("order", []))
    return {"ok": not err, "error": err}


def p_apply(body):
    return {"ok": start_apply(body.get("ids", []), bool(body.get("allow_all")))}


def on_config(first, changed):
    if first:
        v = _read_settings().get("dup_folder_order")
        DUP_FOLDER_ORDER[:] = [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
        n = load_dup_groups()
        if n or PENDING:
            print(f"저장된 중복 검사 결과 {n}그룹을 불러왔습니다 (남은 {len(PENDING)}그룹, {GROUPS_META.get('saved_at', '')})")
        if Image is None:
            print("※ 썸네일/비슷한 사진 검사를 쓰려면:  py -m pip install pillow")
    elif changed:       # 사진 폴더/순서가 바뀌면 이전 폴더 기준 결과는 버림
        with GROUPS_LOCK:
            GROUPS[:] = []
        PENDING[:] = []
