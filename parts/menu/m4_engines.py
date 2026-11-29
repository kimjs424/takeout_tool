# [parts/menu/m4_engines.py] 처리 프로그램 실행·감시·요청 전달·작업 상태 모으기
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ===============================================================
# 처리 프로그램 실행 / 감시 / 요청 전달
# ===============================================================
class EngineDown(Exception):
    pass


_NOPROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 내 PC 안의 통신이라 프록시를 거치지 않음


class Engine:
    def __init__(self, key, label, script, port_key):
        self.key, self.label, self.script, self.port_key = key, label, script, port_key
        self.proc = None
        self.restarts = 0
        self.wanted = False      # 한 번이라도 켰으면 꺼졌을 때 자동으로 다시 켠다
        self.lock = threading.Lock()

    @property
    def port(self):
        return opt(self.port_key)

    def call(self, method, path, body=None, timeout=20):
        """처리 프로그램에 요청을 보내고 (상태코드, 헤더, 내용)을 돌려줌. 처리 프로그램이 꺼져 있으면 EngineDown"""
        data = (body if body is not None else b"{}") if method == "POST" else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        try:
            with _NOPROXY.open(req, timeout=timeout) as r:
                return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
        except urllib.error.HTTPError as e:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
            raise EngineDown(str(e))

    def alive(self):
        try:
            st, _, b = self.call("GET", "/api/ping", timeout=1.5)
            return st == 200 and json.loads(b).get("name") == self.key
        except (EngineDown, ValueError):
            return False

    def push(self):
        try:
            self.call("POST", "/api/config", json.dumps(config_payload()).encode("utf-8"), timeout=10)
        except EngineDown:
            pass

    def start(self):
        with self.lock:
            self.wanted = True
            if self.alive():          # 이미 떠 있으면 설정만 다시 보냄
                self.push()
                return True
            cmd = [sys.executable, str(BASE / self.script), "--port", str(self.port), "--managed"]
            self.proc = subprocess.Popen(cmd, cwd=str(BASE))
            for _ in range(75):       # 최대 약 15초 기다림
                time.sleep(0.2)
                if self.proc.poll() is not None:
                    break
                if self.alive():
                    self.push()
                    return True
            print(f"[메뉴] {self.label}을(를) 시작하지 못했습니다 (포트 {self.port} 을(를) 다른 프로그램이 쓰고 있나요?)", flush=True)
            return False

    def stop(self):
        p = self.proc
        if p and p.poll() is None:
            p.terminate()


ENGINES = {
    "dupe": Engine("dupe", "중복관리 처리 프로그램", "dupe_engine.py", "engine_port_dupe"),
    "json": Engine("json", "json·이동·날짜 처리 프로그램", "json_engine.py", "engine_port_json"),
    "viewer": Engine("viewer", "사진뷰어 처리 프로그램", "viewer_engine.py", "engine_port_viewer"),
    "iphone": Engine("iphone", "아이폰 처리 프로그램", "iphone_engine.py", "engine_port_iphone"),
}
# 화면에서 오는 요청 중 처리 프로그램이 처리할 경로 (그대로 전달)
PROXY_PREFIX = {
    "dupe": ("/api/dupes/", "/thumb", "/raw"),
    "json": ("/api/plan", "/api/rescan", "/api/apply", "/api/date/", "/api/move/"),
    "viewer": ("/api/v/",),
    "iphone": ("/api/ip/",),
}


def config_payload():
    return dict(root=str(C.ROOT), order=C.ORDER, opts=OPTS)


def push_config_all():
    for e in ENGINES.values():
        if e.alive():
            e.push()


def engine_for(path):
    for key, prefixes in PROXY_PREFIX.items():
        if any(path.startswith(p) for p in prefixes):
            return ENGINES[key]
    return None


def engine_job(e):
    try:
        st, _, b = e.call("GET", "/api/job", timeout=1.5)
        return json.loads(b) if st == 200 else None
    except (EngineDown, ValueError):
        return None


def jobs_running():
    """메뉴나 처리 프로그램 중 하나라도 작업 중이면 True (폴더/환경설정 변경을 막기 위해)"""
    if JOB["running"]:
        return True
    return any((engine_job(e) or {}).get("running") for e in ENGINES.values())


def jobs_payload():
    out = {"menu": dict(JOB, now=time.time()), "engines": {}}
    res = {}      # 처리 프로그램마다 동시에 물어봄 (한 처리 프로그램이 바빠도 화면 갱신이 늦어지지 않게)
    ths = [threading.Thread(target=lambda k=k, e=e: res.__setitem__(k, engine_job(e)), daemon=True)
           for k, e in ENGINES.items()]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    for k, e in ENGINES.items():
        j = res.get(k)
        out[k] = j
        out["engines"][k] = dict(label=e.label, up=j is not None, port=e.port, restarts=e.restarts)
    return out


def heartbeat():
    """처리 프로그램 상태를 주기적으로 확인(처리 프로그램은 이 신호가 끊기면 스스로 종료). 예기치 않게 꺼진 처리 프로그램은 자동으로 다시 켬"""
    while True:
        time.sleep(5)
        for e in ENGINES.values():
            if e.wanted and not e.alive() and e.restarts < 5:
                e.restarts += 1
                print(f"[메뉴] {e.label}이(가) 꺼져 있어 다시 시작합니다 ({e.restarts}번째)", flush=True)
                threading.Thread(target=e.start, daemon=True).start()


def restart_engine(key):
    e = ENGINES.get(key)
    if not e:
        return "알 수 없는 처리 프로그램입니다."
    if (engine_job(e) or {}).get("running"):
        return "이 처리 프로그램이 작업 중입니다. 끝난 뒤에 다시 시작하세요."
    e.stop()
    time.sleep(0.5)
    e.restarts = 0
    return "" if e.start() else "시작하지 못했습니다. 메뉴를 실행한 창의 메시지를 확인하세요."


def stop_engines():
    for e in ENGINES.values():
        e.wanted = False
        e.stop()
