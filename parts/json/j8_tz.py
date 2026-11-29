# [parts/json/j8_tz.py] 시차(해외 촬영) — json(한국 시각)과 파일 날짜가 1~14시간(9시간 제외) 딱 떨어지게 어긋난 사진
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
#
# 해외에서 찍은 사진은 파일 날짜가 그 나라의 현지 시각으로, json 은 같은 순간을 한국 시각으로 남아 있어 시차만큼 어긋납니다.
# 파일이 틀린 것이 아니므로 일괄 맞추기에서 빼고, 기본은 '현지 시각 유지'(파일 그대로)로 결정합니다.

TZ_MIN, TZ_MAX, TZ_SLACK = 3600, 14 * 3600, 120


def _tz(r):
    """시차로 보이는 줄이면 (파일-촬영) 초를 15분 단위로 맞춰 돌려줌, 아니면 None"""
    t, m = r.get("t"), r.get("m")
    if t is None or m is None or _g9(r):
        return None
    d = m - t
    a = abs(d)
    if a < TZ_MIN - TZ_SLACK or a > TZ_MAX + TZ_SLACK:
        return None
    rem = a % 900
    if min(rem, 900 - rem) > TZ_SLACK:
        return None
    return int(round(d / 900) * 900)


def _tz_text(d):
    off = 9 + d / 3600                       # 파일 시각이 가리키는 현지 시간대(UTC 기준)
    h = int(abs(off))
    mm = int(round((abs(off) - h) * 60))
    return "UTC" + ("+" if off >= 0 else "-") + str(h) + (f":{mm:02d}" if mm else "")


def tz_rows():
    dec = g9_dec()
    return [r for r in DATE["rows"] if _tz(r) is not None and r["p"] not in dec]


def g_date_tz(qs):
    pg, n = int(qs.get("p", ["0"])[0]), int(qs.get("n", ["40"])[0])
    rows = tz_rows()
    out = [dict(p=r["p"], t=r["t"], s=r["s"], m=r["m"], c=r["c"], tz=_tz_text(_tz(r)), d=_tz(r)) for r in rows[pg * n:(pg + 1) * n]]
    return dict(rows=out, total=len(rows))


def p_date_tz_apply(body):
    """mode: keep = 현지 시각 유지(파일 그대로, 결정만 기록) / kst = 한국 시각으로 맞춤(파일 날짜를 촬영 날짜로)"""
    mode = body.get("mode")
    if mode not in ("keep", "kst"):
        return dict(ok=False, error="처리 방식이 없습니다.")
    rows = tz_rows()
    if not body.get("all"):
        want = set(str(x) for x in body.get("items", []))
        rows = [r for r in rows if r["p"] in want]
    elif mode == "kst":
        return dict(ok=False, error="한국 시각으로 맞춤은 줄마다 하세요.")
    if not rows:
        return dict(ok=False, error="결정할 사진이 없습니다.")
    dec = g9_dec()
    if mode == "keep":
        for r in rows:
            dec[r["p"]] = "file"
        _g9_save(GAP9_FILE, dec)
        return dict(ok=True, applied=len(rows))
    want_m, want_c = bool(body.get("m")), bool(body.get("c"))
    if not (want_m or want_c):
        return dict(ok=False, error="바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.")
    b = Batch("날짜 맞추기(시차 · 한국 시각)")
    ok, fail = _g9_apply_rows(rows, want_m, want_c, b)
    b.finish()
    return dict(ok=True, applied=ok, failed=fail)
