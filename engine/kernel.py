"""Locus kernel: fetch material, verify a draft, save it. No model calls anywhere in this module.

Two kinds of work share one address form, `workSlug:refId`:
- archive: a deep-reading archive, read through folio (refs are folio content IDs);
- source-only: a paginated PDF under an approved source root that has no deep reading yet
  (slug `s` + 10 hex of the file's SHA-256, refs `p<pdf page>`). Its layer is always `source`.

Verification has three levels and never collapses them: location valid and quote verbatim are
mechanical; whether the material supports the claim is not, and stays "unreviewed" here.
"""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import unicodedata
import uuid

from . import catalog, config, folio, unslop

KERNEL_VERSION = "k0.1"
RULES_VERSION = "r6"  # bump whenever verify rules change: saved verifications then report stale
NORMALIZATION = ("NFKC、去全部空白、去行末连字符、去跨页页眉页脚；两种抽取顺序分别比对，不混拼；"
                 "省略号两侧分段按序匹配（gaps）；忽略标点与括号、保留括注内容和数学符号后匹配（loose）")
CACHE = catalog.HOME / ".cache" / "kernel"
SAVES = catalog.HOME / "palace" / "personal" / "saves"

ADDR = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]{0,119}):([A-Za-z0-9][A-Za-z0-9._-]{0,63})\Z")
MARK = re.compile(r"〔([^〔〕\n]{1,400})〕")
QUOTE = re.compile(r"“([^“”]{2,400})”|「([^「」]{2,400})」|(?<![A-Za-z0-9\\])\"([^\"\n]{2,400})\"")
VOICES = {"原文": "source", "笔记": "note", "作者": "author", "编者": "editor",
          "读者": "reader", "假说": "hypothesis", "背景": "background"}
HEDGES = re.compile(r"可能|或许|也许|似乎|未必|大概|恐怕|难以判断|在一定程度上|\b(?:may|might|perhaps|possibly|arguably)\b", re.I)
# A project file or section, e.g. 〔analysis-plan.md §2〕〔notes/x.md〕〔§3〕. PDFs and anything with a colon are
# sources and must be cited as work:ref, so they can never hide here.
EXTERNAL = re.compile(r"^(?!.*[:：])(?:[\w./-]+\.(?:md|markdown|csv|tsv|json|txt|xlsx|docx|ris|bib|py|html)"
                      r"(?:\s*§\s*[\w.-]+)?|§\s*[\w.-]+)$", re.I)
OWN_WORDS = ("editor", "hypothesis", "reader")  # quoted wording these voices propose is not a quotation
TERM_CHARS = 4  # quoted spans this short are terms or emphasis, not quotations
LAYER_OF_KIND = {"source": "source", "note": "note", "chapter": "note", "synthesis": "note", "map": "note",
                 "contradictions": "note", "atlas": "editor"}


# ---------- roots and path safety ----------

def roots():
    """Approved roots: reading roots plus every source root (originals live outside archives)."""
    found = list(config.reading_roots(catalog.HOME)) + list(config.source_roots(None, catalog.HOME))
    for archive_dir in accepted_archives().values():
        found += config.source_roots(archive_dir, catalog.HOME)
    out = []
    for r in found:
        r = Path(r).expanduser().resolve()
        if r not in out:
            out.append(r)
    return out


def safe_path(path, allowed=None):
    real = Path(path).expanduser().resolve()  # resolves symlinks, so a link cannot escape a root
    if not any(real == r or real.is_relative_to(r) for r in (allowed or roots())):
        raise ValueError(f"路径不在已批准的档案根或原件根内：{path}")
    return real


ARCHIVE_FILES = ("checkpoint.json", "source.md", "synthesis.md", "contradictions.md", "argument-map.md",
                 "reading-map.md")


def check_archive(path):
    """An archive must sit inside an approved reading root, and every file folio may read from it must
    stay inside the archive after symlinks are resolved."""
    real = Path(path).resolve()
    if not any(real == r or real.is_relative_to(r) for r in config.reading_roots(catalog.HOME)):
        raise ValueError(f"精读档案不在已批准的档案根内：{path}")
    files = [real / n for n in ARCHIVE_FILES] + sorted((real / "sections").glob("*.md")) + \
        sorted((real / "chapters").glob("*.md"))
    try:
        state = catalog.read_json(real / "checkpoint.json")
        files += [real / s["note_path"] for s in state["reading_plan"]["section_order"] if s.get("note_path")]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    for f in files:
        if (f.exists() or f.is_symlink()) and not f.resolve().is_relative_to(real):
            raise ValueError(f"档案内文件指向档案以外：{f}")
    return real


def accepted_archives():
    """Archives that pass check_archive. A refused archive must not widen the approved roots either."""
    out = {}
    for name, path in catalog.archive_dirs().items():
        try:
            out[name] = check_archive(path)
        except ValueError:
            continue
    return out


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


# ---------- index ----------

def _aliases():
    """archive dir name -> palace work id, so archive refs keep the IDs editions already use."""
    out = {}
    for f in (catalog.HOME / "atlas").glob("*.json"):
        try:
            book = catalog.read_json(f).get("book")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(book, str):
            out[book] = f.stem
    return out


def _hashes(files):
    cache_file = CACHE / "hashes.json"
    try:
        cache = catalog.read_json(cache_file)
    except (OSError, ValueError):
        cache = {}
    out, dirty = {}, False
    for f in files:
        st = f.stat()
        key, stamp = str(f), [st.st_size, st.st_mtime_ns]
        if cache.get(key, [None])[:2] != stamp:
            cache[key], dirty = stamp + [catalog.hash_file(f)], True
        out[f] = cache[key][2]
    if dirty:
        _write_json(cache_file, cache)
    return out


def _source_files(allowed):
    files = []
    for root in config.source_roots(None, catalog.HOME) + [r for d in accepted_archives().values()
                                                          for r in config.source_roots(d, catalog.HOME)]:
        if not Path(root).is_dir():
            continue
        for p in sorted(Path(root).rglob("*.pdf")):
            if any(part.startswith(".") for part in p.relative_to(root).parts):
                continue
            try:
                real = safe_path(p, allowed)
            except ValueError:
                continue
            if real not in files:
                files.append(real)
    return files


def index():
    allowed = roots()
    aliases = _aliases()
    archives, by_source_id = [], {}
    refused = []
    for name, path in sorted(catalog.archive_dirs().items()):
        try:
            check_archive(path)
        except ValueError as err:
            refused.append(dict(archive=name, reason=str(err)))
            continue
        a = catalog.Archive(path)
        d = a.descriptor()
        slug = aliases.get(name, name)
        by_source_id[d["sourceId"]] = slug
        archives.append(dict(slug=slug, kind="archive", archive=name, title=d["title"], creator=d["creator"],
                             coverage=d["coverage"], sourcePresent=d["sourcePresent"]))
    sources, seen = [], {}
    for f, sha in _hashes(_source_files(allowed)).items():
        if sha in seen:  # identical bytes in two places: one work, the other paths listed as copies
            seen[sha].setdefault("copies", []).append(str(f))
            continue
        row = dict(slug="s" + sha[:10], kind="source-only", title=f.stem, path=str(f), sha256=sha)
        seen[sha] = row
        if "sha256:" + sha in by_source_id:
            row["archive"] = by_source_id["sha256:" + sha]
        sources.append(row)
    out = dict(kernel=KERNEL_VERSION, roots=[str(r) for r in allowed], archives=archives, sources=sources)
    if refused:
        out["refused"] = refused
    return out


# ---------- source-only material ----------

def _pdftotext_version():
    run = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True)
    return (run.stderr or run.stdout).splitlines()[0].strip()


CITATION_WORDS = re.compile(r"第|页|年|期|卷|[Pp]p?\.|[Vv]ol|[Nn]o\.|ISSN|DOI|编号")


def _margin_numbers(text):
    """Bare numbers in the first and last lines. Lines that read like a citation (第 60 页, 2023 年第 4 期,
    pp. 1–5) are skipped, so a footnote cannot pose as a page number."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return {int(m) for line in lines[:3] + lines[-3:] if len(line) <= 40 and not CITATION_WORDS.search(line)
            for m in re.findall(r"(?<![\d.])(\d{1,4})(?![\d.])", line)}


def _printed(pages):
    """Infer printed page = pdf page + offset from short header/footer lines. Never assumed. Each page
    also keeps the numbers its own margins show, so a page that breaks the offset is caught."""
    votes = Counter()
    for i, text in enumerate(pages, 1):
        votes.update({n - i for n in _margin_numbers(text)})
    if not votes:
        return None
    offset, support = votes.most_common(1)[0]
    if support < max(3, 0.4 * len(pages)):
        return None
    return dict(offset=offset, support=support, pages=len(pages), basis="从页眉页脚数字推断，非 PDF 元数据",
                margins=[sorted(_margin_numbers(t)) for t in pages])


def source_doc(slug):
    for row in index()["sources"]:
        if row["slug"] == slug:
            break
    else:
        raise ValueError(f"找不到原件 {slug}；先运行 k-index 查看，或用 --sources 挂载原件目录")
    cached = CACHE / "text" / f"{row['sha256']}.json"
    try:
        data = catalog.read_json(cached)
        if "raw" not in data:
            raise ValueError("旧缓存")
    except (OSError, ValueError):
        # Two extractions: reading order (default) and content-stream order (-raw). Two-column CJK
        # journals often interleave columns in one and not the other; quotes are checked against both.
        data = dict(pages=_pdftotext(row["path"]), raw=_pdftotext(row["path"], "-raw"), tool=_pdftotext_version())
        _write_json(cached, data)
    return dict(row, pages=data["pages"], raw=data["raw"], tool=data["tool"], printed=_printed(data["pages"]),
                running=_running_lines(data["pages"]) | _running_lines(data["raw"]))


def _pdftotext(path, *flags):
    run = subprocess.run(["pdftotext", *flags, "-enc", "UTF-8", path, "-"], capture_output=True, timeout=180)
    if run.returncode:
        raise ValueError(f"pdftotext 失败：{run.stderr.decode('utf-8', 'replace')[:200]}")
    pages = run.stdout.decode("utf-8", "replace").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return pages


def _page_row(doc, p, raw=False):
    text = (doc["raw"] if raw else doc["pages"])[p - 1]
    row = dict(ref=f"{doc['slug']}:p{p}", page=p, layer="source", text=text, textless=not text.strip())
    if doc["printed"]:
        row["printedPage"] = p + doc["printed"]["offset"]
        # Shown on the page itself, or only inferred from the document-wide offset (e.g. a blank page lost).
        row["printedSeen"] = row["printedPage"] in doc["printed"]["margins"][p - 1]
    return row


def printed_to_pdf(doc, printed):
    """Map by the document-wide offset only. Never jump silently to another page; report what disagrees."""
    if not doc["printed"]:
        raise ValueError("未能推断印刷页码，请改用 PDF 页序 --page")
    page = printed - doc["printed"]["offset"]
    seen = [i for i, nums in enumerate(doc["printed"]["margins"], 1) if printed in nums]
    note = None
    if page not in seen:
        note = (f"PDF p. {page} 的页边没有印 {printed}" + (f"；这个数出现在 PDF p. {seen} 的页边" if seen else "")
                + "。可能缺页、插页或页码断续，请看原页核对")
    return page, note


# ---------- read ----------

def _norm(text):
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])", "", text)
    return re.sub(r"\s+", "", text)


ELLIPSIS = re.compile(r"…+|\.{3,}|⋯+")
GLOSS = re.compile(r"[（(]([^（）()]{1,8})[）)]")
# Drop punctuation and symbols, but never signs and marks that change a number or a relation.
PUNCT = re.compile(r"[^\w+\-−.,<>≤≥=≠±%×/^♭♯∶]+|_")
DASHES = re.compile(r"[‐‑‒–—―]")


def _loose(text):
    # Keep a short gloss's content but drop its brackets, then drop all punctuation and symbols.
    text = re.sub(r"(?<=\d)[:：](?=\d)", "∶", DASHES.sub("-", text))  # 3:2 is a ratio, 18–26 is 18-26
    return PUNCT.sub("", GLOSS.sub(r"\1", text))


def quote_in(quote, text):
    """'exact'; 'gaps' (segments around …… appear in order); 'loose' (same characters once brackets
    of short glosses, punctuation and symbols are ignored, e.g. 厀（次）上 vs ■厀(次)上; gloss content, signs,
    decimal points and relations are kept); or None.
    Each relaxation is reported in the result, never applied silently."""
    for how, f in (("exact", _norm), ("loose", lambda t: _loose(_norm(t)))):
        hay = f(text)
        parts = [f(x) for x in ELLIPSIS.split(quote) if f(x)]
        if not parts:
            continue
        at = 0
        for part in parts:
            at = hay.find(part, at)
            if at < 0:
                break
            at += len(part)
        else:
            return how if how == "loose" or len(parts) == 1 else "gaps"
    return None


def _running_lines(pages):
    """Header and footer lines repeated on most pages; they break quotes that cross a page."""
    if len(pages) < 3:
        return set()
    seen = Counter(l.strip() for p in pages for l in set(p.splitlines()) if 0 < len(l.strip()) <= 60)
    return {l for l, n in seen.items() if n >= max(3, len(pages) // 2)} | {l for p in pages for l in p.splitlines()
                                                                          if re.fullmatch(r"\s*\d{1,4}\s*", l)}


def _body(page, running):
    keys = {_norm(h) for h in running}
    heads = [h for h in keys if len(h) >= 8]
    out = []
    for line in page.splitlines():
        s = _norm(line)
        if s in keys or re.fullmatch(r"\d{1,4}", s):
            continue
        for h in heads:  # -raw glues the running head to its page number and the first words
            if s.startswith(h):
                s = re.sub(r"^\d{1,4}", "", s[len(h):])
                break
        out.append(s)
    return "\n".join(out)


def _snippet(text, query, width=80):
    i = text.find(query)
    i = max(0, i) if i >= 0 else 0
    return text[max(0, i - width): i + len(query) + width]


def _archive(slug):
    aliases = _aliases()
    dirs = catalog.archive_dirs()
    if slug in dirs and slug in aliases:
        slug = aliases[slug]
    archive = folio.archive_for(slug)  # the archive folio will really read, whatever alias led here
    check_archive(archive.root)
    original = archive.original()
    if original:
        safe_path(original)
    return slug, folio.build(slug)


def _layer(row):
    return row.get("layer") or LAYER_OF_KIND.get(row.get("kind"), "note")


def _public(ref_id, slug, row):
    keep = {k: v for k, v in row.items() if k not in ("workUrl", "imageUrl", "url")}
    return dict(keep, ref=f"{slug}:{ref_id}", layer=_layer(row))


def read(slug, ref=None, page=None, printed=None, section=None, query=None, context=0, limit=20, image=False,
         raw=False):
    catalog.safe_id(slug)
    if slug.startswith("s") and re.fullmatch(r"s[0-9a-f]{10}", slug):
        doc = source_doc(slug)
        n = len(doc["pages"])
        printed_info = {k: v for k, v in doc["printed"].items() if k != "margins"} if doc["printed"] else None
        head = dict(work=slug, kind="source-only", title=doc["title"], path=doc["path"], pageCount=n,
                    printed=printed_info, extraction=doc["tool"], layer="source")
        warning = None
        if printed is not None:
            page, warning = printed_to_pdf(doc, printed)
        if ref:
            page = int(re.fullmatch(r"p(\d+)", ref)[1]) if re.fullmatch(r"p(\d+)", ref) else None
            if page is None:
                raise ValueError(f"原件引用格式应为 p<页序>：{ref}")
        if query:
            q = _norm(query)
            hits = [dict(ref=f"{slug}:p{i}", page=i, snippet=_snippet(t if query in t else r, query))
                    for i, (t, r) in enumerate(zip(doc["pages"], doc["raw"]), 1) if q in _norm(t) or q in _norm(r)]
            return dict(head, query=query, hits=hits[:limit], total=len(hits))
        if page is None:
            return dict(head, textless=[i for i, t in enumerate(doc["pages"], 1) if not t.strip()])
        if not 1 <= page <= n:
            raise ValueError(f"{slug} 只有 {n} 页，没有 PDF p. {page}")
        rows = [_page_row(doc, p, raw) for p in range(max(1, page - context), min(n, page + context) + 1)]
        out = dict(head, pages=rows)
        if warning:
            out["warning"] = warning
        if image:
            out["image"] = str(_render(Path(doc["path"]), doc["sha256"], page))
        return out
    slug, work = _archive(slug)
    refs = work["references"]
    head = dict(work=slug, kind="archive", title=work["title"], sourceStatus=work["sourceStatus"],
                fingerprint=work["fingerprint"], coverage=work["coverage"])
    if ref:
        row = refs.get(ref) or work["figures"].get(ref)
        if not row:
            raise ValueError(f"{slug} 没有引用 {ref}")
        return dict(head, refs=[_public(ref, slug, row)])
    if query:
        q = _norm(query)
        hits = [dict(ref=f"{slug}:{k}", kind=r["kind"], layer=_layer(r), locator=r["locator"],
                     snippet=_snippet(r["text"], query)) for k, r in refs.items()
                if not r.get("headingOnly") and q in _norm(r["text"])]
        return dict(head, query=query, hits=hits[:limit], total=len(hits))
    if page is not None:
        rows = [_public(k, slug, r) for k, r in refs.items() if r["kind"] == "source"
                and page - context <= r.get("page", -10**9) <= page + context]
        secs = [s["id"] for s in work["sections"] if any(lo <= page <= hi for lo, hi in s["pages"])]
        out = dict(head, refs=rows, sections=secs)
        if image:
            original = catalog.Archive(catalog.archive_dirs()[work["archive"]]).original()
            if not original:
                raise ValueError("这份档案没有可读的原件，不能出页图")
            out["image"] = str(_render(safe_path(original), work["sourceId"].removeprefix("sha256:"), page))
        return out
    if section:
        rows = [_public(k, slug, r) for k, r in refs.items() if section in r.get("sectionIds", [])
                and r["kind"] == "note" and not r.get("headingOnly")]
        return dict(head, section=section, refs=rows)
    return dict(head, sections=[dict(id=s["id"], title=s["title"], locator=s["locator"], status=s["status"],
                                     notes=len(s.get("noteIds", []))) for s in work["sections"]],
                counts=dict(Counter(r["kind"] for r in refs.values())), figures=len(work["figures"]))


def _render(pdf, sha, page):
    if not re.fullmatch(r"[0-9a-f]{16,64}", sha):
        sha = _sha(sha)  # a weak or odd source_id never becomes part of a path
    out = safe_path(CACHE / "pages" / f"{sha[:16]}-{int(page)}.png", [CACHE.resolve()])
    if not out.is_file():
        out.parent.mkdir(parents=True, exist_ok=True)
        stem = out.with_name(f".{out.stem}-{uuid.uuid4().hex}")
        subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", "150", "-png", "-singlefile",
                        str(pdf), str(stem)], check=True, capture_output=True, timeout=120)
        os.replace(stem.with_suffix(".png"), out)
    return out


# ---------- verify ----------

def resolve(addr, _cache=None):
    """Return the cited material for `work:ref`, or the reason it does not resolve.

    `_cache` lives for one verify/save/check call only, so a changed original is always re-read.
    """
    _cache = {} if _cache is None else _cache
    m = ADDR.fullmatch(addr)
    if not m:
        return dict(ok=False, reason="地址格式应为 work:ref")
    slug, ref = m[1], m[2]
    try:
        if re.fullmatch(r"s[0-9a-f]{10}", slug):
            doc = _cache.get(slug) or _cache.setdefault(slug, source_doc(slug))
            p = re.fullmatch(r"p(\d+)", ref)
            if not p or not 1 <= int(p[1]) <= len(doc["pages"]):
                return dict(ok=False, reason=f"{slug} 没有 {ref}（共 {len(doc['pages'])} 页）")
            p = int(p[1])
            row = _page_row(doc, p)
            lo = max(0, p - 2)  # a quote may run across a page break: drop running heads between pages
            near = ["\n".join(_body(x, doc["running"]) for x in pages[lo: p + 1]) for pages in (doc["pages"], doc["raw"])]
            context = "\n".join(f"[PDF p. {i + 1}]\n{doc['pages'][i]}" for i in range(lo, min(p + 1, len(doc["pages"]))))
            return dict(ok=True, layer="source", text=row["text"], near=near, context=context, textless=row["textless"],
                        locator=f"PDF p. {p}" + (f"（印刷页 {row['printedPage']}{'' if row['printedSeen'] else '，推断'}）"
                                                 if "printedPage" in row else ""),
                        evidence=dict(fileSha256=doc["sha256"], extraction=doc["tool"]))
        key = "work:" + slug
        canon, work = _cache.get(key) or _cache.setdefault(key, _archive(slug))
        row = work["references"].get(ref) or work["figures"].get(ref)
        if not row:
            return dict(ok=False, reason=f"{canon} 没有引用 {ref}")
        near = [row["text"]]
        if row.get("kind") == "source" and "page" in row:
            near = ["\n".join(r["text"] for r in work["references"].values()
                             if r["kind"] == "source" and abs(r.get("page", -9) - row["page"]) <= 1)]
        return dict(ok=True, layer=_layer(row), text=row["text"], near=near, locator=row["locator"],
                    textless=False, evidence=dict(workFingerprint=work["fingerprint"]))
    except (ValueError, OSError, KeyError) as err:
        return dict(ok=False, reason=str(err))


def _sentences(markdown):
    """Yield (line, paragraph index, sentence) for prose; skip headings, fences and comments."""
    para, fenced = 0, False
    for n, line in enumerate(markdown.splitlines(), 1):
        s = line.strip()
        if re.match(r"^(`{3,}|~{3,})", s):
            fenced = not fenced
            para += 1
            continue
        if fenced or s.startswith("#") or re.fullmatch(r"[-*_|:\s]{3,}", s or "x"):
            para += 1  # a heading, fence or rule ends the paragraph, and the voice with it
            continue
        if s.startswith("<!--"):
            continue
        if not s:
            para += 1
            continue
        if re.match(r"^(?:[-*+]|\d+[.)])\s+", s):
            para += 1  # each list item is its own scope
        s = re.sub(r"^(?:[-*+]|\d+[.)])\s+|^>\s*", "", s)
        for sent in _split(s):
            yield n, para, sent


def _closes_previous(mark):
    """Only a marker that cites something (and names no voice) may close the sentence before it.
    A voice label always opens what follows; plain bracketed text stays where it is."""
    toks = [t for t in re.split(r"[；;，,、\s]+", mark) if t]
    return _mark_kind(mark) == "marker" and not any(t in VOICES for t in toks)


def _split(s):
    """Cut at sentence ends outside quotes and markers, keeping closing quotes with their sentence."""
    out, start, depth, straight, i = [], 0, 0, False, 0
    while i < len(s):
        c = s[i]
        closing_end = False
        if c == '"' and (straight or i == 0 or not re.match(r"[A-Za-z0-9\\]", s[i - 1])):
            straight = not straight
            closing_end = not straight and depth == 0 and i > 0 and s[i - 1] in "。！？!?."
        elif c in "“「『〔":
            depth += 1
        elif c in "”」』〕":
            depth = max(0, depth - 1)
            closing_end = c != "〕" and depth == 0 and i > 0 and s[i - 1] in "。！？!?."
        ends = (closing_end and (i + 1 == len(s) or s[i + 1] not in "。！？!?”」』）)\"")) or (
            depth == 0 and not straight and (c in "。！？!?" or (c == "." and (i + 1 == len(s) or s[i + 1].isspace()
                                                                              or s[i + 1] == "〔"))))
        if not ends:
            i += 1
            continue
        while i + 1 < len(s) and s[i + 1] in "。！？!?”」』）)\"":
            i += 1
        while True:  # 〔…〕 right after the full stop belongs to this sentence, not the next
            j = i + 1
            while j < len(s) and s[j] == " ":
                j += 1
            if j < len(s) and s[j] == "〔" and "〕" in s[j:] and _closes_previous(s[j + 1:s.index("〕", j)]):
                i = s.index("〕", j)
            else:
                break
        out.append(s[start:i + 1])
        start = i + 1
        i += 1
    if s[start:].strip():
        out.append(s[start:])
    return out


def _mark_kind(mark):
    """'text' only for plain Chinese brackets such as 〔清〕〔补字〕; anything with a colon (either width),
    a Latin letter, a voice or a file is a marker and is checked."""
    toks = [t for t in re.split(r"[；;，,、\s]+", mark) if t]
    if any(t in VOICES or re.search(r"[:：A-Za-z]", t) or EXTERNAL.search(t) for t in toks):
        return "marker"
    return "text"


def verify(markdown, mask=(), memo=None):
    memo = {} if memo is None else memo
    rows, voice, last_para = [], None, None
    for line, para, sent in _sentences(markdown):
        body = MARK.sub("", sent).strip()
        if rows and not re.sub(r"[\s。，、；：！？!?.,;:”」』）)]", "", body) and MARK.search(sent) \
                and rows[-1]["paragraph"] == para and all(_closes_previous(m) for m in MARK.findall(sent)):
            rows[-1]["raw"] += sent  # a marker placed after the full stop belongs to the sentence before it
            continue
        rows.append(dict(line=line, paragraph=para, raw=sent))
    report = []
    for row in rows:
        if row["paragraph"] != last_para:
            voice, last_para = None, row["paragraph"]
        addrs, issues, external = [], [], []
        for mark in MARK.findall(row["raw"]):
            kind = _mark_kind(mark)
            if kind == "text":
                continue  # 〔清〕王念孙, 〔补字〕: ordinary bracketed text, not a Locus marker
            for seg in filter(None, (x.strip() for x in re.split(r"[；;，,、]", mark))):
                for token in ([seg] if ADDR.fullmatch(seg) or EXTERNAL.search(seg) else seg.split()):
                    if "：" in token and ADDR.fullmatch(token.replace("：", ":")):
                        issues.append(f"{token} 用了全角冒号，请写成 {token.replace('：', ':')}")
                        continue
                    if ADDR.fullmatch(token):
                        addrs.append(token)
                    elif token in VOICES:
                        voice = VOICES[token]
                    elif re.fullmatch(r"[RF]\d+", token):
                        issues.append(f"{token} 是证据包内别名，不能持久，请写成 work:ref")
                    elif EXTERNAL.search(token):
                        external.append(token)  # a project file or section: recorded, not checked by the kernel
                    else:
                        issues.append(f"无法识别的标记 {token}")
        body = MARK.sub(lambda m: m[0] if _mark_kind(m[1]) == "text" else "", row["raw"]).strip()
        cited = {a: resolve(a, memo) for a in dict.fromkeys(addrs)}
        located = [a for a, r in cited.items() if r["ok"]]
        issues += [f"{a}：{r['reason']}" for a, r in cited.items() if not r["ok"]]
        quotes = []
        for q in (next(filter(None, g)) for g in QUOTE.findall(body)):
            if len(_norm(q)) <= TERM_CHARS:
                continue  # a short term or emphasis, not a quotation
            hits, hows = [], []
            for a in located:
                how = next(filter(None, (quote_in(q, t) for t in cited[a]["near"])), None)
                if how:
                    hits.append(a)
                    hows.append(how)
            best = "exact" if "exact" in hows else (hows[0] if hows else None)
            layers = sorted({cited[a]["layer"] for a in hits})
            state = ("verbatim" if best == "exact" else "verbatim-" + best) if hits else (
                    "external" if not addrs and external else "no-citation" if not addrs else
                    "textless" if located and all(cited[a]["textless"] for a in located) else "not-found")
            if state == "no-citation" and voice in OWN_WORDS:
                state = "own-wording"
            quotes.append(dict(text=q, state=state, foundIn=hits, layers=layers))
            if hits and "source" not in layers and voice not in ("note", "reader"):
                issues.append(f"引号内文字只见于 {'/'.join(layers)} 层，不能当作原作者原话")
        item = dict(line=row["line"], text=body, voice=voice, cites=addrs, external=external, located=located,
                    quotes=quotes,
                    layers={a: cited[a]["layer"] for a in located}, issues=issues,
                    support="unreviewed" if addrs else None)
        if not addrs and not external and re.search(r"\d", body) and voice not in ("hypothesis",):
            item["hint"] = "含数字但无出处标记"
        elif located:
            # Cheap check on the "9.9 cm" kind of slip: numbers absent from every cited passage.
            pool = "".join(_norm(t) for a in located for t in cited[a]["near"])
            missing = [x for x in dict.fromkeys(re.findall(r"\d+(?:\.\d+)?", _norm(body))) if x not in pool]
            if missing:
                item["hint"] = "所引材料中找不到这些数字：" + "、".join(missing)
        report.append(dict(item, paragraph=row["paragraph"]))
    cited_rows = [r for r in report if r["cites"]]
    all_quotes = [q for r in report for q in r["quotes"]]
    located_fail = sum(len(r["cites"]) - len(r["located"]) for r in report)
    chars = sum(len(r["text"]) for r in report) or 1
    summary = dict(
        sentences=len(report), cited=len(cited_rows),
        located=dict(ok=sum(len(r["located"]) for r in report), failed=located_fail),
        verbatim=dict(checked=len(all_quotes), ok=sum(q["state"].startswith("verbatim") for q in all_quotes),
                      relaxed=sum(q["state"] in ("verbatim-gaps", "verbatim-loose") for q in all_quotes),
                      failed=sum(q["state"] in ("not-found", "no-citation") for q in all_quotes),
                      ownWording=sum(q["state"] == "own-wording" for q in all_quotes),
                      external=sum(q["state"] == "external" for q in all_quotes),
                      unverifiable=sum(q["state"] == "textless" for q in all_quotes)),
        support=dict(unreviewed=len(cited_rows)),
        issues=sum(len(r["issues"]) for r in report),
        hints=dict(numbersWithoutCitation=sum(r.get("hint", "").startswith("含数字") for r in report),
                   numbersNotInCited=sum(r.get("hint", "").startswith("所引") for r in report),
                   hedgesPer1kChars=round(1000 * sum(len(HEDGES.findall(r["text"])) for r in report) / chars, 2)),
    )
    bad = located_fail or summary["verbatim"]["failed"] or summary["issues"]
    out = dict(kernel=KERNEL_VERSION, rules=RULES_VERSION, normalization=NORMALIZATION,
               status="mechanical-errors" if bad else "mechanical-ok-support-unreviewed",
               notice="定位与逐字只是机械核对；材料是否支持主张（第三层）尚未复核，不代表全部通过。",
               summary=summary, sentences=report)
    if mask:
        out["mask"] = _mask(report, list(mask))
    return out


def _mask(report, masked):
    orphaned, still, after, orphan_paras = [], [], [], set()
    for r in report:
        hit = [a for a in r["cites"] if a in masked]
        if hit:
            rest = [a for a in r["cites"] if a not in masked]
            (still if rest else orphaned).append(dict(line=r["line"], text=r["text"], removed=hit, remaining=rest))
            if not rest:
                orphan_paras.add(r["paragraph"])
        elif not r["cites"] and r["paragraph"] in orphan_paras:
            after.append(dict(line=r["line"], text=r["text"]))
    cited = {a for r in report for a in r["cites"]}
    return dict(masked=masked, notCited=[a for a in masked if a not in cited], orphaned=orphaned,
                stillCited=still, unmarkedAfter=after,
                notice="撤证只做引用反查。剩下的依据是否足以独立支撑、无标记句是否依赖被撤依据，需人判断。")


def work_titles():
    """slug -> human title for packets and reading copies. Source-only titles come from the file name
    (`题名_作者.pdf` becomes 作者《题名》), so treat the author as a hint, not as metadata."""
    idx = index()
    out = {}
    for a in idx["archives"]:
        out[a["slug"]] = (f"{a['creator']}《{a['title']}》" if a.get("creator") else f"《{a['title']}》")
    for row in idx["sources"]:
        title, sep, author = row["title"].rpartition("_")
        title = (title if sep else author).replace("《", "〈").replace("》", "〉")
        out[row["slug"]] = f"{author}《{title}》" if sep and author else f"《{title}》"
    return out


def _fences(markdown):
    """(first line, text) of every fenced block, kept verbatim: worked inputs often live there."""
    out, start, buf = [], None, []
    for n, line in enumerate(markdown.splitlines(), 1):
        if re.match(r"^\s*(`{3,}|~{3,})", line):
            if start is None:
                start, buf = n, []
            else:
                out.append((start, "\n".join(buf)))
                start = None
            continue
        if start is not None:
            buf.append(line)
    if start is not None:
        out.append((start, "\n".join(buf)))
    return out


def packet(markdown):
    """Deterministic review packet for level 3: every sentence and every fenced block in order, then the
    cited material verbatim. Give it to a fresh session without tools; the kernel never judges support."""
    memo = {}
    report = verify(markdown, memo=memo)
    rows = report["sentences"]
    try:
        titles = work_titles()
    except (OSError, ValueError):
        titles = {}
    blocks = _fences(markdown)
    out = ["# 复核包", "", f"内核 {KERNEL_VERSION}，规则 {RULES_VERSION}。下面是全文逐句，按原顺序。"
           "带出处的句子，只凭所引材料判断：支持 / 部分支持（写明哪部分超出）/ 不支持 / 页码不对。"
           "没有出处的句子（编者演算、推测、背景、结论），检查它是否由前文和所引材料推得出、算式是否算对。"
           "不要用记忆补充。", "", "## 全文逐句", ""]
    def block(start, text):
        return ["", f"（第 {start} 行起的代码块，原样照录；其中的数字与算式输入同样要核）", "", "````text", text,
                "````", ""]

    for i, r in enumerate(rows, 1):
        while blocks and blocks[0][0] < r["line"]:
            out += block(*blocks.pop(0))
        tag = "所引：" + "；".join(r["located"]) if r["located"] else (
            "声部：" + r["voice"] if r.get("voice") else "无出处")
        out.append(f"{i}. {r['text']}  —— {tag} · 第 {r['line']} 行")
    for b in blocks:
        out += block(*b)
    out += ["", "## 所引材料", "", "篇名作者取自档案或原件文件名，只作提示；句中提到的人名要和这里对上。", ""]
    for addr in sorted({a for r in rows for a in r["located"]}):
        got = resolve(addr, memo)
        title = titles.get(addr.split(":", 1)[0], "")
        head = f"### {addr} · {title} · " if title else f"### {addr} · "
        out += [head + f"{got['layer']} · {got['locator']}", "", "```text", got["text"], "```", ""]
        context = got.get("context") or got["near"][0]
        if _norm(context) != _norm(got["text"]):  # quotes are checked against neighbours too: show them
            out += ["相邻材料（引文核对也用到这部分；只用来判断跨页或跨段的引文）：", "", "```text", context, "```", ""]
    return "\n".join(out)


# ---------- save ----------

def _evidence(report, memo):
    out = {}
    for addr in sorted({a for r in report["sentences"] for a in r["located"]}):
        r = resolve(addr, memo)
        if r["ok"]:
            out[addr] = dict(layer=r["layer"], locator=r["locator"], textSha256=_sha(r["text"]), text=r["text"],
                             nearSha256=_sha(catalog.canonical(r["near"])), **r["evidence"])
    return out


def _reading_copy(draft_bytes, reading):
    """A reading copy is saved only if k-export made it from these exact draft bytes."""
    reading = Path(reading)
    notes = reading.with_suffix(".notes.json")
    if not reading.is_file():
        raise ValueError(f"找不到阅读版 {reading}")
    try:
        recorded = json.loads(notes.read_text(encoding="utf-8")).get("draftSha256")
    except (OSError, ValueError):
        raise ValueError(f"阅读版缺尾注映射 {notes.name}：用 k-export 从这份核证稿导出阅读版") from None
    if recorded != _sha(draft_bytes):
        raise ValueError(f"阅读版不是由这份核证稿导出的（{notes.name} 里的 draftSha256 对不上）：重跑 k-export")
    return reading.read_bytes(), notes.read_bytes()


def save(draft_bytes, name, host=None, waiver=None, before=None, reading=None):
    """Atomically archive draft + evidence snapshot + verify report. Never overwrites; same input is a no-op.

    Hard gate: a draft that fails the mechanical unslop check is refused unless `waiver` gives a reason,
    which is then archived with the draft."""
    catalog.safe_id(name)
    style = unslop.check(draft_bytes.decode("utf-8"))
    if style["ok"]:
        waiver = None
    elif not unslop.waiver_ok(waiver):
        lines = "；".join(f"第{e['line']}行 {e['rule']} {e['match']}" for e in style["errors"][:12])
        raise ValueError(f"未过 unslop 门槛（{len(style['errors'])} 处）：{lines}。先改写，或用 --waiver 写明理由（至少 4 个字）")
    copy = _reading_copy(draft_bytes, reading) if reading else None
    memo = {}
    report = verify(draft_bytes.decode("utf-8"), memo=memo)
    evidence = _evidence(report, memo)
    key = _sha(catalog.canonical([_sha(draft_bytes), RULES_VERSION, unslop.GATE_VERSION, waiver, evidence,
                                  _sha(copy[0]) if copy else None]))[:16]
    final = SAVES / name / key
    gate = dict(unslopOk=style["ok"], waiver=waiver)
    if final.is_dir():
        return dict(saved=str(final), created=False, status=report["status"], **gate)
    tmp = SAVES / name / f".tmp-{uuid.uuid4().hex}"
    tmp.mkdir(parents=True)
    (tmp / "draft.md").write_bytes(draft_bytes)
    _write_json(tmp / "evidence.json", evidence)
    _write_json(tmp / "report.json", report)
    _write_json(tmp / "unslop.json", dict(style, waiver=waiver))
    if copy:
        (tmp / "reading.md").write_bytes(copy[0])
        (tmp / "reading.notes.json").write_bytes(copy[1])
    if before is not None:  # the draft before the unslop rewrite, so the rewrite itself can be inspected
        (tmp / "before.md").write_bytes(before)
    _write_json(tmp / "meta.json", dict(kernel=KERNEL_VERSION, rules=RULES_VERSION, gate=unslop.GATE_VERSION,
                                        draftSha256=_sha(draft_bytes),
                                        savedAt=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                                        host=host or "未申报", hostNote="宿主模型名为自报元数据，不能当作可复现证明"))
    try:
        os.rename(tmp, final)
    except OSError:  # another save of identical input won the race
        for f in tmp.iterdir():
            f.unlink()
        tmp.rmdir()
        return dict(saved=str(final), created=False, status=report["status"], **gate)
    return dict(saved=str(final), created=True, status=report["status"], evidence=len(evidence), **gate)


def check_saved(path):
    """Which saved evidence no longer matches the material, and whether the rules changed since."""
    folder = safe_path(path, [SAVES.resolve()])
    meta = catalog.read_json(folder / "meta.json")
    old = catalog.read_json(folder / "evidence.json")
    stale, memo = [], {}
    for addr, row in old.items():
        now = resolve(addr, memo)
        if not now["ok"]:
            stale.append(dict(ref=addr, reason=now["reason"]))
        elif _sha(now["text"]) != row["textSha256"]:
            stale.append(dict(ref=addr, reason="所引材料已变"))
        elif row.get("nearSha256") != _sha(catalog.canonical(now["near"])):
            stale.append(dict(ref=addr, reason="所引页的相邻材料已变（引文核对用到了它）"))
    gate_changed = meta.get("gate") != unslop.GATE_VERSION
    return dict(saved=str(folder), rulesChanged=meta["rules"] != RULES_VERSION, gateChanged=gate_changed, stale=stale,
                current=not stale and meta["rules"] == RULES_VERSION and not gate_changed)
