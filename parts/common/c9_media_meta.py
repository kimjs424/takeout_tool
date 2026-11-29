# [parts/common/c9_media_meta.py] 사진·동영상 파일 '안'에 들어 있는 촬영 정보 읽기 (HEIC·MOV·MP4 포함, 추가 프로그램 불필요)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
#
# 아이폰 사진(HEIC)과 동영상(MOV)은 Pillow 만으로는 촬영일을 못 읽습니다. 여기서는 파일 구조(ISO 박스)를 직접 읽어
#   · HEIC: EXIF(촬영일·카메라 제조사/모델·밀리초·시간대) + 가로세로 크기
#   · MOV/MP4: 애플 촬영시각(시간대 포함) · 제조사/모델 · 라이브포토 짝 번호 · 영상 기록시각 · 가로세로 크기
# 를 읽습니다. 사진 내용을 해석(디코딩)하지 않으므로 빠릅니다. pillow-heif 가 설치돼 있으면 HEIC 미리보기·지문도 자동으로 켜집니다.
import struct as _struct

try:
    import pillow_heif as _pheif
    _pheif.register_heif_opener()
    HEIF_OK = True
except Exception:
    HEIF_OK = False

HEIC_EXT = {".heic", ".heif"}
VIDEO_META_EXT = {".mov", ".mp4", ".m4v", ".3gp"}
PIL_META_EXT = {".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".png"}
META_EXT = HEIC_EXT | VIDEO_META_EXT
_QT_EPOCH = 2082844800          # 1904-01-01 ~ 1970-01-01 (초)


def _u(b):
    return int.from_bytes(b, "big") if b else 0


def _file_boxes(f, start, end):
    i = start
    while i + 8 <= end:
        f.seek(i)
        h = f.read(16)
        if len(h) < 8:
            return
        size, typ = _struct.unpack(">I4s", h[:8])
        hdr = 8
        if size == 1:
            if len(h) < 16:
                return
            size, hdr = _struct.unpack(">Q", h[8:16])[0], 16
        elif size == 0:
            size = end - i
        if size < hdr:
            return
        yield typ, i + hdr, min(i + size, end)
        i += size


def _mem_boxes(buf, start=0, end=None):
    end = len(buf) if end is None else end
    i = start
    while i + 8 <= end:
        size, typ = _struct.unpack(">I4s", buf[i:i + 8])
        hdr = 8
        if size == 1:
            if i + 16 > end:
                return
            size, hdr = _struct.unpack(">Q", buf[i + 8:i + 16])[0], 16
        elif size == 0:
            size = end - i
        if size < hdr:
            return
        yield typ, i + hdr, min(i + size, end)
        i += size


def _top_payload(path, want, cap=64 << 20):
    """파일 맨 위 단계에서 want 박스를 찾아 내용을 통째로 읽음 (동영상 본문은 읽지 않음)"""
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        for typ, s, e in _file_boxes(f, 0, size):
            if typ == want:
                if e - s > cap:
                    return None
                f.seek(s)
                return f.read(e - s)
    return None


def _parse_exif_dt(v, off):
    try:
        dt = datetime.strptime(str(v).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    if dt.year < 1990:
        return None
    if off:
        try:
            from datetime import timedelta, timezone
            s = str(off).strip()
            sign = -1 if s.startswith("-") else 1
            hh, mm = s.lstrip("+-").split(":")
            return dt.replace(tzinfo=timezone(sign * timedelta(hours=int(hh), minutes=int(mm)))).timestamp()
        except Exception:
            pass
    return dt.timestamp()


def _fill_exif(m, ex):
    ifd = ex.get_ifd(0x8769) if hasattr(ex, "get_ifd") else {}
    clean = lambda x: str(x or "").replace("\x00", "").strip()
    m["make"], m["model"] = clean(ex.get(271)), clean(ex.get(272))
    v = ifd.get(36867) or ifd.get(36868) or ex.get(306)
    t = _parse_exif_dt(v, ifd.get(36881)) if v else None
    if t:
        m["ts"], m["ts_src"] = t, "exif"
    sub = ifd.get(37521)
    m["sub"] = clean(sub) or None
    m["exif"] = bool(m["make"] or m["model"] or t)


def _fill_pil(m, p):
    with Image.open(p) as im:
        m["w"], m["h"] = im.size
        _fill_exif(m, im.getexif())


def _fill_heic(m, p):
    body = _top_payload(p, b"meta", 32 << 20)
    exif_bytes = None
    if body:
        body = body[4:]                       # FullBox 머리
        items, locs, best = {}, {}, (0, 0)
        with open(p, "rb") as f:
            for typ, s, e in _mem_boxes(body):
                if typ == b"iinf":
                    ver, q = body[s], s + 4
                    q += 2 if ver == 0 else 4
                    for t2, s2, e2 in _mem_boxes(body, q, e):
                        if t2 != b"infe" or body[s2] < 2:
                            continue
                        v, r = body[s2], s2 + 4
                        iid = _u(body[r:r + (2 if v == 2 else 4)])
                        r += 2 if v == 2 else 4
                        items[iid] = body[r + 2:r + 6]
                elif typ == b"iloc":
                    ver, q = body[s], s + 4
                    osz, lsz = body[q] >> 4, body[q] & 15
                    bsz, isz = body[q + 1] >> 4, (body[q + 1] & 15 if ver in (1, 2) else 0)
                    q += 2
                    cnt = _u(body[q:q + (2 if ver < 2 else 4)])
                    q += 2 if ver < 2 else 4
                    for _ in range(cnt):
                        iid = _u(body[q:q + (2 if ver < 2 else 4)])
                        q += 2 if ver < 2 else 4
                        method = 0
                        if ver in (1, 2):
                            method, q = _u(body[q:q + 2]) & 15, q + 2
                        q += 2
                        base, q = _u(body[q:q + bsz]), q + bsz
                        ec, q = _u(body[q:q + 2]), q + 2
                        ex = []
                        for _ in range(ec):
                            if ver in (1, 2) and isz:
                                q += isz
                            off, q = _u(body[q:q + osz]), q + osz
                            ln, q = _u(body[q:q + lsz]), q + lsz
                            ex.append((off, ln))
                        locs[iid] = (method, base, ex)
                elif typ == b"iprp":
                    for t2, s2, e2 in _mem_boxes(body, s, e):
                        if t2 == b"ipco":
                            for t3, s3, e3 in _mem_boxes(body, s2, e2):
                                if t3 == b"ispe" and e3 - s3 >= 12:
                                    w, h = _struct.unpack(">II", body[s3 + 4:s3 + 12])
                                    if w * h > best[0] * best[1]:
                                        best = (w, h)
            m["w"], m["h"] = best
            eid = next((i for i, t in items.items() if t == b"Exif"), None)
            if eid is not None and eid in locs and locs[eid][0] == 0:
                _method, base, ex = locs[eid]
                data = b""
                for off, ln in ex:
                    f.seek(base + off)
                    data += f.read(min(ln, 4 << 20))
                if len(data) > 8:
                    skip = _struct.unpack(">I", data[:4])[0]
                    exif_bytes = data[4 + skip:]
    if exif_bytes and Image is not None:
        ex = Image.Exif()
        ex.load(b"Exif\x00\x00" + exif_bytes)
        _fill_exif(m, ex)
    if (not m["w"] or not m["ts"]) and HEIF_OK and Image is not None:   # pillow-heif 가 있으면 보충
        try:
            _fill_pil(m, p)
        except Exception:
            pass


def _fill_video(m, p):
    mb = _top_payload(p, b"moov")
    if not mb:
        return
    mv = None
    for typ, s, e in _mem_boxes(mb):
        if typ == b"mvhd":
            ct = _u(mb[s + 4:s + 12]) if mb[s] == 1 else _u(mb[s + 4:s + 8])
            if ct > _QT_EPOCH + 631152000:          # 1990년 이후만 인정 (0·1904 년은 기록 없음)
                mv = float(ct - _QT_EPOCH)
        elif typ == b"trak" and not m["w"]:
            for t2, s2, e2 in _mem_boxes(mb, s, e):
                if t2 == b"tkhd":
                    o = s2 + (88 if mb[s2] == 1 else 76)
                    if o + 8 <= e2:
                        w, h = _u(mb[o:o + 4]) >> 16, _u(mb[o + 4:o + 8]) >> 16
                        if w and h:
                            m["w"], m["h"] = w, h
        elif typ == b"meta":
            c0 = s if mb[s + 4:s + 8] in (b"hdlr", b"keys", b"ilst", b"xml ", b"free") else s + 4
            keys, vals = [], {}
            for t2, s2, e2 in _mem_boxes(mb, c0, e):
                if t2 == b"keys":
                    q = s2 + 4
                    n = _u(mb[q:q + 4])
                    q += 4
                    for _ in range(n):
                        sz = _u(mb[q:q + 4])
                        if sz < 8:
                            break
                        keys.append(mb[q + 8:q + sz].decode("utf-8", "replace"))
                        q += sz
                elif t2 == b"ilst":
                    for t3, s3, e3 in _mem_boxes(mb, s2, e2):
                        idx = _u(t3)
                        for t4, s4, e4 in _mem_boxes(mb, s3, e3):
                            if t4 == b"data":
                                vals[idx] = mb[s4 + 8:e4].decode("utf-8", "replace").strip("\x00 ")
            kv = {keys[i - 1]: v for i, v in vals.items() if 1 <= i <= len(keys)}
            m["make"] = kv.get("com.apple.quicktime.make", m["make"])
            m["model"] = kv.get("com.apple.quicktime.model", m["model"])
            m["cid"] = kv.get("com.apple.quicktime.content.identifier", m["cid"])
            cd = kv.get("com.apple.quicktime.creationdate")
            if cd:
                for f_ in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z"):
                    try:
                        m["ts"], m["ts_src"] = datetime.strptime(cd.replace("Z", "+0000"), f_).timestamp(), "quicktime"
                        break
                    except ValueError:
                        continue
    m["exif"] = bool(m["make"] or m["model"] or m["ts_src"] == "quicktime")
    if not m["ts"] and mv:
        m["ts"], m["ts_src"] = mv, "mvhd"       # 애플 촬영시각이 없을 때만: 영상 파일 기록시각 (UTC 초 → 그대로 시각으로 씀)


def media_meta(path):
    """파일 안의 촬영 정보. 못 읽는 항목은 비어 있음(예외를 내지 않음).
    돌려주는 값: ts(초, 없으면 None) · ts_src('exif'|'quicktime'|'mvhd') · make · model · w · h · sub(밀리초 글자) · cid(라이브포토 짝 번호) · exif(카메라 정보가 있는가)"""
    p = Path(path)
    ext = p.suffix.lower()
    m = dict(ts=None, ts_src="", make="", model="", w=0, h=0, sub=None, cid="", exif=False)
    try:
        if ext in HEIC_EXT:
            _fill_heic(m, p)
        elif ext in VIDEO_META_EXT:
            _fill_video(m, p)
        elif ext in PIL_META_EXT and Image is not None:
            _fill_pil(m, p)
    except Exception:
        pass
    return m


def media_ts(path):
    return media_meta(path)["ts"]
