"""Read the real deep-reading checkpoint format and address evidence in its edition."""
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote

from . import config

HOME = Path(__file__).resolve().parents[1]
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}\Z")
PAGE = re.compile(r"^<!--\s*pdf-page:\s*(\d+)(?:\s+via=[^>]*)?\s*-->[ \t]*(?:\n|$)", re.M)
SPAN = re.compile(r"PDF\s+(?:pp?\.?\s*)?(\d+)(?:\s*[-–—]\s*(\d+))?", re.I)
READ = {"read", "targeted-read"}

# Note sections that record the reader's own analysis rather than the work. Matched by role, not by
# one archive's wording, so English and Chinese notes from any project are covered.
READER_HEADING = re.compile(
    r"我们的分析|本研究的启发|对本研究|读者(?:判断|分析|笔记)|our (?:own )?analysis|implications? for (?:this|our|the) "
    r"(?:research|project|study|work)|reader'?s? (?:notes?|analysis|response)|my (?:notes?|analysis|response)",
    re.I,
)


def safe_id(value):
    if not isinstance(value, str) or not SAFE_ID.fullmatch(value):
        raise ValueError(f"无效标识 {value!r}")
    return value


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def hash_file(path):
    hash_ = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            hash_.update(chunk)
    return hash_.hexdigest()


def roots():
    return config.reading_roots(HOME)


def archive_dirs():
    found = {}
    for root in roots():
        try:
            if not root.exists():
                continue
            candidates = sorted(root.glob("*/checkpoint.json"))
        except OSError:
            continue
        for p in candidates:
            if p.parent.name in found and p.parent.resolve() != found[p.parent.name]:
                raise ValueError(f"档案目录名重复 {p.parent.name}，请分别指定 LOCUS_READINGS")
            found[p.parent.name] = p.parent.resolve()
    return found


def ranges(span):
    return [(int(m[1]), int(m[2] or m[1])) for m in SPAN.finditer(span)]


@lru_cache(maxsize=24)
def page_text(path, size, mtime):
    return split_pages(Path(path).read_text(encoding="utf-8"))


def split_pages(content):
    marks = list(PAGE.finditer(content))
    return {int(m[1]): content[m.end(): marks[i+1].start() if i+1 < len(marks) else len(content)]
            for i, m in enumerate(marks)}


def pages_for(path):
    s = path.stat()
    return page_text(str(path), s.st_size, s.st_mtime_ns)


class Archive:
    def __init__(self, root):
        self.root = Path(root)
        state = read_json(self.root / "checkpoint.json")
        if str(state.get("schema_version")) not in {"1", "2"}:
            raise ValueError(f"不支持的 checkpoint 版本 {self.root.name}")
        self.schema_version = str(state.get("schema_version"))
        self.meta = state["source"]
        plan = state["reading_plan"]
        self.sections = plan["section_order"]
        if (self.schema_version == "1" and self.meta.get("format") == "markdown"
                and plan.get("purpose") == "Universal Memory Palace ingestion"):
            # Old Markdown intake wrote extracted paragraphs as if they were reviewed notes.
            self.sections = [dict(row, status="unread") for row in self.sections]
        self.unreadable = set(state.get("extraction", {}).get("unreadable_pages", []))
        self.progress = state.get("progress", {})
        self.rolling_state = state.get("rolling_state", {})
        self.notes = {}
        sec_dir = self.root / "sections"
        if sec_dir.is_dir():
            for path in sorted(sec_dir.glob("*.md")):
                if path.name.startswith("."):
                    continue
                stem = path.stem
                # Section IDs vary across books. Prefer longest matching ID.
                ids = [s["section_id"] for s in self.sections if stem == s["section_id"] or stem.startswith(s["section_id"] + "-")]
                if ids:
                    key = max(ids, key=len)
                    if key in self.notes:
                        raise ValueError(f"同一节有多份笔记 {self.root.name}/{key}")
                    self.notes[key] = path
        for s in self.sections:
            declared = s.get("note_path")
            if declared:
                path = (self.root / declared).resolve()
                if path.is_relative_to(self.root) and path.is_file():
                    self.notes[s["section_id"]] = path

    def original(self):
        raw = self.meta.get("path_or_url")
        if not raw or "://" in raw:
            return None
        def _ok(cand):
            try:
                return cand.is_file()
            except OSError:
                return False

        p = Path(raw).expanduser()
        if p.is_absolute():
            if _ok(p):
                return p.resolve()
            candidates = [sroot / p.name for sroot in config.source_roots(self.root, HOME)]
        else:
            candidates = [self.root.parent.parent / p, self.root / p]
            for sroot in config.source_roots(self.root, HOME):
                candidates.extend((sroot / p, sroot / p.name))
        return next((c.resolve() for c in candidates if _ok(c)), None)

    def descriptor(self):
        return {"archive": self.root.name, "title": self.meta["title"], "creator": "、".join(self.meta.get("creators", [])),
                "edition": self.meta.get("edition", ""), "sourceId": self.meta["source_id"],
                "format": self.meta.get("format"), "coverage": dict(Counter(s["status"] for s in self.sections)),
                "sourcePresent": self.original() is not None, "next": self.progress.get("next_section_id")}

    def supporting_sections(self, pages, ids):
        by_id = {s["section_id"]: s for s in self.sections}
        unknown = set(ids) - by_id.keys()
        if unknown:
            raise ValueError(f"{self.root.name} 找不到节 {sorted(unknown)}")
        if ids:
            matched = [by_id[i] for i in ids]
        else:
            matched = [s for s in self.sections if any(lo <= p <= hi for lo, hi in ranges(s["source_span"]) for p in pages)]
        good = [s for s in matched if s.get("status") in READ and s["section_id"] in self.notes]
        if ids and len(good) != len(matched):
            raise ValueError(f"{self.root.name} 有指定节未经阅读或缺少对应笔记")
        if not good:
            raise ValueError(f"{self.root.name} 所引位置没有可用的 read/targeted-read 节笔记")
        for p in pages:
            if p in self.unreadable or not any(lo <= p <= hi for s in good for lo, hi in ranges(s["source_span"])):
                raise ValueError(f"{self.root.name} PDF {p} 超出已读且有节笔记的范围")
        return good


def load_archives(topic):
    dirs = archive_dirs()
    names = {s["archive"] for s in topic["sources"] if s.get("archive")}
    missing = names - dirs.keys()
    if missing:
        raise ValueError(f"找不到精读档案 {sorted(missing)}；检查 LOCUS_READINGS 或运行 python3 locus.py projects")
    return {k: Archive(dirs[k]) for k in names}


def upstream_file(topic_dir, source):
    if not source.get("file"):
        return None
    path = (topic_dir / source["file"]).resolve()
    if not path.is_relative_to(topic_dir.resolve()) or not path.is_file():
        raise ValueError(f"原件路径无效 {source['id']}")
    return path


def make_link(path, label, kind, study=False):
    return {"url": path, "label": label, "kind": kind, "study": study}


def note_link(archive, path):
    rel = path.relative_to(archive.root).as_posix()
    return "/note/" + quote(archive.root.name, safe="") + "/" + quote(rel)


def allowed_notes(archive):
    files = list(archive.notes.values()) + sorted((archive.root / "chapters").glob("*.md"))
    for name in ("synthesis.md", "contradictions.md", "argument-map.md", "reading-map.md", "source.md"):
        f = archive.root / name
        if f.is_file():
            files.append(f)
    return {f.relative_to(archive.root).as_posix(): f for f in files if not f.name.startswith(".")}
