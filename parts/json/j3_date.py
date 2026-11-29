# [parts/json/j3_date.py] 촬영 날짜로 파일 날짜(만든/수정) 맞추기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ------------------------------------------------------------ 촬영 날짜로 파일 날짜(만든 날짜/수정한 날짜) 맞추기
DATE = dict(rows=[], root="", tol=5, order=0)
MEDIA_EXTRA = {".heic", ".heif", ".mp4", ".mov", ".avi", ".mkv", ".3gp", ".m4v", ".mpg", ".mpeg", ".wmv", ".dng", ".raw"}
NAME_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})[-_.]?(\d{2})[-_.]?(\d{2})(?:[-_ T.]*(\d{2})[-_.:]?(\d{2})[-_.:]?(\d{2}))?(?!\d)")


def _name_date(name):
    m = NAME_RE.search(name)
    if not m:
        return None
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    hh, mi, ss = (int(m[4]), int(m[5]), int(m[6])) if m[4] else (12, 0, 0)
    try:
        dt = datetime(y, mo, d, hh, mi, ss)
    except ValueError:
        return None
    if dt.timestamp() > time.time() + 86400:
        return None
    return dt.timestamp(), ("파일명" if m[4] else "파일명(날짜만)")


def _exif_date(p):
    if Image is None:
        return None
    try:
        with Image.open(p) as im:
            ex = im.getexif()
            ifd = ex.get_ifd(0x8769) if hasattr(ex, "get_ifd") else {}
            v = ifd.get(36867) or ifd.get(36868) or ex.get(306)
            off = ifd.get(36881)
    except Exception:
        return None
    if not v:
        return None
    try:
        dt = datetime.strptime(str(v).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    if dt.year < 1900:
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


def _json_date(jp):
    try:
        d = json.loads(Path(jp).read_text(encoding="utf-8"))
        ts = int(d["photoTakenTime"]["timestamp"])
        return float(ts) if ts > 0 else None
    except Exception:
        return None


EXIF_EXT = {".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".png"}


def _find_json(jmap, longj, name):
    """사진 이름에 맞는 json 이름 찾기. 구글은 긴 json 이름을 잘라 저장하므로, 잘린 json(40자 이상)은 앞부분 일치로도 찾는다"""
    keys = image_keys(name)
    for k in keys:
        if k in jmap:
            return jmap[k]
    for k in keys:
        for jk, jn in longj:
            if k.startswith(jk):
                return jn
    return None


def _date_plan_work(root, recursive, order_i, use_name, tol, fb_i=0):
    try:
        order = ["json", "exif"] if order_i == 0 else ["exif", "json"]
        media_ext = img_ext() | MEDIA_EXTRA
        skipset = skip_json()
        rows, n = [], 0
        walker = os.walk(root) if recursive else [(root, [], os.listdir(root))]
        for dp, _dn, fn in walker:
            jmap = {json_key(x): x for x in fn if x.lower().endswith(".json")}
            longj = [(k, v) for k, v in jmap.items() if len(k) >= 40]
            for name in sorted(fn):
                ext = os.path.splitext(name)[1].lower()
                if ext not in media_ext or name.lower() in skipset:
                    continue
                n += 1
                if n % 100 == 0:
                    job_set(phase=f"촬영 날짜 확인 중 · {n:,}개")
                p = Path(dp) / name
                try:
                    st = p.stat()
                except OSError:
                    continue
                c = _birth(st)
                target, how, tried = None, "", {}
                jn = _find_json(jmap, longj, name) if "json" in order else None
                for kind in order + (["name"] if use_name else []):
                    t = None
                    if kind == "json":
                        if not jn:
                            tried["json"] = "json 없는 사진"
                        else:
                            t = _json_date(Path(dp) / jn)
                            tried["json"] = "" if t else "json에 촬영시각 없음"
                        if t:
                            target, how = t, "json"
                    elif kind == "exif":
                        if Image is None:
                            tried["exif"] = "Pillow 없음"
                        elif ext not in EXIF_EXT and ext not in META_EXT:
                            tried["exif"] = "EXIF 미지원 형식"
                        else:
                            t = _exif_date(p) if ext in EXIF_EXT else media_ts(p)   # HEIC·MOV 등은 v16 의 파일 구조 읽기
                            tried["exif"] = "" if t else "EXIF 없음"
                        if t:
                            target, how = t, "EXIF"
                    else:
                        r = _name_date(name)
                        tried["name"] = "" if r else "파일명에 날짜 없음"
                        if r:
                            target, how = r
                    if target:
                        break
                why = ""
                if target is None:
                    why = " · ".join(v for v in tried.values() if v) + ("" if use_name else " · 파일명 미사용")
                    if fb_i == 1:
                        target, how = min(x for x in (st.st_mtime, c) if x is not None), "파일 날짜(이른 쪽)"
                    elif fb_i == 2:
                        rel = Path(dp).relative_to(root).parts
                        y = next((year_of(x) for x in list(reversed(rel)) + [Path(root).name] if year_of(x)), None)
                        if y:
                            target, how = datetime(int(y), 1, 1, 12, 0, 0).timestamp(), "폴더 연도"
                rows.append(dict(p=str(p), t=target, s=how, why=why, m=st.st_mtime, c=c, jp=(str(Path(dp) / jn) if jn else ""),
                                 dm=bool(target and abs(st.st_mtime - target) > tol),
                                 dc=bool(target and c is not None and abs(c - target) > tol)))
        DATE.update(rows=rows, root=root, tol=tol, order=order_i)
        s = date_summary()
        job_end(msg=f"확인 완료: {s['total']:,}개 중 촬영일과 다른 파일 {s['diff']:,}개 · 촬영일을 못 찾은 파일 {s['none']:,}개")
    except Exception as e:
        job_end(error=str(e))


def date_summary():
    rows = DATE["rows"]
    src = defaultdict(int)
    for r in rows:
        src[r["s"] or "없음"] += 1
    why, ext = defaultdict(int), defaultdict(int)
    for r in rows:
        if r["t"] is None:
            why[r["why"] or "알 수 없음"] += 1
            ext[os.path.splitext(r["p"])[1].lower() or "(없음)"] += 1
    top = lambda d: sorted(d.items(), key=lambda kv: -kv[1])[:8]
    return dict(root=DATE["root"], total=len(rows), diff=sum(1 for r in rows if (r["dm"] or r["dc"]) and not _hold(r)), gap9=sum(1 for r in rows if _g9(r)), nojson=mkj_nojson(), fy=sum(1 for r in rows if _fy_bad(r) and r["p"] not in g9_dec()), tz=sum(1 for r in rows if _tz(r) is not None and r["p"] not in g9_dec()),
                none=sum(1 for r in rows if r["t"] is None), src=dict(src), why=top(why), ext=top(ext),
                ok=sum(1 for r in rows if r["t"] is not None and not (r["dm"] or r["dc"])),
                win=(os.name == "nt"))


def date_plan_start(body):
    root = str(body.get("root", "")).strip().strip('"')
    if not Path(root).is_dir():
        return "대상 폴더를 올바르게 지정하세요."
    order_i = 1 if body.get("order") == DATE_ORDERS[1] else 0
    try:
        tol = max(0, min(3600, int(body.get("tol", 5))))
    except (TypeError, ValueError):
        tol = 5
    if not job_begin("date-plan", "촬영 날짜 확인 중", indeterminate=True):
        return "다른 작업이 진행 중입니다."
    DATE["rows"] = []
    _write_settings(dict(date_last=dict(root=root)))
    fb_i = DATE_FALLBACKS.index(body.get("fallback")) if body.get("fallback") in DATE_FALLBACKS else 0
    threading.Thread(target=_date_plan_work, args=(root, bool(body.get("recursive")), order_i,
                                                  bool(body.get("use_name")), tol, fb_i), daemon=True).start()
    return ""


def date_apply_start(want_m, want_c):
    todo = [r for r in DATE["rows"] if ((want_m and r["dm"]) or (want_c and r["dc"] and r["c"] is not None)) and not _hold(r)]
    if not todo:
        return "none"
    if not job_begin("date", "파일 날짜 맞추는 중", total=len(todo)):
        return False
    fmt_ts = lambda t: "-" if t is None else datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")

    def work():
        b = Batch("날짜 맞추기")
        ok = fail = 0
        try:
            for n, r in enumerate(todo, 1):
                set_m = want_m and r["dm"]
                set_c = want_c and r["dc"] and r["c"] is not None
                try:
                    _set_times(r["p"], r["t"] if set_c else None, r["t"] if set_m else None)
                    e = b.rec("날짜 변경", r["p"], "", msg="촬영 " + fmt_ts(r["t"]) + " (" + r["s"] + ")"
                              + (" · 수정 " + fmt_ts(r["m"]) if set_m else "") + (" · 만듦 " + fmt_ts(r["c"]) if set_c else ""))
                    e["old"] = [r["c"] if set_c else None, r["m"] if set_m else None]
                    if set_m:
                        r["m"], r["dm"] = r["t"], False
                    if set_c:
                        r["c"], r["dc"] = r["t"], False
                    ok += 1
                except Exception as ex:
                    b.rec("날짜 변경", r["p"], "", ok=False, msg=str(ex))
                    fail += 1
                if n % 20 == 0 or n == len(todo):
                    job_set(done=n, ok=ok, fail=fail)
            b.finish()
            job_end(msg=f"파일 날짜 {ok:,}건 맞춤" + (f", 실패 {fail:,}건" if fail else ""))
        except Exception as ex:
            b.finish()
            job_end(error=str(ex))

    threading.Thread(target=work, daemon=True).start()
    return True
