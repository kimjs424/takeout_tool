# [parts/iphone/i5_routes.py] 아이폰 엔진: API 경로(메뉴가 호출)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

import mimetypes
import re
import shutil
import subprocess

RANGE_CHUNK = 8 << 20          # 동영상은 한 번에 최대 8MB 씩 (브라우저가 이어서 요청함)
_VFRAME = {}                   # 영상 썸네일 임시 보관(프로그램을 끄면 사라짐)


def g_state(qs):
    s = ip_summary() if IP["files"] else None
    return dict(summary=s, last=_read_settings().get("ip_last", {}), heif_ok=HEIF_OK,
                ready=bool(IP["files"]), src_label=SRC_LABEL)


def g_groups(qs):
    kind = qs.get("kind", ["all"])[0]
    pg, n = int(qs.get("p", ["0"])[0]), int(qs.get("n", ["12"])[0])
    gs = [g for g in IP["groups"] if kind == "all" or (g.get("amb") if kind == "burst" else (g["kind"] == kind and not g.get("amb")))]
    return dict(groups=gs[pg * n:(pg + 1) * n], total=len(gs))


def g_recommend(qs):
    """'추천대로 선택' — 종류별로, 안전한 것만 (연사 가능성·라이브 영상 손실 경고가 있는 것은 제외)"""
    kinds = set(qs.get("kinds", ["exact"])[0].split(","))
    with_amb = qs.get("amb", ["0"])[0] == "1"          # 연사 의심(그림도 비교 못 한 묶음)까지 포함
    sel, n = {}, 0
    for g in IP["groups"]:
        if g["kind"] not in kinds or (g["amb"] and not with_amb):
            continue
        ps = []
        for m in g["members"][1:]:
            if m["warn"] or m["edited"]:
                continue
            if g["kind"] == "match" and m["src"] not in ("kakao", "no_info"):
                continue
            ps.append(m["p"])
        if ps:
            sel[g["id"]] = ps
            n += len(ps)
    return dict(sel=sel, n=n)


def g_dates(qs):
    f, pg, n = qs.get("f", ["diff"])[0], int(qs.get("p", ["0"])[0]), int(qs.get("n", ["40"])[0])
    allr = ip_date_rows("all")
    cnt = defaultdict(int)
    for r in allr:
        cnt[r["cat"]] += 1
    cnt["manual"] = sum(1 for r in allr if r["s"] == "직접 입력")
    sel = [r for r in allr if f == "all" or r["cat"] == f or (f == "manual" and r["s"] == "직접 입력")]
    page = sel[pg * n:(pg + 1) * n]
    _neighbors(page)
    return dict(rows=page, total=len(sel), counts=dict(cnt), win=(os.name == "nt"))


def _neighbors(rows):
    """날짜 없음·추정 행에, 같은 폴더에서 이름 순서로 앞·뒤에 있는 '날짜가 믿을 만한' 사진의 날짜를 힌트로 붙임 (IMG_1234 → IMG_1233/1235)"""
    import bisect
    need = [r for r in rows if r["cat"] in ("none", "est")]
    if not need:
        return
    dirs = {os.path.dirname(r["p"]) for r in need}
    idx = defaultdict(list)
    for f in IP["files"].values():
        if f["dir"] in dirs:
            t, how, ok = ip_ts(f)
            if ok and t:
                idx[f["dir"]].append((f["name"].lower(), f["name"], t))
    for v in idx.values():
        v.sort()
    for r in need:
        d, nm = os.path.dirname(r["p"]), os.path.basename(r["p"]).lower()
        v = idx.get(d, [])
        i = bisect.bisect_left([x[0] for x in v], nm)
        r["nb"] = dict(prev=[v[i - 1][1], v[i - 1][2]] if i > 0 else None, next=[v[i][1], v[i][2]] if i < len(v) else None)


def g_none_csv(qs):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["경로", "출처 판정", "메모"])
    for r in ip_date_rows("none"):
        w.writerow([r["p"], SRC_LABEL.get(r["src"], ""), r["why"]])
    return 200, buf.getvalue().encode("utf-8-sig"), "text/csv", {"Content-Disposition": "attachment; filename=iphone_no_date.csv"}


def _placeholder(label):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="160" height="120"><rect width="160" height="120" fill="#e8ebf2"/>'
           f'<text x="80" y="66" font-size="20" text-anchor="middle" fill="#667085" font-family="sans-serif">{label}</text></svg>')
    return 200, svg.encode("utf-8"), "image/svg+xml", {"Cache-Control": "max-age=600"}


def _video_frame(p, size):
    """영상의 한 장면을 JPEG 로 (ffmpeg 가 설치돼 있을 때만). 없거나 실패하면 None → 화면이 영상 태그로 대신 보여 줌"""
    if p in _VFRAME:
        return _VFRAME[p]
    ff = shutil.which("ffmpeg")
    if not ff:
        return None
    data = None
    try:
        for ss in ("1", "0"):                    # 1초 지점 → 1초보다 짧은 영상이면 첫 장면
            r = subprocess.run([ff, "-v", "error", "-ss", ss, "-i", str(p), "-frames:v", "1",
                                "-vf", f"scale='min({size},iw)':-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                               capture_output=True, timeout=25)
            if r.returncode == 0 and r.stdout:
                data = r.stdout
                break
    except Exception:
        data = None
    if len(_VFRAME) > 400:
        _VFRAME.clear()
    _VFRAME[p] = data
    return data


def g_thumb(qs):
    p = qs.get("p", [""])[0]
    r = IP["files"].get(p)
    if not r:
        return 404, b"not found", "text/plain", {}
    if r["kind"] == "video":
        fr = _video_frame(p, 240)
        if fr:
            return 200, fr, "image/jpeg", {"Cache-Control": "max-age=3600"}
        return _placeholder("🎞 " + r["ext"][1:].upper())
    if (r["ext"] in HEIC_EXT and not HEIF_OK) or Image is None:
        return _placeholder("HEIC" if r["ext"] in HEIC_EXT else "사진")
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
        return _placeholder("미리보기 불가")


def g_raw(qs):
    """원본 사진·영상 보내기 — 검사한 파일 목록에 있는 것만. 영상은 Range(이어 받기)를 지원해야 브라우저에서 재생·탐색이 됩니다."""
    p = qs.get("p", [""])[0]
    r = IP["files"].get(p)
    if not r or not os.path.isfile(p):
        return 404, "파일을 찾을 수 없습니다. 다시 검사해 주세요.", "text/plain", None
    ext = r["ext"]
    if ext in HEIC_EXT:                              # 브라우저가 못 여는 형식: pillow-heif 가 있으면 JPEG 로 바꿔 보여 줌
        if not HEIF_OK or Image is None:
            return 415, "HEIC 는 pillow-heif 가 있어야 볼 수 있습니다:  py -m pip install pillow-heif", "text/plain", None
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
            im.thumbnail((1800, 1800))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=88)
            return 200, buf.getvalue(), "image/jpeg", {"Cache-Control": "max-age=300"}
        except Exception as e:
            return 415, f"HEIC 를 열지 못했습니다: {e}", "text/plain", None
    ct = mimetypes.guess_type(p)[0] or "application/octet-stream"
    size = os.path.getsize(p)
    rng = (getattr(REQ, "headers", None) or {}).get("Range", "") if hasattr(REQ, "headers") else ""
    m = re.match(r"bytes=(\d*)-(\d*)$", rng or "")
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            a = int(m.group(1))
            b = int(m.group(2)) if m.group(2) else size - 1
        else:                                        # bytes=-N : 끝에서 N바이트 (MOV 는 정보가 파일 끝에 있는 경우가 많음)
            a, b = max(0, size - int(m.group(2))), size - 1
        b = min(b, size - 1, a + RANGE_CHUNK - 1)
        if a >= size or a > b:
            return 416, "range", "text/plain", {"Content-Range": f"bytes */{size}"}
        with open(p, "rb") as fh:
            fh.seek(a)
            data = fh.read(b - a + 1)
        return 206, data, ct, {"Content-Range": f"bytes {a}-{b}/{size}", "Accept-Ranges": "bytes"}
    if size > RANGE_CHUNK and ct.startswith("video/"):   # 범위 없이 큰 영상을 달라고 하면 앞부분만 (206)
        with open(p, "rb") as fh:
            data = fh.read(RANGE_CHUNK)
        return 206, data, ct, {"Content-Range": f"bytes 0-{len(data) - 1}/{size}", "Accept-Ranges": "bytes"}
    with open(p, "rb") as fh:
        return 200, fh.read(), ct, {"Accept-Ranges": "bytes", "Cache-Control": "max-age=300"}


def p_reveal(body):
    """탐색기에서 이 파일 위치를 열기 (검사한 파일만) — 브라우저가 못 재생하는 영상(아이폰 HEVC 등)을 기본 플레이어로 열 때"""
    p = str(body.get("p", ""))
    if p not in IP["files"] or not os.path.exists(p):
        return dict(ok=False, error="파일을 찾을 수 없습니다. 다시 검사해 주세요.")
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


def p_apply(body):
    return ip_apply_start(body)


def p_date_apply(body):
    return ip_date_apply_start(body)


def p_date_set(body):
    return ip_date_set(body)


def p_organize(body):
    return ip_organize_start(body)


def on_config(first, changed):
    if changed:
        IP.update(files={}, groups=[], match_done=False)
