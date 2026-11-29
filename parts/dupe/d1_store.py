# [parts/dupe/d1_store.py] 검사 결과 저장/불러오기·폴더 우선순위
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ===============================================================
# 3. 중복 / 비슷한 사진 찾기
# ===============================================================

CACHE = Path(__file__).with_name("takeout_hash_cache.json")
GROUPS = []
GROUPS_LOCK = threading.Lock()
DUP_FILE = Path(__file__).with_name("takeout_dupe_groups.json")   # 중복 검사 결과 저장 파일
GROUPS_META = {}                                                   # 검사 시각/기준 (화면 안내용)
PENDING = []   # 아직 그룹으로 만들지 않은 중복 후보: [[ [경로, 가로, 세로, 용량], ... ], ...]


def save_dup_groups():
    """검사 결과(그룹)를 파일로 저장 - 프로그램을 껐다 켜도 이어서 작업하기 위함"""
    if not opt("dup_save"):
        return
    try:
        with GROUPS_LOCK:
            GROUPS_META["saved_at"] = time.strftime("%Y-%m-%d %H:%M")
            text = json.dumps(dict(version=1, root=str(C.ROOT), saved_at=GROUPS_META["saved_at"],
                                   threshold=GROUPS_META.get("threshold"), groups=GROUPS,
                                   pending=PENDING), ensure_ascii=False)
        tmp = DUP_FILE.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(DUP_FILE)
    except Exception:
        pass


def load_dup_groups():
    """저장된 검사 결과를 불러옴. 사진 폴더가 달라졌거나, 이미 없어진 사진은 걸러냄"""
    if not opt("dup_save") or not DUP_FILE.exists():
        return 0
    try:
        d = json.loads(DUP_FILE.read_text(encoding="utf-8"))
        if d.get("root") != str(C.ROOT):
            return 0
        key, groups = _member_key(), []
        for g in d["groups"]:
            mem = []
            for m in g["members"]:
                if m.get("status") == "삭제됨" or not Path(m["path"]).exists():
                    continue
                m["status"] = ""
                mem.append(m)
            if len(mem) > 1:
                mem.sort(key=key)
                g["members"] = mem
                _mark_keep(g)
                g["id"] = len(groups)
                groups.append(g)
        with GROUPS_LOCK:
            GROUPS[:] = groups
        PENDING[:] = [g for g in (d.get("pending") or []) if isinstance(g, list) and len(g) > 1]
        GROUPS_META.update(saved_at=d.get("saved_at", ""), threshold=d.get("threshold"))
        return len(groups)
    except Exception:
        return 0


DUP_FOLDER_ORDER = []   # 중복 사진 폴더 우선순위 (위에 있을수록 먼저 남김). takeout_settings.json 의 "dup_folder_order"


def _dup_prio():
    idx = {p: i for i, p in enumerate(DUP_FOLDER_ORDER)}
    n = len(idx)
    return lambda d: idx.get(d, n)


def _member_key():
    """그룹 안 정렬 기준. 폴더 우선순위가 있으면 그것이 가장 먼저, 같은 폴더면 화질(해상도·용량) 순"""
    prio, has = _dup_prio(), bool(DUP_FOLDER_ORDER)
    return lambda m: ((prio(m["dir"]) if has else 0), -(m["w"] * m["h"]), -m["size"], m["rank"], m["path"])


def _mark_keep(g):
    first = True
    for m in g["members"]:
        live = not m.get("status")
        m["keep"] = bool(live and first)
        if live:
            first = False


def dup_folders(default=False):
    """중복이 발견된 모든 폴더 (우선순위 순) - 화면의 '폴더 우선순위' 목록용"""
    cnt, rk = defaultdict(int), {}
    with GROUPS_LOCK:
        for g in GROUPS:
            live = [m for m in g["members"] if m.get("status") != "삭제됨"]
            if len(live) > 1:
                for m in live:
                    cnt[m["dir"]] += 1
                    rk[m["dir"]] = m["rank"]
    prio = _dup_prio() if (DUP_FOLDER_ORDER and not default) else (lambda d: 0)
    out = []
    for d in sorted(cnt, key=lambda d: (prio(d), rk[d], d.lower())):
        try:
            rel = str(Path(d).relative_to(C.ROOT))
        except Exception:
            rel = d
        out.append(dict(dir=d, rel=rel, n=cnt[d]))
    return out


def set_dup_folder_order(order):
    """폴더 우선순위를 저장하고, 이미 찾은 모든 그룹의 '유지할 사진'을 그 기준으로 다시 정함. 빈 목록이면 초기화"""
    global DUP_FOLDER_ORDER
    if JOB["running"]:
        return "다른 작업이 진행 중입니다."
    names = []
    for d in order if isinstance(order, list) else []:
        if isinstance(d, str) and d and d not in names:
            names.append(d)
    DUP_FOLDER_ORDER[:] = names
    _write_settings(dict(dup_folder_order=names))
    key = _member_key()
    with GROUPS_LOCK:
        for g in GROUPS:
            g["members"].sort(key=key)
            _mark_keep(g)
    save_dup_groups()
    return ""
