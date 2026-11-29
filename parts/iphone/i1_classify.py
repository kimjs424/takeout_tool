# [parts/iphone/i1_classify.py] 아이폰 엔진: 출처 판정 · 남길 1장 점수 · 날짜 결정
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
import math

IP_VIDEO = {".mov", ".mp4", ".m4v", ".3gp", ".avi", ".mkv", ".mpg", ".mpeg", ".wmv"}
IP_PHOTO_EXTRA = {".heic", ".heif", ".dng"}
SIDECAR_EXT = {".mov", ".mp4", ".aae"}          # 사진과 이름이 같으면 한 묶음(라이브포토 영상 · 편집 정보)으로 다룸

SRC_LABEL = {"apple": "🍎 아이폰/애플 카메라", "other_cam": "📷 다른 카메라", "kakao": "💬 카카오톡 저장본",
             "screenshot": "🖼 스크린샷·PNG", "no_info": "❔ 카메라 정보 없음"}
KAKAO_RE = re.compile(r"^kakaotalk", re.I)
SHOT_RE = re.compile(r"(screenshot|스크린샷|화면 ?캡처)", re.I)
IP_NAME_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})[-_.]?(\d{2})[-_.]?(\d{2})(?:[-_ T.]*(\d{2})[-_.:]?(\d{2})[-_.:]?(\d{2}))?(?!\d)")


def ip_media_exts():
    return img_ext() | IP_PHOTO_EXTRA | IP_VIDEO


def ip_kind(ext):
    return "video" if ext in IP_VIDEO else "photo"


def is_edited(name):
    s = os.path.splitext(name)[0].lower()
    return bool(re.match(r"^img_e\d", s)) or s.endswith("-edited") or s.endswith("-편집됨")


def unit_stem(name):
    """같은 사진에 딸린 파일(라이브 영상·AAE)을 묶는 이름: IMG_E1234 → img_1234"""
    s = os.path.splitext(name)[0].lower()
    for tag in ("-edited", "-편집됨"):
        if s.endswith(tag):
            s = s[:-len(tag)]
    return re.sub(r"^img_e(?=\d)", "img_", s)


def classify(r):
    low, ext = r["name"].lower(), r["ext"]
    if KAKAO_RE.match(low):
        return "kakao"
    mk, md = r["make"].lower(), r["model"].lower()
    if mk.startswith("apple") or md.startswith("iphone") or md.startswith("ipad"):
        return "apple"
    if SHOT_RE.search(low):
        return "screenshot"
    if mk or md:
        return "other_cam"
    if ext == ".png":
        return "screenshot"
    return "no_info"


def score_of(r):
    """같은 사진이 여러 벌일 때 어느 것을 남길지의 점수 (높을수록 남길 만함) 와 그 근거"""
    s, why = 0.0, []
    if r["src"] in ("apple", "other_cam"):
        s += 50
        why.append("카메라 정보 있음")
    if r["meta_src"] in ("exif", "quicktime"):
        s += 30
        why.append("파일 안에 촬영일")
    mp = r["w"] * r["h"] / 1e6
    if mp:
        s += min(40.0, mp * 3)
        why.append(f"{r['w']}×{r['h']}")
    if r["ext"] in HEIC_EXT:
        s += 5
        why.append("HEIC 원본 형식")
    if r["json"]:
        s += 3
        why.append("구글 json 있음")
    if r["live"]:
        s += 8
        why.append("라이브 영상 짝 있음")
    if r["src"] == "kakao":
        s -= 40
        why.append("카톡 저장본(화질 낮음)")
    s += min(10.0, math.log2(r["size"] / 1e6 + 1))
    return round(s, 1), why


def name_date(name):
    m = IP_NAME_RE.search(name)
    if not m:
        return None
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    hh, mi, ss = (int(m[4]), int(m[5]), int(m[6])) if m[4] else (12, 0, 0)
    try:
        dt = datetime(y, mo, d, hh, mi, ss)
    except ValueError:
        return None
    return dt.timestamp() if dt.timestamp() < time.time() + 86400 else None


def ip_ts(r):
    """날짜 결정: (시각, 출처 이름, 믿을 만한가).  파일 안 촬영일 → 구글 json → 원본 매칭 → (영상 기록시각·파일명=추정)"""
    if r.get("manual_ts"):
        return r["manual_ts"], "직접 입력", True
    if r["meta_ts"] and r["meta_src"] in ("exif", "quicktime"):
        return r["meta_ts"], "EXIF" if r["meta_src"] == "exif" else "QuickTime", True
    if r["jts"]:
        return r["jts"], "구글 json", True
    if r.get("inherit_ts"):
        return r["inherit_ts"], "원본 사진과 매칭", True
    if r["meta_ts"]:
        return r["meta_ts"], "영상 기록시각(추정)", False
    t = name_date(r["name"])
    if t:
        return t, ("카톡 받은 날(추정)" if r["src"] == "kakao" else "파일명(추정)"), False
    return None, "", False
