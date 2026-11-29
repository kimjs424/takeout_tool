# [parts/common/c8_engine_server.py] 엔진용 작은 HTTP 서버 틀(run_engine)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ===============================================================
# 엔진용 HTTP 서버 틀
# ===============================================================
LAST_SEEN = [time.time()]
REQ = threading.local()   # 지금 처리 중인 요청의 헤더 (REQ.headers) — 동영상 Range 요청처럼 헤더가 필요한 경로용


class QuietServer(ThreadingHTTPServer):
    """브라우저/메뉴가 연결을 끊었을 때 나는 무해한 오류는 화면에 찍지 않는다"""

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def run_engine(name, label, default_port, get_routes, post_routes, on_config):
    """엔진 하나를 서버로 실행.
    get_routes / post_routes: {경로: 함수}. GET 함수는 f(qs), POST 함수는 f(body) 를 받고,
    dict/list 를 돌려주면 JSON 200, (코드, 내용, 종류, 헤더) 튜플을 돌려주면 그대로 응답한다.
    on_config(first, changed): 메뉴가 설정을 보낼 때마다 호출 (first=처음 받음, changed=사진 폴더/순서가 바뀜)"""
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=default_port)
    ap.add_argument("--managed", action="store_true", help="메뉴가 실행한 경우: 메뉴가 사라지면 스스로 종료")
    a = ap.parse_args()
    need = "메뉴(takeout_manager.py)를 통해 실행해야 사진 폴더·환경설정을 받습니다."

    class H(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, ctype="application/json", headers=None):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            if ctype.startswith("text") or ctype == "application/json":
                ctype += "; charset=utf-8"
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def out(self, r):
            self.send(*r) if isinstance(r, tuple) else self.send(200, r)

        def do_GET(self):
            LAST_SEEN[0] = time.time()
            REQ.headers = self.headers
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            try:
                if u.path == "/api/ping":
                    return self.send(200, dict(name=name, pid=os.getpid(), configured=CONFIGURED[0]))
                if u.path == "/api/job":
                    return self.send(200, dict(JOB, now=time.time()))
                fn = get_routes.get(u.path)
                if not fn:
                    return self.send(404, "not found", "text/plain")
                if not CONFIGURED[0]:
                    return self.send(503, dict(error=need, not_configured=True))
                return self.out(fn(qs))
            except Exception as e:
                return self.send(500, dict(error=str(e)))

        def do_POST(self):
            LAST_SEEN[0] = time.time()
            n = int(self.headers.get("Content-Length", 0))
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self.send(400, dict(error="요청 내용을 읽을 수 없습니다."))
            try:
                if self.path == "/api/config":
                    first, changed = configure(body)
                    on_config(first, changed)
                    return self.send(200, dict(ok=True))
                fn = post_routes.get(self.path)
                if not fn:
                    return self.send(404, "not found", "text/plain")
                if not CONFIGURED[0]:
                    return self.send(200, dict(ok=False, error=need, not_configured=True))
                return self.out(fn(body))
            except Exception as e:
                return self.send(500, dict(error=str(e)))

    srv = QuietServer(("127.0.0.1", a.port), H)
    print(f"[{label}] 준비 완료: 127.0.0.1:{a.port}" + ("" if a.managed else "   (종료: Ctrl+C)"), flush=True)

    if a.managed:
        def watchdog():   # 메뉴가 꺼지면(메뉴가 계속 확인 신호를 보냄) 엔진도 같이 종료
            while True:
                time.sleep(5)
                if time.time() - LAST_SEEN[0] > 60:
                    print(f"[{label}] 메뉴 신호가 끊겨 종료합니다.", flush=True)
                    os._exit(0)
        threading.Thread(target=watchdog, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
