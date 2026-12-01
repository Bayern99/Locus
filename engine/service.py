"""Loopback reader. Serve only published evidence, registered originals and participant assets."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .catalog import (Archive, HOME, allowed_notes, archive_dirs, canonical, hash_file, note_link,
                      pages_for, read_json, safe_id, split_pages, upstream_file)
from .baseline import books as frozen_books
from .releases import folder, released, topic_root

APP_ID = "deep-reading-palace-v1"
CACHE = HOME / ".cache" / "pages"


@lru_cache(maxsize=24)
def snapshot(release):
    return read_json(release / "topic.json"), read_json(release / "manifest.json")


def release_dir(topic, version=None):
    release = folder(topic) / "releases" / safe_id(version) if version else released(folder(topic))
    if not release or not (release / "manifest.json").is_file():
        raise ValueError("专题尚未发布")
    return release


def live(topic, version=None):
    return snapshot(release_dir(topic, version))


@lru_cache(maxsize=128)
def checked_file(path, size, timestamp, expected):
    return hash_file(path) == expected


def original_for(topic, src_id, version=None):
    content, manifest = live(topic, version)
    src = next((s for s in content["sources"] if s["id"] == src_id), None)
    if not src:
        raise FileNotFoundError(src_id)
    if src.get("archive"):
        path = Archive(archive_dirs()[src["archive"]]).original()
    else:
        path = upstream_file(folder(topic), src)
    expected = manifest["inputs"]["sourceVerification"][src_id]["sha256"]
    if not path or not expected:
        raise ValueError("此来源没有已核验的本地原件")
    s = path.stat()
    if not checked_file(path, s.st_size, s.st_mtime_ns, expected):
        raise ValueError("原件版本已改变，请运行 impact 并复核")
    return path, expected


def page_image(topic, src, num, version=None):
    _, manifest = live(topic, version)
    proof = manifest["inputs"]["sourceVerification"][src]
    leaf = proof.get("leaves", {}).get(str(num))
    expected = leaf or proof["sha256"]
    if not expected or not 1 <= num <= 100000:
        raise ValueError("页码或文件类型无效")
    cache = CACHE / expected
    dest = cache / f"{num}.jpg"
    if dest.is_file():
        return dest
    if leaf:
        path = release_dir(topic, version) / "leaves" / src / f"{num}.pdf"
        s = path.stat()
        if not checked_file(path, s.st_size, s.st_mtime_ns, expected):
            raise ValueError("已存原版单页指纹不符")
        physical = 1
    else:
        path, _ = original_for(topic, src, version)
        physical = num
    if path.suffix.lower() != ".pdf":
        raise ValueError("页图需要 PDF 原件")
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        out = Path(temp) / "page"
        command = ["pdftoppm", "-f", str(physical), "-l", str(physical), "-scale-to", "1700", "-jpeg",
                   "-jpegopt", "quality=87", "-singlefile", str(path), str(out)]
        proc = subprocess.run(command, capture_output=True, timeout=40)
        image = out.with_suffix(".jpg")
        if proc.returncode or not image.is_file():
            raise ValueError(f"无法渲染 PDF {num}")
        image.replace(dest)
    return dest


def warm_pages(topic):
    content, _ = live(topic)
    keys = sorted({(e["source"], p) for e in content["evidence"] for p in e.get("pages", [])
                   if any(l["kind"] == "page" for l in e["links"])})
    with ThreadPoolExecutor(max_workers=4) as pool:
        images = list(pool.map(lambda key: page_image(topic, *key), keys))
    return {"pages": len(images), "bytes": sum(f.stat().st_size for f in images)}


def baseline_catalog(topic, version=None):
    if version:
        result = []
        for slug, book, notes in frozen_books(topic, version):
            suffix = f"?topic={quote(topic)}&baseline={quote(version)}"
            base = "/note/" + quote(slug, safe="") + "/"
            original = (f"/original/{topic}/{book['source']}?release={quote(version)}"
                        if book["format"] == "pdf" else base + "source.md" + suffix)
            result.append({"id":book["source"],"title":book["title"],"edition":book["edition"],"original":original,
                           "source":base + "source.md"+suffix, "notes":[{"name":n,"url":base+quote(n)+suffix}
                           for n in notes if n!="source.md"]})
        return result
    content, _ = live(topic)
    dirs, result = archive_dirs(), []
    for s in content["sources"]:
        if not s.get("archive"):
            continue
        archive = Archive(dirs[s["archive"]])
        keys = allowed_notes(archive)
        notes = [{"name": rel, "url": note_link(archive, p)} for rel,p in keys.items() if rel != "source.md"]
        result.append({"id": s["id"], "title": s["title"], "edition": s["edition"],
                       "original": f"/original/{topic}/{s['id']}" if archive.original() and archive.meta.get("format") == "pdf" else note_link(archive, archive.root / "source.md"),
                       "notes": notes, "source": note_link(archive, archive.root / "source.md")})
    return result


def snippets(text, needle):
    pos = text.casefold().find(needle)
    if pos < 0:
        return None
    return " ".join(text[max(0, pos-55):pos+len(needle)+105].split())


def search(topic, query, version=None):
    q = query.strip().casefold()
    if not q or len(q) > 160:
        return []
    if version:
        result = []
        for slug, book, notes in frozen_books(topic, version):
            href = "/note/" + quote(slug, safe="") + "/"
            suffix = f"?topic={quote(topic)}&baseline={quote(version)}"
            candidates = [(k,txt,href+quote(k)+suffix) for k,txt in notes.items() if k!="source.md"]
            raw = notes.get("source.md","")
            pages = split_pages(raw)
            if pages:
                candidates.extend((f"PDF {p}",txt,f"/page/{topic}/{book['source']}/{p}?release={version}") for p,txt in pages.items())
            else:
                candidates.append(("source.md",raw,href+"source.md"+suffix))
            hits = [(min(15,txt.casefold().count(q)),k,snippet,url) for k,txt,url in candidates if (snippet:=snippets(txt,q))]
            result.extend({"book":book["title"],"name":k,"snippet":s,"url":url} for _,k,s,url in sorted(hits,key=lambda h:-h[0])[:35])
        return result
    content, _ = live(topic)
    result = []
    dirs = archive_dirs()
    for s in content["sources"]:
        if not s.get("archive"):
            continue
        archive = Archive(dirs[s["archive"]])
        candidates = []
        for name, path in allowed_notes(archive).items():
            if name == "source.md":
                continue
            txt = path.read_text(encoding="utf-8")
            snippet = snippets(txt, q)
            if snippet:
                candidates.append((min(15, txt.casefold().count(q)), name, snippet, note_link(archive, path)))
        source_path = archive.root / "source.md"
        if source_path.is_file():
            page_data = pages_for(source_path)
            if page_data:
                for p, txt in page_data.items():
                    snippet = snippets(txt, q)
                    if snippet:
                        candidates.append((min(15, txt.casefold().count(q)), f"PDF {p}", snippet, f"/page/{topic}/{s['id']}/{p}"))
            else:
                txt = source_path.read_text(encoding="utf-8")
                snippet = snippets(txt, q)
                if snippet:
                    candidates.append((1, "source.md", snippet, note_link(archive, source_path)))
        for _, name, snippet, url in sorted(candidates, key=lambda x: -x[0])[:35]:
            result.append({"book": s["title"], "name": name, "snippet": snippet, "url": url})
    return result


def note_page(archive_slug, name, topic=None, version=None, baseline=None):
    if baseline:
        for slug, info, notes in frozen_books(topic,baseline):
            if slug == archive_slug and name in notes:
                return format_note(info["title"],name,notes[name])
        raise FileNotFoundError(name)
    if version:
        release = release_dir(topic, version)
        content, _ = snapshot(release)
        src = next((s for s in content["sources"] if s.get("archive") == archive_slug), None)
        file = (release / "notes" / archive_slug / name).resolve()
        if not src or not file.is_relative_to(release / "notes") or not file.is_file():
            raise FileNotFoundError(name)
        return format_note(src["title"], name, file.read_text(encoding="utf-8"))
    valid = {s["archive"] for topic in listed_topics() for s in live(topic["id"])[0]["sources"] if s.get("archive")}
    if archive_slug not in valid:
        raise FileNotFoundError(archive_slug)
    archive = Archive(archive_dirs()[archive_slug])
    file = allowed_notes(archive).get(name)
    if not file:
        raise FileNotFoundError(name)
    return format_note(archive.meta["title"], name, file.read_text(encoding="utf-8"))


def format_note(book, name, text):
    title = escape(name)
    txt = escape(text)
    return ("<!doctype html><html lang='zh-CN'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{title}</title><style>body{{max-width:54rem;margin:3rem auto;padding:0 1.2rem;background:#f9f6ee;color:#241f1a}}"
            "pre{white-space:pre-wrap;overflow-wrap:anywhere;font:1.04rem/1.95 system-ui}h1{font-size:1.3rem}</style>"
            f"<h1>{escape(book)}</h1><p>{title}</p><pre>{txt}</pre></html>").encode()


def listed_topics():
    result = []
    for path in sorted(topic_root().glob("*/releases/current")):
        t = live(path.parents[1].name)[0]
        result.append({"id": t["id"], "title": t["title"]})
    return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Queries and study responses do not belong in the server diagnostics.
        pass

    def send_bytes(self, data, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_json(self, value):
        self.send_bytes(canonical(value), "application/json; charset=utf-8")

    def send_file(self, path):
        if not path.is_file():
            raise FileNotFoundError(path.name)
        mime = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        size = path.stat().st_size
        low, high, status = 0, size - 1, 200
        byte_range = self.headers.get("Range")
        if byte_range:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", byte_range)
            if not match or not (match[1] or match[2]):
                self.send_error(416)
                return
            if match[1]:
                low = int(match[1])
                high = min(int(match[2]), size - 1) if match[2] else size - 1
            else:
                low = max(0, size - int(match[2]))
            if not 0 <= low <= high < size:
                self.send_error(416)
                return
            status = 206
        self.send_response(status)
        self.send_header("Content-Type", mime + ("; charset=utf-8" if mime.startswith("text/") else ""))
        self.send_header("Content-Length", str(high - low + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, no-cache")
        if mime == "application/pdf":
            self.send_header("Content-Disposition", "inline")
        if status == 206:
            self.send_header("Content-Range", f"bytes {low}-{high}/{size}")
        self.end_headers()
        if self.command != "HEAD":
            with path.open("rb") as f:
                f.seek(low)
                remaining = high - low + 1
                while remaining:
                    data = f.read(min(remaining, 128 * 1024))
                    if not data:
                        break
                    self.wfile.write(data)
                    remaining -= len(data)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urlsplit(self.path)
        bits = [unquote(b) for b in u.path.split("/") if b]
        qs = parse_qs(u.query)
        try:
            if any(b.startswith(".") or "/" in b or "\\" in b for b in bits):
                raise FileNotFoundError()
            topic = safe_id(qs.get("id", qs.get("topic", ["taosi"]))[0])
            version = qs.get("release", [None])[0]
            if not bits:
                return self.send_file(HOME / "web/index.html")
            if bits == ["health"]:
                return self.send_json({"app": APP_ID, "root": str(HOME)})
            if bits == ["api", "topics"]:
                return self.send_json(listed_topics())
            if bits == ["api", "topic"]:
                t, manifest = live(topic, version)
                return self.send_json(dict(t, release=manifest["release"]))
            if bits == ["api", "baseline"]:
                return self.send_json(baseline_catalog(topic, version))
            if bits == ["api", "search"]:
                return self.send_json(search(topic, qs.get("q", [""])[0], version))
            if bits[0] == "page" and len(bits) == 4:
                return self.send_file(page_image(safe_id(bits[1]), safe_id(bits[2]), int(bits[3]), version))
            if bits[0] == "original" and len(bits) == 3:
                path, _ = original_for(safe_id(bits[1]), safe_id(bits[2]), version)
                if path.suffix.lower() != ".pdf":
                    raise FileNotFoundError()
                return self.send_file(path)
            if bits[0] == "note" and len(bits) >= 3:
                return self.send_bytes(note_page(bits[1], "/".join(bits[2:]), topic, version, qs.get("baseline", [None])[0]), "text/html; charset=utf-8")
            if bits[0] == "proof" and len(bits) >= 4:
                release = release_dir(safe_id(bits[1]), safe_id(bits[2]))
                content, manifest = snapshot(release)
                name = "/".join(bits[3:])
                expected = manifest["inputs"]["auditFiles"].get(name)
                if not expected:
                    raise FileNotFoundError()
                path = release / "audit" / name
                stat = path.stat()
                if not checked_file(path,stat.st_size,stat.st_mtime_ns,expected):
                    raise ValueError("核证附件的指纹不符")
                if path.suffix.lower() == ".md":
                    return self.send_bytes(format_note(content["title"],name,path.read_text(encoding="utf-8")),"text/html; charset=utf-8")
                if path.suffix.lower() in (".pdf",".png",".jpg",".jpeg",".webp"):
                    return self.send_file(path)
                raise FileNotFoundError()
            if bits == ["baseline"]:
                return self.send_file(HOME / "engine/baseline.html")
            if bits[0] == "web" and bits[-1].split(".")[-1] in {"js","css","html","woff2","png","jpg","svg","webp","ico"}:
                path = (HOME / Path(*bits)).resolve()
                if path.is_relative_to((HOME / "web").resolve()):
                    return self.send_file(path)
            if bits[0] == "study":
                if len(bits) == 1:
                    if not u.path.endswith("/"):
                        self.send_response(308)
                        self.send_header("Location", "/study/" + (("?" + u.query) if u.query else ""))
                        self.end_headers()
                        return
                    return self.send_file(HOME / "study/index.html")
                if (len(bits) == 2 and bits[1] in {"index.html","app.js","style.css","lock.json"} or
                    len(bits) == 3 and bits[1] == "items" and bits[2].endswith(".json")):
                    return self.send_file(HOME / Path(*bits))
            raise FileNotFoundError()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except FileNotFoundError:
            self.send_error(404)
        except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
            self.send_bytes(str(exc).encode(), "text/plain; charset=utf-8", 409)


def serve(port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"http://127.0.0.1:{server.server_port}/", flush=True)
    server.serve_forever()
