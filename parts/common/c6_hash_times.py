# [parts/common/c6_hash_times.py] 파일 내용 해시(캐시)·파일 날짜 설정/되돌리기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ------------------------------------------------------------ 파일 내용 해시 (두 엔진이 함께 씀)
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


SHA_FILE = Path(__file__).with_name("takeout_sha_cache.json")   # 파일 전체 해시 캐시 (같은 파일을 다시 읽지 않기 위함)
SHA_CACHE = {}
_sha_loaded = False


def sha_cache_load():
    """해시 캐시 파일을 (처음 한 번만) 읽어 둔다. 스레드 여러 개가 동시에 불러도 안전."""
    global _sha_loaded
    with LOCK:
        if not _sha_loaded:
            _sha_loaded = True
            try:
                SHA_CACHE.update(json.loads(SHA_FILE.read_text(encoding="utf-8")))
            except Exception:
                pass


def sha_cached(p):
    sha_cache_load()
    try:
        st = p.stat()
    except Exception:
        return sha(p)
    c = SHA_CACHE.get(str(p))
    if c and c[0] == st.st_mtime and c[1] == st.st_size:
        return c[2]
    v = sha(p)
    SHA_CACHE[str(p)] = [st.st_mtime, st.st_size, v]
    return v


def save_sha_cache():
    try:
        SHA_FILE.write_text(json.dumps(SHA_CACHE), encoding="utf-8")
    except Exception:
        pass


# ------------------------------------------------------------ 파일 날짜(만든 날짜/수정한 날짜) 되돌리기용
def _birth(st):
    b = getattr(st, "st_birthtime", None)
    if b is not None:
        return b
    return st.st_ctime if os.name == "nt" else None


def _set_times(p, ctime=None, mtime=None):
    """수정한 날짜는 어디서나, 만든 날짜는 Windows 에서만 바꿀 수 있음"""
    p = str(p)
    if mtime is not None:
        st = os.stat(p)
        os.utime(p, (st.st_atime, mtime))
    if ctime is not None:
        if os.name != "nt":
            raise OSError("이 운영체제에서는 파일 만든 날짜를 바꿀 수 없습니다")
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        k32.CreateFileW.restype = wintypes.HANDLE
        h = k32.CreateFileW(p, 0x100, 7, None, 3, 0x02000000, None)   # FILE_WRITE_ATTRIBUTES, 공유 허용, 기존 파일
        if not h or h == ctypes.c_void_p(-1).value:
            raise OSError("파일을 열 수 없습니다")
        try:
            t = int((ctime + 11644473600) * 10000000)
            ft = wintypes.FILETIME(t & 0xFFFFFFFF, t >> 32)
            if not k32.SetFileTime(h, ctypes.byref(ft), None, None):
                raise OSError("파일 만든 날짜를 바꾸지 못했습니다")
        finally:
            k32.CloseHandle(h)
