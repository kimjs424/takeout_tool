# [parts/viewer/v4_places_ai.py] 지역 이름 붙이기(선택: reverse_geocoder) · AI 키워드 분류/검색(선택: fastembed)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
# 두 기능 모두 '있으면 쓰는' 선택 기능입니다. 없어도 날짜·사람·지도·검색·폴더 보기는 그대로 동작합니다.

KR_ADMIN = [("seoul", "서울"), ("busan", "부산"), ("incheon", "인천"), ("daegu", "대구"), ("daejeon", "대전"),
            ("gwangju", "광주"), ("ulsan", "울산"), ("sejong", "세종"), ("gyeonggi", "경기"), ("gangwon", "강원"),
            ("north chungcheong", "충북"), ("chungcheongbuk", "충북"), ("south chungcheong", "충남"),
            ("chungcheongnam", "충남"), ("north jeolla", "전북"), ("jeollabuk", "전북"), ("south jeolla", "전남"),
            ("jeollanam", "전남"), ("north gyeongsang", "경북"), ("gyeongsangbuk", "경북"),
            ("south gyeongsang", "경남"), ("gyeongsangnam", "경남"), ("jeju", "제주")]
COUNTRY_KO = {"KR": "한국", "JP": "일본", "US": "미국", "CN": "중국", "TW": "대만", "HK": "홍콩", "TH": "태국",
              "VN": "베트남", "PH": "필리핀", "SG": "싱가포르", "MY": "말레이시아", "ID": "인도네시아", "GB": "영국",
              "FR": "프랑스", "DE": "독일", "IT": "이탈리아", "ES": "스페인", "CH": "스위스", "AU": "호주",
              "CA": "캐나다", "NZ": "뉴질랜드", "MN": "몽골", "GU": "괌", "MO": "마카오", "TR": "튀르키예"}


def geocode_available():
    try:
        import reverse_geocoder  # noqa: F401
        return True
    except Exception:
        return False


def _place_label(r):
    cc, name, a1 = r.get("cc", ""), r.get("name", ""), r.get("admin1", "") or ""
    if cc == "KR":
        ko = next((k for key, k in KR_ADMIN if key in a1.lower()), "")
        return (ko + " " + name).strip() if ko and ko.lower() not in name.lower() else (ko or name)
    return f"{COUNTRY_KO.get(cc, cc)} {name}".strip()


def name_places_auto():
    """이름이 없는 장소 묶음에 '시도 + 도시' 이름을 자동으로 붙임 (직접 지은 이름은 건드리지 않음)"""
    if not geocode_available():
        return ""
    import reverse_geocoder as rg
    c = db()
    try:
        keys = [r["pkey"] for r in c.execute(
            "SELECT DISTINCT pkey FROM photos WHERE pkey IS NOT NULL AND pkey NOT IN (SELECT pkey FROM places)")]
        if not keys:
            return ""
        job_set(phase="지역 이름 붙이는 중", total=len(keys), done=0, indeterminate=False)
        pts = [pkey_center(k) for k in keys]
        res = rg.search(pts, mode=1)           # mode=1: 한 프로세스 안에서 처리 (윈도우에서도 안전)
        for i, (k, r) in enumerate(zip(keys, res), 1):
            c.execute("INSERT OR IGNORE INTO places VALUES(?,?,'auto')", (k, _place_label(r)))
            c.execute("UPDATE photos SET place=? WHERE pkey=?", (_place_label(r), k))
            if i % 200 == 0:
                job_set(done=i)
        c.commit()
        return f" · 지역 이름 {len(keys):,}곳"
    finally:
        c.close()


def p_place_name(body):
    key, name = str(body.get("key", "")), str(body.get("name", "")).strip()
    if not re.fullmatch(r"-?\d+,-?\d+", key):
        return dict(ok=False, error="장소 번호가 올바르지 않습니다.")
    c = db()
    try:
        if name:
            c.execute("INSERT INTO places VALUES(?,?,'manual') ON CONFLICT(pkey) DO UPDATE SET name=excluded.name, src='manual'", (key, name))
        else:
            c.execute("DELETE FROM places WHERE pkey=?", (key,))
        c.execute("UPDATE photos SET place=? WHERE pkey=?", (name or None, key))
        c.commit()
    finally:
        c.close()
    return dict(ok=True)


def p_geocode(body):
    if not geocode_available():
        return dict(ok=False, error="reverse_geocoder 가 없습니다:  py -m pip install reverse_geocoder")
    ok = vjob("viewer-geocode", "지역 이름 붙이는 중", name_places_auto, indeterminate=True)
    return dict(ok=ok, error="" if ok else "다른 작업이 진행 중입니다.")


# ============================================================ AI 키워드 (선택) — fastembed 의 CLIP 모델
# 키워드 → 영어 설명문. 사진이 어느 설명문과 가장 비슷한지 비교해 태그를 붙입니다 (모델이 사진·글자를 같은 공간에 놓는 CLIP 방식).
AI_TAGS = {
    "카페": "a photo taken inside a cafe or coffee shop", "음식": "a photo of food on a table",
    "음료": "a photo of a drink or a cup of coffee", "문서": "a photo of a paper document or a page of text",
    "영수증": "a photo of a receipt or a bill", "화면캡처": "a screenshot of a phone or computer screen",
    "자동차": "a photo of a car on the road", "자연": "a landscape photo of nature with trees and mountains",
    "바다": "a photo of the sea or a beach", "산": "a photo of a mountain", "하늘·노을": "a photo of a sunset sky",
    "꽃": "a photo of flowers", "강아지": "a photo of a dog", "고양이": "a photo of a cat", "아기": "a photo of a baby",
    "단체사진": "a group photo of many people posing", "셀카": "a selfie of a person", "인물": "a portrait photo of a person",
    "건물·도시": "a photo of a city street with buildings", "야경": "a night photo of city lights",
    "눈": "a photo of snow", "실내": "a photo of an indoor room", "운동": "a photo of people doing sports",
    "공연·행사": "a photo of a concert or an event on a stage", "여행지": "a photo of a famous tourist attraction",
    "기차·비행기": "a photo of a train or an airplane", "식물": "a photo of green plants in a garden",
    "책": "a photo of a book or a notebook", "제품": "a product photo of an object on a plain background",
}
AI_TAGS.update({
    "놀이공원": "a photo of an amusement park with rides", "여권": "a photo of a passport", "신분증·카드": "a photo of an ID card or a credit card",
    "꽃밭": "a photo of a large field of colorful flowers", "정원": "a photo of a garden", "수영장": "a photo of a swimming pool",
    "공항": "a photo of an airport", "호텔·숙소": "a photo of a hotel room", "식당": "a photo inside a restaurant",
    "메뉴판": "a photo of a restaurant menu", "시장": "a photo of a street market", "사찰": "a photo of a buddhist temple",
    "교회·성당": "a photo of a church", "박물관·전시": "a photo of a museum exhibition", "동물원": "a photo of animals in a zoo",
    "폭포·계곡": "a photo of a waterfall or a valley stream", "호수·강": "a photo of a lake or a river", "숲": "a photo of a forest",
    "단풍": "a photo of red autumn leaves", "벚꽃": "a photo of cherry blossoms", "케이크·생일": "a photo of a birthday cake with candles",
    "결혼식": "a photo of a wedding", "졸업식": "a photo of a graduation ceremony", "캠핑": "a photo of a camping site with tents",
    "스키·눈썰매": "a photo of skiing on a snowy slope", "골프": "a photo of a golf course", "자전거·오토바이": "a photo of a bicycle or a motorcycle",
    "배·선박": "a photo of a ship or a boat", "표지판·간판": "a photo of a road sign or a shop sign", "칠판·화이트보드": "a photo of a whiteboard with writing",
    "일출·일몰": "a photo of the sun rising or setting over the horizon", "축제·불꽃놀이": "a photo of fireworks or a festival",
})
AI_NONE = "an ordinary everyday snapshot"         # 어느 키워드에도 안 맞는 사진을 가려내는 기준
AI_STATE = dict(stop=False, vecs=None, ids=None, txt=None)
AI_IMG, AI_TXT = "Qdrant/clip-ViT-B-32-vision", "Qdrant/clip-ViT-B-32-text"


def all_tags():
    """기본 키워드 + 내가 추가한 키워드 (이름 -> 영어 설명문). 같은 이름이면 내가 쓴 설명이 우선"""
    d = dict(AI_TAGS)
    try:
        for r in rows("SELECT name, prompt FROM ctags"):
            d[r["name"]] = r["prompt"]
    except Exception:
        pass
    return d


def g_keywords(qs):
    mine = {r["name"]: r["prompt"] for r in rows("SELECT name, prompt FROM ctags")}
    out = [dict(name=k, prompt=mine.get(k, v), builtin=k in AI_TAGS, custom=k in mine) for k, v in AI_TAGS.items()]
    out += [dict(name=k, prompt=v, builtin=False, custom=True) for k, v in mine.items() if k not in AI_TAGS]
    return out


def p_keyword_add(body):
    name, prompt = str(body.get("name", "")).strip(), str(body.get("prompt", "")).strip()
    if not name or len(name) > 20 or not prompt or len(prompt) > 200:
        return dict(ok=False, error="키워드 이름(20자 이내)과 영어 설명문(예: a photo of a theme park)을 입력하세요.")
    if not re.search(r"[A-Za-z]{3}", prompt):
        return dict(ok=False, error="설명문은 영어로 써야 AI 가 알아듣습니다 (예: a photo of a theme park).")
    c = db()
    try:
        c.execute("INSERT INTO ctags VALUES(?,?) ON CONFLICT(name) DO UPDATE SET prompt=excluded.prompt", (name, prompt))
        c.commit()
    finally:
        c.close()
    return dict(ok=True)


def p_keyword_del(body):
    name = str(body.get("name", "")).strip()
    c = db()
    try:
        c.execute("DELETE FROM ctags WHERE name=?", (name,))
        if name not in AI_TAGS:                     # 내가 만든 키워드는 붙어 있던 태그도 함께 지움
            c.execute("DELETE FROM tags WHERE tag=? AND src='ai'", (name,))
        c.commit()
    finally:
        c.close()
    return dict(ok=True)


def ai_available():
    try:
        import fastembed  # noqa: F401
        import numpy  # noqa: F401
        return True
    except Exception:
        return False


def _models():
    from fastembed import ImageEmbedding, TextEmbedding
    VMODELS.mkdir(exist_ok=True)
    return ImageEmbedding(AI_IMG, cache_dir=str(VMODELS)), TextEmbedding(AI_TXT, cache_dir=str(VMODELS))


def _unit(a):
    import numpy as np
    a = np.asarray(a, dtype="float32")
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9)


def _text_vecs(tm, prompts):
    import numpy as np
    return _unit(np.stack([np.asarray(v) for v in tm.embed(prompts)]))


def ai_embed_work():
    """아직 분석 안 한 사진을 모델로 읽어 숫자(벡터)로 저장. 중간에 멈춰도 이어서 할 수 있음"""
    import numpy as np
    im_m, tx_m = _models()
    AI_STATE["stop"], AI_STATE["vecs"] = False, None
    c = db()
    try:
        todo = [(r["id"], r["path"]) for r in c.execute(
            "SELECT id,path FROM photos WHERE kind='photo' AND LOWER(name) NOT LIKE '%.heic' AND LOWER(name) NOT LIKE '%.heif' "
            "AND id NOT IN (SELECT pid FROM emb) ORDER BY taken DESC")]
        job_set(phase="AI 사진 분석 중", total=len(todo), done=0, indeterminate=False)
        bs, done = max(1, int(opt("viewer_ai_batch"))), 0
        for i in range(0, len(todo), bs):
            if AI_STATE["stop"]:
                break
            chunk = todo[i:i + bs]
            try:
                vs = list(im_m.embed([p for _, p in chunk]))
                pairs = list(zip([k for k, _ in chunk], vs))
            except Exception:                 # 묶음 안에 깨진 사진이 있으면 한 장씩
                pairs = []
                for pid, path in chunk:
                    try:
                        pairs.append((pid, next(iter(im_m.embed([path])))))
                    except Exception:
                        JOB["fail"] += 1
            for pid, v in pairs:
                c.execute("INSERT OR REPLACE INTO emb VALUES(?,?)", (pid, _unit(v).astype("float16").tobytes()))
            done += len(chunk)
            c.commit()
            job_set(done=done)
        c.commit()
    finally:
        c.close()
    msg = ai_retag_work(tx_m)
    return ("AI 분석을 중간에 멈췄습니다 (다음에 이어서 합니다). " if AI_STATE["stop"] else "AI 분석 완료. ") + msg


def ai_load():
    """저장된 벡터를 메모리로 (검색용). 새로 분석되면 다시 읽음"""
    import numpy as np
    if AI_STATE["vecs"] is None:
        rs = rows("SELECT pid, vec FROM emb")
        AI_STATE["ids"] = [r["pid"] for r in rs]
        AI_STATE["vecs"] = (np.stack([np.frombuffer(r["vec"], dtype="float16") for r in rs]).astype("float32")
                            if rs else np.zeros((0, 512), dtype="float32"))
    return AI_STATE["ids"], AI_STATE["vecs"]


def ai_retag_work(tx_m=None):
    """저장된 벡터로 키워드 태그를 다시 붙임 (모델로 사진을 다시 읽지 않아 빠름)"""
    import numpy as np
    if tx_m is None:
        tx_m = _models()[1]
    AI_STATE["vecs"] = None
    ids, vecs = ai_load()
    if not ids:
        return "분석된 사진이 없습니다."
    tagmap = all_tags()
    names = list(tagmap)
    tv = _text_vecs(tx_m, [tagmap[n] for n in names] + [AI_NONE])
    z = 100.0 * (vecs @ tv.T)
    z -= z.max(axis=1, keepdims=True)
    pr = np.exp(z)
    pr /= pr.sum(axis=1, keepdims=True)
    thr = float(opt("viewer_ai_min")) / 100.0
    c = db()
    try:
        c.execute("DELETE FROM tags WHERE src='ai'")
        n = 0
        for i, pid in enumerate(ids):
            top = np.argsort(-pr[i, :len(names)])[:2]
            for k in top:
                if pr[i, k] >= thr and pr[i, k] > pr[i, len(names)]:
                    c.execute("INSERT INTO tags VALUES(?,?,?,'ai')", (pid, names[k], float(pr[i, k])))
                    n += 1
        c.commit()
    finally:
        c.close()
    return f"키워드 태그 {n:,}개를 붙였습니다."


def p_ai_start(body):
    if not ai_available():
        return dict(ok=False, error="fastembed 가 없습니다:  py -m pip install fastembed   (처음 한 번 모델 약 200~300MB 를 내려받습니다)")
    ok = vjob("viewer-ai", "AI 모델 준비 중", ai_embed_work, indeterminate=True)
    return dict(ok=ok, error="" if ok else "다른 작업이 진행 중입니다.")


def p_ai_stop(body):
    AI_STATE["stop"] = True
    return dict(ok=True)


def p_ai_retag(body):
    if not ai_available():
        return dict(ok=False, error="fastembed 가 없습니다.")
    ok = vjob("viewer-retag", "키워드 다시 붙이는 중", ai_retag_work, indeterminate=True)
    return dict(ok=ok, error="" if ok else "다른 작업이 진행 중입니다.")


def g_ai_search(qs):
    """글(영어 또는 키워드 사전에 있는 한글)과 가장 비슷한 사진 순서대로. 다른 필터와는 따로 동작"""
    import numpy as np
    q = (qs.get("q", [""])[0] or "").strip()
    if not q:
        return dict(items=[], total=0)
    if not ai_available():
        return dict(items=[], total=0, error="fastembed 가 없습니다.")
    ids, vecs = ai_load()
    if not ids:
        return dict(items=[], total=0, error="AI 분석을 먼저 실행하세요.")
    if AI_STATE["txt"] is None:
        AI_STATE["txt"] = _models()[1]
    prompt = all_tags().get(q, q)
    tv = _text_vecs(AI_STATE["txt"], [prompt])[0]
    sc = vecs @ tv
    top = np.argsort(-sc)[:int(qs.get("limit", ["120"])[0])]
    got = {r["id"]: r for r in rows(f"SELECT {PHOTO_COLS} FROM photos WHERE id IN ({','.join('?' * len(top))})",
                                    [ids[i] for i in top])} if len(top) else {}
    return dict(items=[got[ids[i]] for i in top if ids[i] in got], total=len(top), prompt=prompt)
