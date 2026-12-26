"""Extend ordinary reading without changing study routes or frozen assets."""
from http.server import ThreadingHTTPServer
import json
from threading import Lock
from urllib.parse import urlsplit, parse_qs

from . import atlas, catalog, continuation, diagrams, inquiries, reasons
from .catalog import canonical
from .service import Handler, live, APP_ID
from .work_reader import handle_work

MODEL_LOCK = Lock()
ASSETS = {
    "/reader/" + name
    for name in (
        "app.js", "style.css", "bridge.js", "bridge.css",
        "inquiry.css", "inquiry.js", "journal.js",
        "atlas.js", "atlas.css", "plates.js", "connections.js", "recall.js", "recall.css",
        "cast.js", "cast.css", "roles.js", "diagrams.js", "diagrams.css",
        "logic.js", "reasons.js", "reason-views.js", "reasons.css",
        "reason-trial.js", "reason-trial.css", "personal-rule.js", "personal-rule.css",
        "work.js", "work.css",
    )
}
IMPORTS = ('<script type="importmap">{"scopes":{"/web/palace.js":'
           '{"/web/catalog.js":"/reader/bridge.js"}}}</script>')


def ordinary(topic, version, bridge):
    page = (catalog.HOME / "web/index.html").read_text()
    page = (
        page.replace("<title>记忆宫殿</title>", "<title>Locus</title>")
        .replace('aria-label="记忆宫殿，返回当前专题"', 'aria-label="Locus，返回当前专题"')
        .replace("<span>记忆宫殿</span>", "<span>Locus</span>")
    )
    data = canonical(dict(topic, release=version)).decode().replace("<", "\\u003c")
    head = '<script id="argument-data" type="application/json">'+data+'</script>'
    if topic.get("synthesis"):
        head += ('<link rel="stylesheet" href="/reader/style.css">'
                 '<script type="module" src="/reader/app.js"></script>')
    if bridge:
        page = page.replace("<head>", "<head>"+IMPORTS)
        head += ('<link rel="stylesheet" href="/reader/bridge.css">'
                 '<script type="module" src="/reader/bridge.js"></script>')
    return page.replace("</head>", head+"</head>")


class Reader(Handler):
    def do_GET(self):
        u = urlsplit(self.path)
        qs = parse_qs(u.query)
        try:
            if u.path == "/health":
                return self.send_json({
                    "app": APP_ID, "product": "Locus", "root": str(catalog.HOME),
                    "inquiries": 1, "atlas": 1, "diagrams": 1, "reasons": 1,
                })
            if u.path in ASSETS:
                return self.send_file(catalog.HOME / u.path.lstrip("/"))
            if u.path == "/export":
                return self.send_file(catalog.HOME / "reader/export.html")
            if u.path == "/inquiry":
                return self.send_file(catalog.HOME / "reader/inquiry.html")
            if u.path == "/atlas":
                return self.send_file(catalog.HOME / "reader/atlas.html")
            if u.path == "/api/atlases":
                return self.send_json(atlas.catalog())
            if u.path == "/api/atlas":
                return self.send_json(atlas.load(qs["id"][0]))
            if u.path == "/api/inquiries":
                return self.send_json(inquiries.catalog())
            if u.path == "/api/inquiry":
                row = inquiries.inspect(qs["id"][0], qs.get("rev", [None])[0])
                return self.send_json(row)
            if handle_work(self, u, qs):
                return
        except (KeyError, OSError, ValueError) as exc:
            return self.send_bytes(str(exc).encode(), "text/plain; charset=utf-8", 409)
        if u.path == "/" and "1" not in qs.get("study", []):
            try:
                topic, manifest = live(qs.get("topic", ["taosi"])[0], qs.get("release", [None])[0])
                bridge = "places" not in qs
                if topic.get("synthesis") or bridge:
                    html = ordinary(topic, manifest["release"], bridge)
                    return self.send_bytes(html.encode(), "text/html; charset=utf-8")
            except (ValueError, KeyError, FileNotFoundError):
                pass
        return super().do_GET()

    def do_POST(self):
        host = self.headers.get("Host", "")
        if (host not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
                or self.headers.get("Origin") != "http://" + host
                or self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        if self.path not in ("/api/continue/prepare", "/api/continue/supply", "/api/continue/run",
                             "/api/atlas/passage", "/api/diagram/list", "/api/diagram/start", "/api/diagram/status",
                             "/api/reason/list", "/api/reason/start", "/api/reason/status"):
            return self.send_error(404)
        mode = self.path.split("/")[-1]
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 512000:
                raise ValueError("请求过大或为空")
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError("请求体须为 JSON 对象")
            reading = reasons if self.path.startswith("/api/reason/") else diagrams
            if mode == "list":
                return self.send_json(reading.listing(request))
            if mode == "start":
                return self.send_json(reading.start(request,MODEL_LOCK))
            if mode == "status":
                return self.send_json(reading.status(request))
            if mode == "passage":
                return self.send_json(atlas.passage(atlas.current(request),request))
            if mode == "run" and not MODEL_LOCK.acquire(blocking=False):
                return self.send_bytes("已有一个续问正在处理".encode(), "text/plain; charset=utf-8",409)
            try:
                reply = continuation.respond(request, mode)
            finally:
                if mode == "run":
                    MODEL_LOCK.release()
            self.send_json(reply)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (KeyError, TypeError, ValueError, OSError) as exc:
            self.send_bytes(str(exc).encode(), "text/plain; charset=utf-8", 409)


def serve(port):
    with ThreadingHTTPServer(("127.0.0.1", port), Reader) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()

