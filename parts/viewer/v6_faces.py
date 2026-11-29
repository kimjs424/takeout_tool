# [parts/viewer/v6_faces.py] 얼굴 분류 (선택: opencv-python 의 YuNet 얼굴 찾기 + SFace 얼굴 특징)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)
# 흐름: 사진마다 얼굴을 찾고 → 얼굴마다 128개 숫자(특징)를 만들고 → 닮은 얼굴끼리 '묶음'으로 모으고 → 사용자가 묶음에 이름을 붙인다.
# 이름은 색인 DB 에만 저장되며 사진·json 파일은 건드리지 않습니다. 구글 json 의 사람 이름과 같은 이름이면 한 사람으로 합쳐 보입니다.

import urllib.request

YUNET_F = VMODELS / "face_detection_yunet_2023mar.onnx"
SFACE_F = VMODELS / "face_recognition_sface_2021dec.onnx"
FACE_MODELS = [
    (YUNET_F, "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx", 50_000),
    (SFACE_F, "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx", 5_000_000),
]
FACE = dict(stop=False)
FACE_MAXSIDE = 1280


def faces_available():
    try:
        import cv2
        import numpy  # noqa: F401
        return hasattr(cv2, "FaceDetectorYN") and hasattr(cv2, "FaceRecognizerSF")
    except Exception:
        return False


def ensure_face_models():
    """모델 파일(작은 것 2개)이 없으면 내려받음. 실패하면 직접 받아 넣을 위치를 안내"""
    VMODELS.mkdir(exist_ok=True)
    for f, url, minsize in FACE_MODELS:
        if f.is_file() and f.stat().st_size >= minsize:
            continue
        job_set(phase=f"얼굴 모델 내려받는 중 ({f.name})", indeterminate=True)
        tmp = f.with_suffix(".part")
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as o:
                shutil.copyfileobj(r, o)
            if tmp.stat().st_size < minsize:
                raise OSError("받은 파일이 너무 작습니다")
            tmp.replace(f)
        except Exception as e:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise RuntimeError(f"얼굴 모델을 내려받지 못했습니다 ({e}). 아래 두 파일을 직접 받아 '{VMODELS}' 폴더에 넣고 다시 시도하세요:\n"
                               + "\n".join(u for _, u, _ in FACE_MODELS))


def _load_bgr(path):
    """얼굴 찾기용으로 사진을 긴 변 1280px 로 줄여 BGR 배열로 (JPEG 은 줄여서 읽어 빠름)"""
    import numpy as np
    with Image.open(path) as im:
        im.draft("RGB", (FACE_MAXSIDE, FACE_MAXSIDE))
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((FACE_MAXSIDE, FACE_MAXSIDE))
        return np.ascontiguousarray(np.asarray(im)[:, :, ::-1])


def _unitv(v):
    import numpy as np
    v = np.asarray(v, dtype="float32").reshape(-1)
    return v / (np.linalg.norm(v) + 1e-9)


def _detect(det, rec, img):
    """한 장에서 쓸 만한 얼굴들 -> [(x,y,w,h 비율, 점수, 특징)]"""
    H, W = img.shape[:2]
    det.setInputSize((W, H))
    _, fs = det.detect(img)
    out = []
    if fs is None:
        return out
    minpx = int(opt("viewer_face_min"))
    for row in fs:
        x, y, w, h, sc = float(row[0]), float(row[1]), float(row[2]), float(row[3]), float(row[14])
        if sc < 0.75 or w < minpx or h < minpx:
            continue
        try:
            feat = _unitv(rec.feature(rec.alignCrop(img, row)))
        except Exception:
            continue
        x0, y0 = max(0.0, x), max(0.0, y)
        out.append((x0 / W, y0 / H, min(w, W - x0) / W, min(h, H - y0) / H, sc, feat))
    return out


def _vecs(c, where="1=1", args=()):
    import numpy as np
    rs = c.execute(f"SELECT id, cluster, score, w, h, vec FROM faces WHERE {where}", args).fetchall()
    return rs, (np.stack([np.frombuffer(r["vec"], dtype="float32") for r in rs]) if rs else None)


def _centroids(c):
    """묶음별 평균 얼굴 (숨긴 묶음 제외) -> (묶음번호 목록, 합계 행렬, 개수 목록)"""
    import numpy as np
    rs, m = _vecs(c, "cluster IN (SELECT cid FROM fclusters WHERE hidden=0)")
    if not rs:
        return [], np.zeros((0, 1), dtype="float32"), []
    sums, cnt = {}, {}
    for r, v in zip(rs, m):
        sums[r["cluster"]] = sums.get(r["cluster"], 0) + v
        cnt[r["cluster"]] = cnt.get(r["cluster"], 0) + 1
    ids = list(sums)
    return ids, np.stack([sums[i] for i in ids]).astype("float32"), [cnt[i] for i in ids]


def assign_pending(c):
    """묶음이 없는 새 얼굴을 가장 닮은 묶음(이름 붙은 묶음 포함)에 넣고, 닮은 게 없으면 새 묶음을 만든다.
    묶음 평균을 미리 정규화해 두고 바뀐 줄만 갱신 (얼굴 수십만 개·묶음 수만 개에서도 빠르게)"""
    import numpy as np
    rs, m = _vecs(c, "cluster IS NULL")
    if not rs:
        return 0
    ids, sums, cnt = _centroids(c)
    dim = m.shape[1]
    cap = max(1024, len(ids) * 2)
    S = np.zeros((cap, dim), dtype="float32")           # 묶음별 합계 (평균 방향)
    U = np.zeros((cap, dim), dtype="float32")           # 합계를 길이 1로 맞춘 것 (닮음 계산용)
    ids = list(ids)
    if len(ids):
        S[:len(ids)] = sums
        U[:len(ids)] = sums / (np.linalg.norm(sums, axis=1, keepdims=True) + 1e-9)
    thr = float(opt("viewer_face_sim")) / 100.0
    order = sorted(range(len(rs)), key=lambda i: -(rs[i]["score"] * rs[i]["w"] * rs[i]["h"]))   # 또렷하고 큰 얼굴이 묶음의 기준이 되게
    assign = []
    for i in order:
        v = m[i]
        k = -1
        if ids:
            sim = U[:len(ids)] @ v
            k = int(np.argmax(sim))
            if sim[k] < thr:
                k = -1
        if k < 0:
            cid = c.execute("INSERT INTO fclusters(name,hidden) VALUES('',0)").lastrowid
            if len(ids) >= cap:                         # 자리가 모자라면 두 배로
                cap *= 2
                S = np.vstack([S, np.zeros_like(S)])
                U = np.vstack([U, np.zeros_like(U)])
            k = len(ids)
            ids.append(cid)
            S[k] = v
        else:
            S[k] += v
        U[k] = S[k] / (np.linalg.norm(S[k]) + 1e-9)
        assign.append((ids[k], rs[i]["id"]))
    c.executemany("UPDATE faces SET cluster=? WHERE id=?", assign)
    c.commit()
    return len(assign)


def merge_unnamed(c):
    """갈라진 묶음 합치기: 이름 없는 묶음을 더 큰/이름 붙은 묶음과 비교해 충분히 닮았으면 합침 (이름 붙은 묶음끼리는 건드리지 않음).
    '목적지' 후보(이름 붙은 묶음 → 큰 묶음 순)를 행렬로 한꺼번에 비교"""
    import numpy as np
    ids, sums, cnt = _centroids(c)
    if len(ids) < 2:
        return 0
    named = {r["cid"] for r in c.execute("SELECT cid FROM fclusters WHERE name<>''")}
    thr = float(opt("viewer_face_sim")) / 100.0 + 0.10
    sums = sums.astype("float32")
    order = sorted(range(len(ids)), key=lambda i: (ids[i] not in named, -cnt[i]))
    S = sums[order]
    U = S / (np.linalg.norm(S, axis=1, keepdims=True) + 1e-9)
    alive = np.ones(len(order), dtype=bool)
    moves, merged = [], 0
    for pos in range(len(order)):
        cid = ids[order[pos]]
        if cid in named or pos == 0:
            continue
        sim = U[:pos] @ U[pos]
        sim[~alive[:pos]] = -1
        j = int(np.argmax(sim))
        if sim[j] >= thr:
            moves.append((ids[order[j]], cid))
            S[j] += S[pos]
            U[j] = S[j] / (np.linalg.norm(S[j]) + 1e-9)
            alive[pos] = False
            merged += 1
    c.executemany("UPDATE faces SET cluster=? WHERE cluster=?", moves)
    c.execute("DELETE FROM fclusters WHERE name='' AND hidden=0 AND cid NOT IN (SELECT DISTINCT cluster FROM faces WHERE cluster IS NOT NULL)")
    c.commit()
    return merged


def faces_work():
    import cv2
    FACE["stop"] = False
    job_set(phase="얼굴 모델 준비 중", indeterminate=True)
    ensure_face_models()
    det = cv2.FaceDetectorYN.create(str(YUNET_F), "", (320, 320), 0.7, 0.3, 50)
    rec = cv2.FaceRecognizerSF.create(str(SFACE_F), "")
    c = db()
    try:
        todo = [(r["id"], r["path"]) for r in c.execute(
            "SELECT id,path FROM photos WHERE kind='photo' AND LOWER(name) NOT LIKE '%.heic' AND LOWER(name) NOT LIKE '%.heif' "
            "AND id NOT IN (SELECT pid FROM fscan) ORDER BY taken DESC")]
        job_set(phase="얼굴 찾는 중", total=len(todo), done=0, indeterminate=False)
        done = found = 0
        for item, img, err in pmap(lambda it: _load_bgr(it[1]), todo, workers=min(4, max(2, worker_count())), window=12):
            if FACE["stop"]:
                break
            pid = item[0]
            try:
                if err is not None or img is None:
                    raise ValueError("읽을 수 없는 사진")
                fl = _detect(det, rec, img)
                for x, y, w, h, sc, feat in fl:
                    c.execute("INSERT INTO faces(pid,x,y,w,h,score,vec,cluster) VALUES(?,?,?,?,?,?,?,NULL)",
                              (pid, x, y, w, h, sc, feat.astype("float32").tobytes()))
                c.execute("INSERT OR REPLACE INTO fscan VALUES(?,?)", (pid, len(fl)))
                found += len(fl)
            except Exception:
                JOB["fail"] += 1
                c.execute("INSERT OR REPLACE INTO fscan VALUES(?,-1)", (pid,))      # 읽을 수 없는 사진은 다음에 또 시도하지 않음
            done += 1
            if done % 100 == 0:
                c.commit()
                job_set(done=done)
            if done % 1000 == 0:
                assign_pending(c)
        c.commit()
        job_set(phase="얼굴 묶는 중", indeterminate=True)
        n = assign_pending(c)
        mg = merge_unnamed(c)
        stopped = FACE["stop"]
    finally:
        c.close()
    return (f"얼굴 분류를 중간에 멈췄습니다 (다음에 이어서 합니다). " if stopped else "얼굴 분류 완료. ") + f"사진 {done:,}장에서 얼굴 {found:,}개를 찾았습니다 (묶음 합치기 {mg}회)."


def p_face_start(body):
    if not faces_available():
        return dict(ok=False, error="opencv-python 이 없습니다:  py -m pip install opencv-python   (4.8 이상)")
    ok = vjob("viewer-face", "얼굴 모델 준비 중", faces_work, indeterminate=True)
    return dict(ok=ok, error="" if ok else "다른 작업이 진행 중입니다.")


def p_face_stop(body):
    FACE["stop"] = True
    return dict(ok=True)


def p_face_regroup(body):
    def work():
        c = db()
        try:
            n = assign_pending(c)
            mg = merge_unnamed(c)
        finally:
            c.close()
        return f"비슷한 얼굴 묶음을 {mg}번 합쳤습니다."
    ok = vjob("viewer-regroup", "얼굴 묶음 합치는 중", work, indeterminate=True) if faces_available() else False
    return dict(ok=ok, error="" if ok else "opencv-python 이 없거나 다른 작업이 진행 중입니다.")


def p_face_reset(body):
    if str(body.get("confirm")) != "yes":
        return dict(ok=False, error="확인이 필요합니다.")
    c = db()
    try:
        for t in ("faces", "fclusters", "fscan"):
            c.execute(f"DELETE FROM {t}")
        c.commit()
    finally:
        c.close()
    return dict(ok=True)


def _cluster_rows(where, args, limit):
    return rows("SELECT c.cid, c.name, COUNT(f.id) n, COUNT(DISTINCT f.pid) photos, "
                "(SELECT f2.id FROM faces f2 WHERE f2.cluster=c.cid ORDER BY f2.score*f2.w*f2.h DESC LIMIT 1) face "
                f"FROM fclusters c JOIN faces f ON f.cluster=c.cid WHERE c.hidden=0 AND {where} "
                "GROUP BY c.cid ORDER BY n DESC, c.cid LIMIT ?", list(args) + [limit])


def g_fclusters(qs):
    """kind=unnamed(이름 없는 묶음, min=이 개수 이상만) / name=이 이름의 묶음"""
    name = (qs.get("name", [""])[0] or "").strip()
    if name:
        return dict(clusters=_cluster_rows("c.name=?", (name,), 20))
    try:
        mn = max(1, int(qs.get("min", ["2"])[0]))
    except ValueError:
        mn = 2
    cl = _cluster_rows("c.name=''", (), 400)
    small = one("SELECT COUNT(*) n FROM (SELECT c.cid FROM fclusters c JOIN faces f ON f.cluster=c.cid "
                "WHERE c.hidden=0 AND c.name='' GROUP BY c.cid HAVING COUNT(f.id)<?)", (mn,))["n"]
    return dict(clusters=[x for x in cl if x["n"] >= mn], small=small)


def g_ffaces(qs):
    try:
        cid = int(qs["cid"][0])
    except (KeyError, ValueError, IndexError):
        return dict(items=[], total=0)
    off = max(0, int(qs.get("offset", ["0"])[0] or 0))
    lim = min(300, max(1, int(qs.get("limit", ["120"])[0] or 120)))
    cl = one("SELECT cid, name FROM fclusters WHERE cid=?", (cid,)) or {}
    tot = one("SELECT COUNT(*) n FROM faces WHERE cluster=?", (cid,))["n"]
    items = rows("SELECT f.id fid, p.id, p.name, p.kind, p.taken, p.ymd, p.fav, p.w, p.h, p.lat, p.lon, p.dsrc "
                 "FROM faces f JOIN photos p ON p.id=f.pid WHERE f.cluster=? ORDER BY f.score*f.w*f.h DESC, f.id LIMIT ? OFFSET ?",
                 (cid, lim, off))
    return dict(cid=cid, name=cl.get("name", ""), total=tot, items=items)


def g_vface(qs):
    """얼굴 부분만 잘라 낸 둥근 사진용 이미지 (디스크 보관)"""
    try:
        fid = int(qs["id"][0])
        s = max(64, min(400, int(qs.get("s", ["160"])[0])))
    except (KeyError, ValueError, IndexError):
        return 400, "bad", "text/plain", None
    r = one("SELECT pid, x, y, w, h FROM faces WHERE id=?", (fid,))
    p = photo_path(r["pid"]) if r else None
    if not p or Image is None:
        return 404, "no", "text/plain", None
    f = VCACHE / "faces" / f"{fid // 1000}" / f"{fid}_{s}.jpg"
    hd = {"Cache-Control": f"max-age={int(opt('thumb_cache'))}"}
    if f.is_file():
        return 200, f.read_bytes(), "image/jpeg", hd
    try:
        with Image.open(p) as im0:
            im = ImageOps.exif_transpose(im0).convert("RGB")
        W, H = im.size
        cx, cy = (r["x"] + r["w"] / 2) * W, (r["y"] + r["h"] / 2) * H
        side = max(r["w"] * W, r["h"] * H) * 1.6
        box = (int(cx - side / 2), int(cy - side / 2), int(cx + side / 2), int(cy + side / 2))
        im = im.crop(box).resize((s, s))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        data = buf.getvalue()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        return 200, data, "image/jpeg", hd
    except Exception:
        return 404, "no", "text/plain", None


def _clean_clusters(c):
    c.execute("DELETE FROM fclusters WHERE cid NOT IN (SELECT DISTINCT cluster FROM faces WHERE cluster IS NOT NULL) AND hidden=0")


def p_face_name(body):
    """묶음에 이름 붙이기. 이미 있는 이름(다른 묶음·같은 이름)과 같으면 그 묶음들을 하나로 합침. 빈 이름이면 이름 지우기"""
    try:
        cid = int(body.get("cid"))
    except (TypeError, ValueError):
        return dict(ok=False, error="묶음 번호가 올바르지 않습니다.")
    name = str(body.get("name", "")).strip()
    if len(name) > 40:
        return dict(ok=False, error="이름은 40자 이내로 쓰세요.")
    c = db()
    try:
        if not c.execute("SELECT 1 FROM fclusters WHERE cid=?", (cid,)).fetchone():
            return dict(ok=False, error="없는 묶음입니다.")
        c.execute("UPDATE fclusters SET name=?, hidden=0 WHERE cid=?", (name, cid))
        merged = 0
        if name:
            same = [r["cid"] for r in c.execute("SELECT cid FROM fclusters WHERE name=? AND hidden=0 ORDER BY cid", (name,))]
            for other in same[1:]:
                c.execute("UPDATE faces SET cluster=? WHERE cluster=?", (same[0], other))
                c.execute("DELETE FROM fclusters WHERE cid=?", (other,))
                merged += 1
            cid = same[0]
        c.commit()
    finally:
        c.close()
    return dict(ok=True, cid=cid, merged=merged)


def p_face_hide(body):
    """'사람이 아님/모르는 사람' 묶음을 목록에서 숨김 (hidden=0 으로 되돌릴 수도 있음)"""
    try:
        cid, hid = int(body.get("cid")), 1 if body.get("hidden", True) else 0
    except (TypeError, ValueError):
        return dict(ok=False, error="묶음 번호가 올바르지 않습니다.")
    c = db()
    try:
        c.execute("UPDATE fclusters SET hidden=? WHERE cid=?", (hid, cid))
        c.commit()
    finally:
        c.close()
    return dict(ok=True)


def p_face_remove(body):
    """잘못 들어간 얼굴 하나를 이 사람에서 빼기 (숨김 묶음으로 보내 다시 합쳐지지 않게 함)"""
    try:
        fid = int(body.get("fid"))
    except (TypeError, ValueError):
        return dict(ok=False, error="얼굴 번호가 올바르지 않습니다.")
    c = db()
    try:
        hid = c.execute("SELECT cid FROM fclusters WHERE hidden=1 AND name='(제외한 얼굴)'").fetchone()
        hid = hid["cid"] if hid else c.execute("INSERT INTO fclusters(name,hidden) VALUES('(제외한 얼굴)',1)").lastrowid
        c.execute("UPDATE faces SET cluster=? WHERE id=?", (hid, fid))
        _clean_clusters(c)
        c.commit()
    finally:
        c.close()
    return dict(ok=True)
