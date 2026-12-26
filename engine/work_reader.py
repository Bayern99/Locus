"""Chapters, sections and source pages of one reading archive, read from its own checkpoint."""

from collections import OrderedDict

from .catalog import pages_for, ranges


def title(file):
    with file.open(encoding="utf-8") as f:
        line = next(f, "")
    return line.strip().lstrip("# ").split(" — ")[-1] if line.startswith("#") else file.stem


def structure(archive, notes):
    groups = OrderedDict()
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
        groups[key]["units"].append(dict(id=sid, heading=heading, title=title(path) if path else heading,
                                        span=unit.get("source_span", ""), pages=ranges(unit.get("source_span", "")),
                                        doc=doc, boundary=unit.get("boundary", ""), status=unit["status"]))
    return list(groups.values())


def source_pages(archive):
    file = archive.root / "source.md"
    return pages_for(file) if file.is_file() else {}
