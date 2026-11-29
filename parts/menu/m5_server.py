# [parts/menu/m5_server.py] 화면+API 서버(H)·main
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

# ===============================================================
# 서버 (화면 + API)
# ===============================================================
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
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

    def forward(self, e, method):
        """엔진이 처리할 요청을 그대로 전달하고 응답을 돌려줌"""
        body = None
        if method == "POST":
            body = self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}"
        try:
            st, hd, data = e.call(method, self.path, body, timeout=120)
        except EngineDown:
            msg = f"{e.label}이(가) 꺼져 있습니다. 화면 위쪽의 [↻ 시작] 버튼으로 다시 켜 주세요."
            if method == "GET":
                return self.send(503, dict(error=msg, engine_down=True))
            return self.send(200, dict(ok=False, error=msg, engine_down=True))
        self.send_response(st)
        self.send_header("Content-Type", hd.get("content-type", "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        for k in ("content-disposition", "cache-control"):
            if k in hd:
                self.send_header(k, hd[k])
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        try:
            e = engine_for(u.path)
            if e:
                return self.forward(e, "GET")
            if u.path == "/":
                return self.send(200, build_html(), "text/html")
            if u.path == "/api/jobs":
                return self.send(200, jobs_payload())
            if u.path == "/api/log":
                es = read_log()
                if qs.get("batch"):
                    es = [x for x in es if x["batch"] == qs["batch"][0]]
                return self.send(200, list(reversed(es))[:opt("log_limit")])
            if u.path == "/api/batches":
                return self.send(200, batch_summary())
            if u.path == "/api/settings":
                return self.send(200, settings_info(qs.get("root", [""])[0]))
            if u.path == "/api/options":
                return self.send(200, options_payload())
            if u.path == "/api/browse":
                return self.send(200, browse(qs.get("path", [""])[0]))
            if u.path == "/api/trash":
                return self.send(200, trash_info())
            if u.path == "/api/trash/review":
                return self.send(200, g_trash_review(qs))
            if u.path == "/api/trash/summary":
                return self.send(200, g_trash_summary(qs))
            if u.path == "/trash/thumb":
                return self.send(*g_trash_thumb(qs))
            if u.path == "/api/trash/restore-folder":
                return self.send(200, restore_folder_info())
            if u.path == "/api/backup":
                return self.send(200, list_backups())
            if u.path == "/log.csv":
                data = ("\ufeff" + csv_text(read_log())).encode("utf-8")  # 엑셀에서 한글이 안 깨지도록 BOM
                name = "takeout_action_log_" + datetime.now().strftime("%Y%m%d") + ".csv"
                return self.send(200, data, "text/csv", {
                    "Content-Disposition": "attachment; filename=" + name})
        except Exception as ex:
            return self.send(500, {"error": str(ex)})
        self.send(404, "not found", "text/plain")

    def do_POST(self):
        e = engine_for(self.path)
        if e:
            try:
                return self.forward(e, "POST")
            except Exception as ex:
                return self.send(500, {"error": str(ex)})
        n = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.send(400, {"error": "요청 내용을 읽을 수 없습니다."})
        try:
            if self.path == "/api/restore":
                ids = body.get("ids", [])
                if body.get("batch"):  # 묶음 전체 복원: 화면 목록이 아니라 전체 기록에서 찾는다
                    ids = [x["id"] for x in read_log() if x["batch"] == body["batch"] and restorable(x)]
                return self.send(200, {"ok": start_restore(ids)})
            if self.path == "/api/settings":
                err = apply_settings(body.get("root", ""), body.get("order", []))
                return self.send(200, {"ok": not err, "error": err})
            if self.path == "/api/options":
                if jobs_running():
                    return self.send(200, {"ok": False, "errors": {}, "error": "다른 작업이 진행 중입니다."})
                errs = save_options(body.get("values", {}))
                if not errs:
                    push_config_all()
                return self.send(200, {"ok": not errs, "errors": errs, "error": "", "restart": need_restart()})
            if self.path == "/api/options/reset":
                if jobs_running():
                    return self.send(200, {"ok": False, "error": "다른 작업이 진행 중입니다."})
                reset_options(body.get("keys"))
                push_config_all()
                return self.send(200, {"ok": True, "restart": need_restart()})
            if self.path == "/api/trash/scan":
                return self.send(200, {"ok": start_trash_scan()})
            if self.path == "/api/trash/verify":
                n = len([r for r in _targets(body) if r["status"] == "dup" and not r["full"]])
                return self.send(200, {"ok": bool(start_trash_verify(body)), "count": n})
            if self.path == "/api/trash/preview":
                return self.send(200, p_trash_preview(body))
            if self.path == "/api/trash/restore":
                return self.send(200, {"ok": bool(start_trash_restore(body))})
            if self.path == "/api/trash/purge2":
                ok, err = start_trash_purge(body)
                return self.send(200, {"ok": bool(ok), "error": err or ("" if ok else "다른 작업이 진행 중입니다.")})
            if self.path == "/api/trash/restore-folder":
                return self.send(200, p_restore_folder(body))
            if self.path == "/api/backup/now":
                p = backup_state("수동", force=True)
                return self.send(200, {"ok": bool(p), "path": str(p or "")})
            if self.path == "/api/trash/rebuild":
                return self.send(200, {"ok": start_rebuild()})
            if self.path == "/api/purge":
                return self.send(200, {"ok": start_purge()})
            if self.path == "/api/engines/restart":
                err = restart_engine(body.get("name", ""))
                return self.send(200, {"ok": not err, "error": err})
        except Exception as ex:
            return self.send(500, {"error": str(ex)})
        self.send(404, "not found", "text/plain")


def need_restart():
    return (opt("port"), opt("engine_port_dupe"), opt("engine_port_json"), opt("engine_port_viewer"), opt("engine_port_iphone")) != RUN_PORTS


def main():
    global RUN_PORT, RUN_PORTS
    load_settings()
    RUN_PORT = opt("port")
    RUN_PORTS = (opt("port"), opt("engine_port_dupe"), opt("engine_port_json"), opt("engine_port_viewer"), opt("engine_port_iphone"))
    try:
        backup_state("시작")
    except Exception as ex:
        print("백업을 만들지 못했습니다:", ex)
    threading.Thread(target=backup_loop, daemon=True).start()
    print("엔진을 시작하는 중...", flush=True)
    ths = [threading.Thread(target=e.start, daemon=True) for e in ENGINES.values()]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    atexit.register(stop_engines)
    threading.Thread(target=heartbeat, daemon=True).start()
    srv = QuietServer(("127.0.0.1", RUN_PORT), H)
    url = f"http://127.0.0.1:{RUN_PORT}"
    print(f"준비 완료: {url}   (종료: Ctrl+C)")
    if C.ROOT.is_dir() and any((C.ROOT / o).is_dir() for o in C.ORDER):
        if opt("auto_scan") and ENGINES["json"].alive():
            try:   # 서버는 바로 열리고, 스캔은 화면의 진행 바에 표시됨
                ENGINES["json"].call("POST", "/api/rescan", b"{}", timeout=10)
            except EngineDown:
                pass
    else:
        print("※ 사진 폴더가 설정되지 않았거나 찾을 수 없습니다. 화면의 [⚙ 폴더설정] 에서 지정하세요.")
    if opt("auto_open"):
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_engines()
