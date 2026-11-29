# [parts/common/c4_log.py] 작업 기록(jsonl, 덧붙이기만)·CSV
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ------------------------------------------------------------ 기록 형식
CSV_HEAD = ["시각", "작업묶음", "구분", "작업", "원본 경로", "대상 경로", "삭제대기 위치", "결과", "메모", "복원여부"]


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------ 기록 (jsonl 하나, 덧붙이기만 함)
# 복원/영구삭제 표시는 기존 줄을 고치지 않고 {"ev": "restored"|"purged", "id": ...} 줄을 덧붙여 남깁니다.
# 메뉴와 엔진이 동시에 기록해도 서로 덮어쓰지 않게 하기 위해서입니다.
def read_log():
    out, byid, evs = [], {}, []
    if LOG_JSONL.exists():
        for line in LOG_JSONL.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            if "ev" in d:
                evs.append(d)
            else:
                out.append(d)
                byid[d.get("id")] = d
    for d in evs:
        e = byid.get(d.get("id"))
        if e:
            if d["ev"] == "restored":
                e["restored"] = True
            elif d["ev"] == "purged":
                e["purged"] = True
    return out


def log_events(events):
    if not events:
        return
    with LOCK, open(LOG_JSONL, "a", encoding="utf-8") as f:
        f.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events))


def csv_text(entries):
    """로그 전체를 CSV 글자로 만든다 (파일로 남기지 않음)"""
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(CSV_HEAD)
    for e in entries:
        state = "복원됨" if e.get("restored") else ("영구삭제됨" if e.get("purged") else "")
        w.writerow([e["ts"], e["batch"], e["label"], e["action"], e["src"], e["dst"],
                    e["trash"], "성공" if e["ok"] else "실패", e["msg"], state])
    return buf.getvalue()


def write_csv(entries):
    """AUTO_CSV 를 켠 경우에만 CSV 파일도 갱신 (기본: 로그 파일은 jsonl 하나)"""
    if not opt("auto_csv"):
        return
    try:
        with LOCK, open(LOG_CSV, "w", newline="", encoding="utf-8-sig") as f:
            f.write(csv_text(entries))
    except PermissionError:
        pass  # 엑셀로 열어 둔 경우: jsonl 이 원본이라 다음 기회에 갱신
