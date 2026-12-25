"""Extend ordinary reading without changing study routes or frozen assets."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit, parse_qs

from . import (
    atlas,
    catalog,
    composition,
    concepts,
    config,
    continuation,
    diagrams,
    editorial,
    inquiries,
    monograph,
    notebook,
    reasons,
    resonance,
    runner,
    wiki,
)
from .catalog import HOME, canonical, safe_id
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
        "studio.js", "studio-logic.js", "studio-viz.js", "studio.css",
        "exhibit-host.js", "concept-view.js",
    )
}
ASSETS.update(
    "/reader/" + module + ext
    for module in (
        "edition", "frontispiece", "scene", "evidence", "experiment",
        "rehearse", "routes", "my-argument", "lenses", "notebook", "overview",
        "theatre-home", "landscape", "exhibits", "epistemic", "interject", "workshop",
    )
    for ext in (".js", ".css")
)
_ALLOWED_ASSET_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
IMPORTS = ('<script type="importmap">{"scopes":{"/web/palace.js":'
           '{"/web/catalog.js":"/reader/bridge.js"}}}</script>')


def _runtime_overrides(request):
    mapping = (
        ("backend", ("backend",)),
        ("model", ("model",)),
        ("fast_model", ("fast_model", "fastModel")),
        ("effort", ("effort",)),
        ("fast_effort", ("fast_effort", "fastEffort")),
    )
    out = {}
    for target, keys in mapping:
        for k in keys:
            val = request.get(k)
            if val is not None and str(val).strip():
                out[target] = str(val).strip()
                break
    return out


def _resolve_asset_file(scope, ident, filename):
    if scope not in ("work", "concept"):
        raise ValueError(f"不支持的资源范围: {scope!r}")
    ident = safe_id(ident)
    if (
        not isinstance(filename, str)
        or not filename
        or "/" in filename
        or "\\" in filename
        or ".." in filename
        or filename.startswith(".")
        or Path(filename).name != filename
    ):
        raise ValueError(f"无效文件名: {filename!r}")
    if Path(filename).suffix.lower() not in _ALLOWED_ASSET_EXTS:
        raise ValueError(f"不支持的图片格式: {filename!r}")
    base_home = catalog.HOME
    if scope == "work":
        allowed_dirs = (
            base_home / "palace" / "works" / ident / "assets",
            base_home / ".cache" / "studio" / ident / "visuals",
        )
    else:
        allowed_dirs = (
            base_home / "palace" / "concepts" / ident / "assets",
            base_home / ".cache" / "concepts" / ident / "visuals",
        )
    for base_dir in allowed_dirs:
        resolved_dir = base_dir.resolve()
        candidate = (base_dir / filename).resolve()
        if candidate.is_relative_to(resolved_dir) and candidate.is_file():
            return candidate
    raise FileNotFoundError(filename)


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
                    "studio": 1, "monograph": 1, "editions": 1, "notebook": 1,
                    "v2": 1, "concepts": 1, "resonance": 1,
                })
            if u.path in ASSETS:
                return self.send_file(catalog.HOME / u.path.lstrip("/"))
            if u.path in ("/studio", "/studio/"):
                return self.send_file(catalog.HOME / "reader/edition.html")
            if u.path == "/studio/reference":
                return self.send_file(catalog.HOME / "reader/studio.html")
            if u.path == "/api/studio/edition":
                # The insertion order is reading order, including splits on a single line.
                view = composition.load(qs["id"][0], qs.get("edition", [""])[0])
                return self.send_bytes(composition.encode(view).encode(), "application/json; charset=utf-8")
            if u.path == "/api/studio/concepts":
                return self.send_json({"concepts": concepts.list_concepts()})
            if u.path == "/api/studio/concept":
                slug = qs["slug"][0] if "slug" in qs else qs["id"][0]
                view = concepts.load_concept(slug, qs.get("edition", [""])[0])
                return self.send_bytes(composition.encode(view).encode(), "application/json; charset=utf-8")
            if u.path == "/api/studio/resonance":
                return self.send_json(resonance.load_resonance())
            if u.path == "/api/studio/models":
                rt = config.runtime_config()
                return self.send_json({
                    "runtime": rt,
                    "models": runner.list_pi_models(),
                    "backend": rt["backend"],
                    "deep": rt["deep"],
                    "fast": rt["fast"],
                    "chrome": rt["chrome"],
                })
            if u.path == "/api/studio/asset":
                return self.send_file(_resolve_asset_file(qs["scope"][0], qs["id"][0], qs["file"][0]))
            if u.path in ("/api/studio/notebook", "/api/studio/compare"):
                work = qs["id"][0]
                row = composition.open_edition(work, qs.get("edition", [""])[0])
                f = composition.book_for(work, row)
                if u.path.endswith("/notebook"):
                    result = notebook.build(f, row)
                else:
                    earlier = composition.open_edition(work, qs["against"][0])
                    if not row or not earlier:
                        raise ValueError("请选择同一作品的两份读法")
                    result = notebook.compare(f, earlier, row)
                return self.send_bytes(composition.encode(result).encode(), "application/json; charset=utf-8")
            if u.path == "/api/studio/corpus":
                return self.send_json(composition.catalog())
            if u.path == "/api/studio/work":
                return self.send_json(wiki.load_work(qs["id"][0]))
            if u.path == "/api/studio/monograph":
                work = qs["id"][0]
                if monograph.is_reference_work(work):
                    return self.send_json(monograph.open_monograph(work))
                edition = composition.load(work, qs.get("edition", [""])[0])["edition"]
                if not edition:
                    raise ValueError("这部作品还没有对应当前档案的研读版本。请在 /studio 编创全篇。")
                return self.send_json(edition)
            if u.path == "/api/studio/argdown":
                data = composition.argument(qs["id"][0], qs.get("arg", [None])[0], qs.get("edition", [""])[0], qs.get("part", [None])[0])
                return self.send_bytes(data.encode("utf-8"), "text/plain; charset=utf-8")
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
                             "/api/reason/list", "/api/reason/start", "/api/reason/status",
                             "/api/studio/compose", "/api/studio/job", "/api/studio/compile", "/api/studio/ingest",
                             "/api/studio/probe", "/api/studio/concept/compose", "/api/studio/resonance/check",
                             "/api/studio/link"):
            return self.send_error(404)
        mode = self.path.split("/")[-1]
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if self.path == "/api/studio/compile":
                res = composition.compile_all()
                return self.send_json({"compiled": res["compiled"]})
            if not 0 < size <= 512000:
                raise ValueError("请求过大或为空")
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError("请求体须为 JSON 对象")
            if self.path == "/api/studio/compose":
                return self.send_json(composition.start(request, MODEL_LOCK))
            if self.path == "/api/studio/job":
                ident = request["job"]
                action = request.get("action", "")
                if ident in concepts.JOBS or (request.get("scope") == "concept" and ident not in composition.JOBS):
                    return self.send_json(concepts.status(ident, action))
                return self.send_json(composition.status(ident, action))
            if self.path == "/api/studio/probe":
                scope = request.get("scope") or "work"
                ident = request.get("ident") or request.get("id") or request.get("slug") or ""
                if not ident:
                    raise ValueError("缺少作品或概念标识")
                raw_part = request.get("part")
                part = int(raw_part) if raw_part not in (None, "") else None
                rt = _runtime_overrides(request)
                record = editorial.probe_local(
                    scope,
                    ident,
                    question=request["question"],
                    edition=request.get("edition", ""),
                    part=part,
                    ref=request.get("ref", ""),
                    excerpt=request.get("excerpt", ""),
                    runtime=rt or None,
                )
                return self.send_json({"probe": record})
            if self.path == "/api/studio/concept/compose":
                payload = dict(request)
                slug_val = payload.get("slug")
                if slug_val and (not payload.get("concept") or payload.get("concept") == slug_val):
                    try:
                        existing = concepts.open_concept(slug_val, payload.get("edition", ""))
                        if existing and existing.get("content", {}).get("concept"):
                            payload["concept"] = existing["content"]["concept"]
                    except (ValueError, OSError):
                        pass
                return self.send_json(concepts.start(payload, MODEL_LOCK))
            if self.path == "/api/studio/resonance/check":
                if not MODEL_LOCK.acquire(blocking=False):
                    return self.send_bytes("本机正在运行另一个模型任务，完成后可继续。".encode(), "text/plain; charset=utf-8", 409)
                try:
                    new_work_id = (
                        request.get("newWorkId")
                        or request.get("new_work_id")
                        or request.get("work")
                        or request.get("id")
                        or ""
                    )
                    target_work_id = (
                        request.get("targetWorkId")
                        or request.get("target_work_id")
                        or request.get("target")
                        or None
                    )
                    if not new_work_id:
                        local = resonance.load_resonance()
                        pool = local.get("candidates") or local.get("verifiedInvitations") or []
                        if pool:
                            new_work_id = pool[0].get("newWorkId", "")
                            if not target_work_id:
                                target_work_id = pool[0].get("targetWorkId") or None
                        if not new_work_id:
                            works_list = composition.catalog().get("works", [])
                            if works_list:
                                new_work_id = works_list[0]["id"]
                    else:
                        work_ids = {w["id"] for w in composition.catalog().get("works", [])}
                        if new_work_id not in work_ids:
                            try:
                                c_row = concepts.open_concept(new_work_id)
                            except (ValueError, OSError):
                                c_row = None
                            if c_row and c_row.get("content", {}).get("works"):
                                c_works = c_row["content"]["works"]
                                new_work_id = c_works[0]
                                if not target_work_id and len(c_works) > 1:
                                    target_work_id = c_works[1]
                    if not new_work_id:
                        raise ValueError("馆藏中没有可供核查的作品")
                    rt = _runtime_overrides(request)
                    checked = resonance.deep_resonance_check(
                        new_work_id,
                        target_work_id,
                        runtime=rt or None,
                        packets=bool(request.get("packets", False)),
                    )
                    return self.send_json(checked)
                finally:
                    MODEL_LOCK.release()
            if self.path == "/api/studio/link":
                raw_path = request.get("path") or request.get("project_dir") or request.get("project") or ""
                if not isinstance(raw_path, str) or not raw_path.strip() or "\x00" in raw_path:
                    raise ValueError("请提供有效的研究项目目录路径")
                init_manifest = bool(request.get("initManifest", request.get("init_manifest", False)))
                linked = config.register_project(raw_path.strip(), catalog.HOME, init_manifest=init_manifest)
                compiled = composition.compile_all()
                corpus = composition.catalog()
                return self.send_json({
                    "linked": linked,
                    "status": config.project_status(catalog.HOME),
                    "compiled": compiled["compiled"],
                    "works": corpus["works"],
                })
            if self.path == "/api/studio/ingest":
                created = wiki.ingest_markdown(
                    slug=request.get("slug", ""),
                    title=request["title"],
                    creator=request.get("creator", ""),
                    markdown_text=request["markdown"],
                    domain=request.get("domain", "通用材料"),
                    year=request.get("year", ""),
                )
                return self.send_json({"id": created["id"], "title": created["title"]})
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

