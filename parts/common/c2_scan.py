# [parts/common/c2_scan.py] 폴더 스캔(scan)·json 짝 맞추기 키
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ===============================================================
# 1. 폴더 스캔 / json 짝 맞추기
# ===============================================================
SKIP_JSON = {
    "metadata.json", "메타데이터.json", "print-subscriptions.json",
    "shared_album_comments.json", "user-generated-memory-titles.json",
}

SUFFIX = ".supplemental-metadata"
SUFFIX_PARTS = [SUFFIX[:i] for i in range(len(SUFFIX), 1, -1)]  # 이름이 잘린 경우 대비


def rank(d: Path) -> int:
    return ORDER.index(d.relative_to(ROOT).parts[0])


def json_key(name: str) -> str:
    """json 파일명 -> 짝이 되는 이미지 파일명(소문자)"""
    base = name[:-5]  # '.json' 제거
    dup = ""
    m = re.match(r"^(.*)\((\d+)\)$", base)
    if m:
        base, dup = m.group(1), f"({m.group(2)})"
    for suf in SUFFIX_PARTS:
        if base.endswith(suf):
            base = base[: -len(suf)]
            break
    return (base + dup).lower()


def image_keys(name: str) -> list:
    """이미지 파일명 -> json 키 후보들(소문자)"""
    keys = []
    m = re.match(r"^(.*)\((\d+)\)(\.[^.]+)$", name)
    keys.append((f"{m.group(1)}{m.group(3)}({m.group(2)})" if m else name).lower())
    stem, dot, ext = name.rpartition(".")
    for tag in ("-edited", "-편집됨"):
        if stem.endswith(tag):
            keys.append((stem[: -len(tag)] + dot + ext).lower())
    if m and name.lower() not in keys:   # 이름에 ' (2)' 가 원래 들어 있는 사진은 json 도 'X (2).jpeg.json' 처럼 이름 그대로인 경우가 있음
        keys.append(name.lower())
    return keys


JSON_DUPS = {}   # (폴더, json 키) -> 같은 사진에 붙은 json 경로들 (2개 이상일 때만)


def scan():
    """사진 폴더를 훑어 (폴더 -> 이미지 경로들, 폴더 -> {json 키: json 경로}) 를 돌려준다.
    os.scandir 로 직접 걷기 때문에 Path.rglob 보다 빠르다(특히 Windows: 파일마다 stat 을 또 부르지 않음).
    결과 내용은 예전 방식과 같다: 폴더 안의 파일 순서는 디렉터리 목록 순서 그대로, 바로가기(링크) 폴더는 따라 들어가지 않음."""
    imgs = defaultdict(list)   # 폴더 -> [이미지 경로]
    jsons = defaultdict(dict)  # 폴더 -> {키: json 경로}
    skipset = skip_json()
    JSON_DUPS.clear()
    for top in ORDER:
        base = ROOT / top
        if not base.is_dir():
            print(f"[경고] 폴더 없음: {base}")
            continue
        stack = [str(base)]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(cur) as it:
                    entries = list(it)
            except OSError:
                continue
            for e in entries:
                try:
                    if e.is_dir(follow_symlinks=False):
                        stack.append(e.path)
                        continue
                    if not e.is_file():
                        continue
                except OSError:
                    continue
                p = Path(e.path)
                if p.suffix.lower() == ".json":
                    if p.name.lower() in skipset:
                        continue
                    k = json_key(p.name)
                    prev = jsons[p.parent].get(k)
                    if prev is not None:
                        JSON_DUPS.setdefault((p.parent, k), [prev]).append(p)
                    jsons[p.parent][k] = p
                else:
                    imgs[p.parent].append(p)
    return imgs, jsons
