"""The edition, reading notes, and verified figures behind a Studio work."""

from collections import defaultdict
from functools import lru_cache
import re
from urllib.parse import urlencode

from . import atlas, section_figures
from .catalog import Archive, HOME, READ, READER_HEADING, archive_dirs, digest, read_json, safe_id
from .service import checked_file
from .work_reader import allowed_notes, audit_notes, source_pages, structure


REVISION = 1
LINE_RANGE = re.compile(r"^(?:source\.md[ #:]*)?(?:L|lines?\s+)(\d+)\s*(?:[–—-]\s*L?(\d+))?$", re.I)
MAX_PASSAGE = 1480
HEADING_LINE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE_LINE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
# Derived annotations: computed only from text and order that the fingerprint already covers.
DERIVED_KEYS = ("headingOnly", "noteSection", "layer", "mixedLayers")


def archive_for(work_id):
    work_id = safe_id(work_id)
    archives = archive_dirs()
    atlas_path = HOME / "atlas" / (work_id + ".json")
    alias = read_json(atlas_path)["book"] if atlas_path.is_file() else work_id
    archive_id = alias if alias in archives else work_id
    path = archives.get(archive_id)
    if not path:
        raise ValueError(f"找不到精读档案 {archive_id}")
    return Archive(path)


def work_url(archive_id, doc, **query):
    return "/works?" + urlencode({"book": archive_id, "doc": doc, **query})


def _parts(text):
    """Keep paragraph boundaries, and split very long paragraphs at sentence or word boundaries."""
    previous = 0
    line = 1
    blocks = re.finditer(r"\S.*?(?=\n[ \t]*\n|\Z)", text, re.S)
    for match in blocks:
        start, stop = match.span()
        line += text.count("\n", previous, start)
        while start < stop:
            end = stop
            if stop - start > MAX_PASSAGE:
                lo, hi = start + MAX_PASSAGE // 2, start + MAX_PASSAGE
                tail = text[lo:hi]
                choices = list(re.finditer(r"[。！？；]|[.!?](?=\s)|\n(?=[|#])", tail))
                if not choices:
                    choices = list(re.finditer(r"\s", tail))
                end = lo + choices[-1].end() if choices else hi
            part = text[start:end].strip()
            if part:
                last_line = line + text.count("\n", start, start + len(text[start:end].rstrip()))
                yield part, line, last_line
            line += text.count("\n", start, end)
            start = end
            while start < stop and text[start].isspace():
                line += text[start] == "\n"
                start += 1
        previous = stop


def _note_parts(markdown):
    """Yield each note passage with its heading context and the layers of the lines it holds.

    Headings form a stack by level, so a subheading inside the reader's own analysis stays the
    reader's. A passage that runs across a heading into another layer reports both layers.
    """
    stack = []

    def reader_now():
        return any(READER_HEADING.search(text) for _, text in stack)

    fence = None
    for part, lo, hi in _parts(markdown):
        lines = [line for line in part.splitlines() if line.strip()]
        layers = []
        headings = 0
        for line in lines:
            marker = FENCE_LINE.match(line)
            if marker:
                run = marker[1]
                if fence and run[0] == fence[0] and len(run) >= len(fence):
                    fence = None
                elif not fence:
                    fence = run
                layers.append("reader" if reader_now() else "note")
                continue
            match = None if fence else HEADING_LINE.match(line)
            if match:
                level = len(match[1])
                while stack and stack[-1][0] >= level:
                    stack.pop()
                stack.append((level, match[2].strip()))
                headings += 1
                continue
            layers.append("reader" if reader_now() else "note")
        bare = bool(lines) and headings == len(lines)
        if bare:
            layers = ["reader" if reader_now() else "note"]
        section = next((text for level, text in reversed(stack) if level >= 2), "")
        yield part, lo, hi, section, bare, sorted(set(layers))


def _fingerprint_view(result):
    """Leave derived annotations out of the fingerprint so adding them never stales saved editions."""
    refs = {k: {f: v for f, v in row.items() if f not in DERIVED_KEYS} for k, row in result["references"].items()}
    return dict(result, references=refs)


def _source_state(archive, raw_path, meta):
    original = archive.original()
    expected = meta.get("source_id", "")
    if meta.get("fingerprint_target") == "source.md" and meta.get("fingerprint_strength") == "strong":
        if not raw_path.is_file() or not re.fullmatch(r"sha256:[a-f0-9]{64}", expected):
            raise ValueError("缺少可核对的 source.md 原文转写")
        stat = raw_path.stat()
        if not checked_file(raw_path, stat.st_size, stat.st_mtime_ns, expected[7:]):
            raise ValueError("原文转写与档案指纹不符，请核对版本")
    if not original:
        return "text-only" if raw_path.is_file() else "notes-only"
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", expected) or meta.get("fingerprint_strength") == "weak":
        return "unverified"
    stat = original.stat()
    if not checked_file(original, stat.st_size, stat.st_mtime_ns, expected[7:]):
        raise ValueError(f"{archive.root.name} 的原件与档案指纹不符，请复核版次")
    return "verified-original"


def _source_ranges(raw, sections):
    """For non-paginated material, trust explicit spans or an unambiguous heading match."""
    lines = raw.splitlines()
    title_rows = []
    fence = None
    for n, line in enumerate(lines, 1):
        marker = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if marker:
            run = marker[1]
            if fence and run[0] == fence[0] and len(run) >= len(fence):
                fence = None
            elif not fence:
                fence = run
        title = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if title and not fence:
            title_rows.append((n, title[1]))
    bounds = []
    for row in sections:
        match = LINE_RANGE.fullmatch(row["locator"].strip())
        if match:
            lo, hi = int(match[1]), int(match[2] or match[1])
            if 1 <= lo <= hi <= len(lines):
                bounds.append((lo, hi, row["id"]))
            continue
        name = row["heading"].rsplit(">", 1)[-1].strip().casefold()
        candidates = [(idx, n) for idx, (n, title) in enumerate(title_rows) if title.casefold() == name]
        if len(candidates) == 1:
            idx, lo = candidates[0]
            hi = title_rows[idx + 1][0] - 1 if idx + 1 < len(title_rows) else len(lines)
            bounds.append((lo, hi, row["id"]))
    return bounds


def _curated(work_id, source_id):
    if not (HOME / "atlas" / (work_id + ".json")).is_file():
        return None
    work = atlas.load(work_id)
    if work["work"]["sourceId"] != source_id:
        raise ValueError(f"{work_id} 的图读与精读版次不符")
    return work


def _captioned_pages(pages):
    """Offer a source page when the extraction identifies a caption but no crop exists."""
    lead = re.compile(
        r"(?im)^ *(?:[>*#] *|\*\*)*(?:fig(?:ure)?\.?|table|图|表)\s*\d+(?:[.-]\d+)*\s*[:.：—｜– ]+\s*(?=\S)"
    )
    for page, text in pages.items():
        for match in lead.finditer(text):
            stop = text.find("\n", match.end())
            caption = text[match.start():stop if stop >= 0 else len(text)].strip(" #*>")
            if 15 <= len(caption) <= 600:
                yield {"p": page, "caption": caption}


def _asset_stamp(archive):
    """Use one stat signature to avoid reopening an unchanged book on every Studio request."""
    root = archive.root
    files = [root / name for name in ("checkpoint.json", "source.md", "argument-map.md", "reading-map.md",
                                      "synthesis.md", "contradictions.md", "palace.json")]
    files += list(archive.notes.values())
    files += sorted((root / "chapters").glob("*.md"))
    original = archive.original()
    if original:
        files.append(original)
    files += sorted((HOME / "atlas").glob("*/*.json"))
    files += sorted((HOME / "atlas").glob("*.json"))
    result = []
    for path in sorted(set(files)):
        try:
            stat = path.stat()
        except FileNotFoundError:
            continue
        result.append((str(path), stat.st_size, stat.st_mtime_ns))
    return tuple(result)


def build(work_id):
    archive = archive_for(work_id)
    return _build(work_id, str(archive.root), _asset_stamp(archive))


@lru_cache(maxsize=4)
def _build(work_id, root, _stamp):
    archive = Archive(root)
    checkpoint = read_json(archive.root / "checkpoint.json")
    meta = archive.meta
    source_file = archive.root / "source.md"
    source_state = _source_state(archive, source_file, meta)
    has_image = source_state == "verified-original" and meta.get("format", "").lower() == "pdf"
    archive_id = archive.root.name
    notes = allowed_notes(archive)
    curated_issue = None
    try:
        curated = _curated(work_id, meta["source_id"])
    except (OSError, ValueError) as err:
        curated, curated_issue = None, str(err)
    curated_work = curated["work"] if curated else {}
    sections = []
    chapters = []
    pages_by_section = defaultdict(list)
    for group in structure(archive, notes):
        chapter = {"id": group["key"], "title": group["title"], "sectionIds": []}
        for unit in group["units"]:
            status = unit["status"] if unit["doc"] or unit["status"] not in READ else "missing-note"
            section = dict(id=unit["id"], title=unit["title"], heading=unit["heading"], locator=unit["span"],
                           chapter=chapter["id"], status=status, pages=unit["pages"],
                           workUrl=work_url(archive_id, unit["doc"]) if unit["doc"] else "")
            sections.append(section)
            for lo, hi in unit["pages"]:
                for page in range(lo, hi + 1):
                    pages_by_section[page].append(section["id"])
            chapter["sectionIds"].append(section["id"])
        chapters.append(chapter)

    references = {}
    figures = {}
    section_status = {s["id"]: s["status"] for s in sections}
    reference_occurrences = defaultdict(int)

    def add(kind, text, locator, section_ids, url, identity, *, page=None, heading="", **extra):
        # Identity includes source edition and document or page plus exact text. Inserting other
        # paragraphs leaves earlier IDs alone. Content changes produce a new reference.
        stem = kind[0] + digest([meta["source_id"], kind, identity, text])[:12]
        reference_occurrences[stem] += 1
        occurrence = reference_occurrences[stem]
        ref_id = stem if occurrence == 1 else f"{stem}-{occurrence}"
        row = dict(kind=kind, text=text, locator=locator, sectionIds=section_ids, workUrl=url, **extra)
        if page is not None:
            row["page"] = page
            if has_image:
                row["imageUrl"] = "/work/image?" + urlencode({"book": archive_id, "page": page})
        if heading:
            row["heading"] = heading
        references[ref_id] = row
        return ref_id

    for row in sections:
        doc = archive.notes.get(row["id"])
        if not doc or row["status"] not in READ:
            continue
        path = doc.relative_to(archive.root).as_posix()
        markdown = doc.read_text(encoding="utf-8")
        row["noteIds"] = []
        for part, lo, hi, note_section, heading_only, layers in _note_parts(markdown):
            extra = {}
            if heading_only:
                extra["headingOnly"] = True
            if note_section:
                extra["noteSection"] = note_section
            # Never raise the reader's analysis to a note: any reader line makes the passage the reader's.
            if "reader" in layers:
                extra["layer"] = "reader"
                if len(layers) > 1:
                    extra["mixedLayers"] = layers
            row["noteIds"].append(add("note", part, f"{row['locator']} · 精读 L{lo}–{hi}", [row["id"]],
                                      row["workUrl"] + f"&line={lo}", path, heading=row["title"], lines=[lo, hi],
                                      **extra))
    for path, file in notes.items():
        if path.startswith("chapters/"):
            kind = "chapter"
            chapter = next((g for g in chapters if file.stem.partition("-")[0] == g["id"]), {})
            section_ids = chapter.get("sectionIds", [])
        else:
            kind = {"argument-map.md": "map", "reading-map.md": "map", "synthesis.md": "synthesis",
                    "contradictions.md": "contradictions"}.get(path)
            section_ids = []
        if kind:
            for part, lo, hi in _parts(file.read_text(encoding="utf-8")):
                add(kind, part, f"{path} · L{lo}–{hi}", section_ids,
                    work_url(archive_id, path, line=lo), path, lines=[lo, hi])

    pages = source_pages(archive)
    if pages:
        for page, raw in sorted(pages.items()):
            section_ids = pages_by_section[page]
            for part, lo, hi in _parts(raw):
                add("source", part, f"PDF p. {page}", section_ids,
                    work_url(archive_id, "source.md", page=page, line=lo), f"PDF:{page}",
                    page=page, lines=[lo, hi], sourceStatus=source_state,
                    read=page not in archive.unreadable and any(section_status[sid] in READ for sid in section_ids))
    elif source_file.is_file():
        raw = source_file.read_text(encoding="utf-8")
        bounds = _source_ranges(raw, sections)
        for part, lo, hi in _parts(raw):
            section_ids = [sid for start, stop, sid in bounds if start <= hi and stop >= lo]
            add("source", part, f"原文 L{lo}–{hi}", section_ids,
                work_url(archive_id, "source.md", line=lo), "source.md", lines=[lo, hi],
                sourceStatus=source_state, read=bool(section_ids) and all(section_status[sid] in READ for sid in section_ids))

    if curated:
        for ref in atlas.references(curated_work):
            page = ref["p"]
            add("atlas", ref["why"], f"核读图读 · PDF p. {page}", pages_by_section[page],
                work_url(archive_id, "source.md", page=page), "atlas:" + ref["key"],
                page=page, quote=ref["q"], chapter=ref["ch"])
        for node in curated_work.get("threads", []):
            for row in node["nodes"]:
                section_ids = sorted({sid for ref in row["refs"] for sid in pages_by_section[ref["p"]]})
                page = row["refs"][0]["p"]
                text = "\n".join([row.get("name") or row["cue"], "所见：" + row["seen"],
                                  "读法：" + row["read"], "限度：" + row["limit"]])
                add("atlas", text, f"核读图读 · {node['title']}", section_ids,
                    "/atlas?" + urlencode({"id": work_id, "thread": node["id"]}),
                    f"atlas:{node['id']}:{row['id']}", page=page)
        for edge in curated_work.get("edges", []):
            a, b = edge["from"], edge["to"]
            section_ids = list(dict.fromkeys(pages_by_section[a["p"]] + pages_by_section[b["p"]]))
            text = "\n".join([edge["title"], a["why"], b["why"], edge["result"], edge["ask"]])
            add("atlas", text, f"核读图读 · PDF p. {a['p']} ↔ {b['p']}", section_ids,
                "/atlas?" + urlencode({"id": work_id, "edge": edge["id"]}), "atlas:" + edge["id"])
    if has_image:
        figure_rows = section_figures.figures(
            {"id": work_id, "book": archive_id, "sourceId": meta["source_id"]}, pages
        )
        if curated:
            figure_rows += [r["fig"] for k in ("cases", "threads") for r in curated_work.get(k, []) if "fig" in r]
        else:
            covered_pages = {fig["p"] for fig in figure_rows}
            figure_rows += [fig for fig in _captioned_pages(pages) if fig["p"] not in covered_pages]
        for fig in figure_rows:
            page = fig["p"]
            fig_id = "f" + digest([meta["source_id"], page, fig.get("box"), fig["caption"]])[:12]
            entry = dict(locator=f"PDF p. {page}", text=fig["caption"], sectionIds=pages_by_section[page],
                         url="/work/image?" + urlencode({"book": archive_id, "page": page}),
                         workUrl=work_url(archive_id, "source.md", page=page), page=page, spots=fig.get("spots", []))
            if "box" in fig:
                entry["box"] = fig["box"]
            figures[fig_id] = entry

    checks = audit_notes(archive)
    for check in checks:
        add("contradictions", check["note"], check["label"], [check["unit"]],
            work_url(archive_id, check["doc"]), "audit:" + check["doc"])

    identity = dict(id=work_id, archive=archive_id, title=curated_work.get("name") or meta["title"],
                    creator="、".join(meta.get("creators", [])), edition=meta.get("edition", ""),
                    sourceId=meta["source_id"], sourceStatus=source_state,
                    format=meta.get("format", "markdown"), locatorPolicy=meta.get("locator_policy", ""),
                    questions=checkpoint["reading_plan"].get("user_questions", []),
                    scope=checkpoint["reading_plan"].get("scope", ""),
                    coverage=archive.descriptor()["coverage"])
    result = dict(identity, sections=sections, chapters=chapters, references=references, figures=figures,
                  curatedRelease=curated.get("release") if curated else None)
    if curated_issue:
        result["curatedIssue"] = curated_issue
    result["fingerprint"] = digest([REVISION, _fingerprint_view(result)])
    return result
