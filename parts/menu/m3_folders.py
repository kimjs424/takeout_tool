# [parts/menu/m3_folders.py] 폴더설정(사진 폴더·확인 순서)·폴더 찾아보기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ===============================================================
# 폴더설정
# ===============================================================
def load_settings():
    """저장된 설정(폴더 + 환경설정)이 있으면 기본값 대신 사용"""
    d = _read_settings()
    try:
        if d.get("root"):
            C.ROOT = Path(d["root"])
            C.ORDER = [str(x) for x in d.get("order", [])]
    except Exception:
        pass
    load_options(d.get("options"))


def subfolders(root):
    try:
        return sorted((p.name for p in Path(root).iterdir() if p.is_dir() and p.name != opt("trash_name")),
                      key=str.lower)
    except Exception:
        return []


def settings_info(root_str=""):
    """화면에 보여줄 폴더 목록 (순서대로, on=검사 대상)"""
    root = Path(root_str.strip().strip('"')) if root_str.strip() else C.ROOT
    exists = root.is_dir()
    subs = subfolders(root) if exists else []
    if root == C.ROOT:
        items = [dict(name=o, on=True, exists=o in subs) for o in C.ORDER]
        items += [dict(name=n, on=False, exists=True) for n in subs if n not in C.ORDER]
    else:  # 다른 폴더를 미리보기: 같은 이름이 있으면 그 순서를 이어받고, 하나도 없으면 전부 선택
        keep = [o for o in C.ORDER if o in subs]
        items = [dict(name=o, on=True, exists=True) for o in keep]
        items += [dict(name=n, on=not keep, exists=True) for n in subs if n not in keep]
    return dict(root=str(root), exists=exists, items=items)


def apply_settings(root_str, order):
    """저장하고 엔진들에게 전달. 문제가 있으면 오류 문장을, 정상이면 빈 문자열을 돌려줌"""
    if jobs_running():
        return "다른 작업이 진행 중입니다."
    r = Path(str(root_str).strip().strip('"'))
    if not str(root_str).strip() or not r.is_dir():
        return "폴더를 찾을 수 없습니다."
    names = []
    for o in order if isinstance(order, list) else []:
        if (isinstance(o, str) and o not in names and o not in (".", "..")
                and "/" not in o and "\\" not in o and (r / o).is_dir()):
            names.append(o)
    if not names:
        return "검사할 폴더를 하나 이상 선택하세요."
    C.ROOT, C.ORDER = r, names
    _write_settings(dict(root=str(r), order=names))
    push_config_all()   # 엔진들은 이전 폴더 기준 결과를 스스로 버림
    return ""


def browse(path_str):
    """폴더 선택 창용: 하위 폴더 목록"""
    if not path_str.strip():
        if os.name == "nt":
            drives = [c + ":\\" for c in string.ascii_uppercase if Path(c + ":\\").exists()]
            return dict(path="", parent=None, dirs=[dict(name=d, path=d) for d in drives])
        path_str = "/"
    p = Path(path_str.strip().strip('"'))
    if not p.is_absolute():  # 상대 경로/이상한 값이면 처음(드라이브 목록)으로
        return browse("")
    while not p.is_dir() and p.parent != p:  # 없는 경로면 가장 가까운 상위 폴더로
        p = p.parent
    dirs = []
    try:
        for q in sorted(p.iterdir(), key=lambda x: x.name.lower()):
            try:
                if q.is_dir() and not q.name.startswith("$") and q.name != "System Volume Information":
                    dirs.append(dict(name=q.name, path=str(q)))
            except OSError:
                pass
    except OSError:
        pass
    if p.parent != p:
        parent = str(p.parent)
    else:
        parent = "" if os.name == "nt" else None
    return dict(path=str(p), parent=parent, dirs=dirs)
