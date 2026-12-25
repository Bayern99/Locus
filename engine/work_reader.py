"""Read the live work by its own checkpoint, independently of any topical snapshot."""

from collections import OrderedDict
from pathlib import Path
import re
import subprocess
import tempfile

from .catalog import Archive, HOME, allowed_notes, archive_dirs, pages_for, ranges, read_json
from .service import CACHE, checked_file

ERRATA = HOME / "atlas" / "registry" / "edition-errata.json"


def _edition_audit(source_id):
    """Errata and span corrections are registered per edition as data, not as code branches."""
    if not ERRATA.is_file():
        return {}
    return read_json(ERRATA).get("editions", {}).get(source_id, {})


def audit_notes(archive):
    rows = []
    for row in _edition_audit(archive.meta["source_id"]).get("errata", []):
        unit, pages, pattern, label, note = row["unit"], row["pages"], row["pattern"], row["label"], row["note"]
        file = archive.notes.get(unit)
        if not file:
            continue
        lines = [i for i, s in enumerate(file.read_text().splitlines(), 1) if re.search(pattern, s)]
        rows.append(dict(doc=file.relative_to(archive.root).as_posix(), pages=pages, label=label,
                         note=note, lines=lines, unit=unit))
    return rows


def title(file):
    with file.open(encoding="utf-8") as f:
        line = next(f, "")
    return line.strip().lstrip("# ").split(" — ")[-1] if line.startswith("#") else file.stem


def structure(archive, notes):
    groups = OrderedDict()
    corrections = {c["section"]: c for c in _edition_audit(archive.meta["source_id"]).get("spanCorrections", [])}
    for unit in archive.sections:
        sid = unit["section_id"]
        key = sid.split("-")[0]
        heading = unit.get("heading_path", sid)
        if key not in groups:
            filename = next((n for n in notes if n.startswith("chapters/" + key + "-")), None)
            labels = {"front": "前置部分", "intro": "引言", "back": "参考文献",
                      "notes": "注释", "bib": "参考文献", "index": "索引"}
            label = title(notes[filename]) if filename else labels.get(key, heading.split(">")[0].strip())
            groups[key] = dict(key=key, doc=filename, title=label, units=[])
        path = archive.notes.get(sid)
        doc = path.relative_to(archive.root).as_posix() if path else None
        spans = ranges(unit.get("source_span", ""))
        fix = corrections.get(sid)
        if fix and spans and spans[-1][1] == fix["whenLastPage"]:
            spans[-1] = (spans[-1][0], fix["setLastPage"])
        groups[key]["units"].append(dict(id=sid, heading=heading, title=title(path) if path else heading,
                                        span=unit.get("source_span", ""), pages=spans, doc=doc,
                                        boundary=unit.get("boundary", ""), status=unit["status"]))
    return list(groups.values())


def source_pages(archive):
    file = archive.root / "source.md"
    return pages_for(file) if file.is_file() else {}


def work_data(book=None, doc=None, page=None):
    dirs = archive_dirs()
    if not dirs:
        raise ValueError("没有找到精读档案，请检查 PALACE_READINGS")
    if book and book not in dirs:
        raise ValueError("这份作品已不在当前精读目录中")
    archive = Archive(dirs[book or next(iter(dirs))])
    notes = allowed_notes(archive)
    books = []
    for name, folder in dirs.items():
        info = read_json(folder / "checkpoint.json")["source"]
        books.append(dict(id=name, author="、".join(info.get("creators", [])), title=info["title"]))
    pages = source_pages(archive)
    if doc is None:
        doc = next((n for n in ("synthesis.md", "argument-map.md", "reading-map.md") if n in notes), next(iter(notes), ""))
    if doc not in notes:
        raise ValueError("在当前作品中找不到这份笔记")
    if doc == "source.md" and pages and page is None:
        page = min(pages)
    if page is not None and page not in pages:
        raise ValueError("此页不在作品的分页资料中")
    map_file = notes.get("argument-map.md")
    offsets = read_json(archive.root / "checkpoint.json").get("extraction", {}).get("printed_page_offsets", [])
    return dict(book=archive.descriptor(), books=books, doc=doc, page=page, pages=sorted(pages),
                offsets=offsets, files=list(notes), chapters=structure(archive, notes),
                checks=audit_notes(archive), argument=map_file.read_text() if map_file else "",
                text=pages[page] if page is not None else notes[doc].read_text())


def verified_pdf(archive):
    original = archive.original()
    expected = archive.meta["source_id"]
    if not original or original.suffix.lower() != ".pdf" or not re.fullmatch(r"sha256:[0-9a-f]{64}", expected):
        raise ValueError("没有可核对指纹的 PDF 原件")
    sha = expected[7:]
    stat = original.stat()
    if not checked_file(original, stat.st_size, stat.st_mtime_ns, sha):
        raise ValueError("PDF 原件已改变，请核对版次和精读档案")
    return original, sha


def page_file(archive, number):
    if number not in source_pages(archive):
        raise ValueError("页码超出作品范围")
    original, sha = verified_pdf(archive)
    folder = CACHE / sha
    out = folder / f"{number}.jpg"
    if not out.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            dest = Path(tmp) / "page"
            subprocess.run(["pdftoppm", "-f", str(number), "-l", str(number), "-scale-to", "1700",
                            "-jpeg", "-jpegopt", "quality=87", "-singlefile", str(original), str(dest)],
                           timeout=40, check=True, capture_output=True)
            dest.with_suffix(".jpg").replace(out)
    return out


HTML = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>阅读作品</title>
<link rel="stylesheet" href="/reader/work.css"><script type="module" src="/reader/work.js"></script>
</head><body><header id="bar"></header><div id="layout"><nav id="outline" aria-label="作品目录"></nav>
<main id="reading" aria-busy="true">正在读取作品…</main></div></body></html>"""


def handle_work(handler, u, qs):
    path = u.path
    try:
        if path in ("/works", "/works/"):
            handler.send_bytes(HTML.encode(), "text/html; charset=utf-8")
        elif path in ("/reader/work.js", "/reader/work.css"):
            handler.send_file(HOME / path[1:])
        elif path == "/api/work":
            page = int(qs["page"][0]) if "page" in qs else None
            handler.send_json(work_data(qs.get("book", [None])[0], qs.get("doc", [None])[0], page))
        elif path in ("/work/image", "/work/original"):
            archive = Archive(archive_dirs()[qs["book"][0]])
            handler.send_file(verified_pdf(archive)[0] if path == "/work/original"
                              else page_file(archive, int(qs["page"][0])))
        else:
            return False
    except (KeyError, ValueError, FileNotFoundError, subprocess.SubprocessError) as exc:
        handler.send_bytes(str(exc).encode(), "text/plain; charset=utf-8", 409)
    return True
