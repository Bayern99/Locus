"""Index reading archives and retain checked Atlas arguments alongside them."""
from collections import OrderedDict
from datetime import datetime, timezone
import hashlib
import os
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from pathlib import Path
import re

from . import argdown, atlas, catalog, discovery, reasons
from .catalog import Archive, HOME, READ, READER_HEADING, archive_dirs, allowed_notes, read_json, safe_id
from .releases import edit_lock, write_atomic, write_json

PALACE_ROOT = HOME / "palace"
WORKS_DIR = PALACE_ROOT / "works"
READINGS_DIR = PALACE_ROOT / "readings"
CORPUS_PATH = PALACE_ROOT / "corpus.json"
SCHEMA_VERSION = 3

HEADING_ALIASES = {
    "原文脉络": "narrative",
    "section narrative": "narrative",
    "narrative": "narrative",
    "本节叙述": "narrative",
    "叙述": "narrative",
    "section précis": "precis",
    "section precis": "precis",
    "précis": "precis",
    "本节概要": "precis",
    "节概要": "precis",
    "claims": "claims",
    "主张": "claims",
    "核心主张": "claims",
    "concepts": "concepts",
    "概念": "concepts",
    "definitions": "definitions",
    "定义": "definitions",
    "evidence": "evidence",
    "证据": "evidence",
    "材料": "evidence",
    "methods": "methods",
    "方法": "methods",
    "relations": "relations",
    "关系": "relations",
    "questions": "questions",
    "问题": "questions",
    "疑点": "questions",
    "quotations": "quotations",
    "引文": "quotations",
    "原句": "quotations",
}


def _slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if not slug:
        slug = "work-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    return slug[:64]


def _short_label(text, limit=14):
    clean = re.sub(r"[「」『』《》\"'`*#\[\]()]", "", str(text or "")).strip()
    clean = re.split(r"[。！？；;:.—–-]", clean)[0].strip()
    if len(clean) <= limit:
        return clean or "命题"
    return clean[:limit - 1].rstrip() + "…"


def _extract_field(line, key):
    m = re.search(rf"(?<!\w){key}\s*[:：]\s*([^;；\n]+)", line, re.I)
    return m.group(1).strip() if m else ""


def _heading_role(heading):
    """Map a note heading to its role. Unknown headings are kept under their own name, never dropped."""
    plain = re.sub(r"[（(][^）)]*[）)]", "", heading).strip().lower()
    if READER_HEADING.search(heading):
        return "reader"
    return HEADING_ALIASES.get(plain) or HEADING_ALIASES.get(heading.strip().lower()) or "other"


def parse_section_note(text, section_id="", heading_path="", source_span=""):
    """Parse a deep-reading markdown section note into structured provenance-bound records."""
    result = {
        "sectionId": section_id,
        "headingPath": heading_path,
        "sourceSpan": source_span,
        "title": heading_path or section_id,
        "status": "unread",
        "precis": "",
        "narrative": "",
        "claims": [],
        "concepts": [],
        "definitions": [],
        "evidence": [],
        "methods": [],
        "relations": [],
        "questions": [],
        "quotations": [],
        "readerNotes": "",
        "other": [],
    }
    lines = text.splitlines()
    current = None
    precis_lines = []
    narrative_lines = []
    reader_lines = []
    other = None
    fence = None

    for raw in lines:
        line = raw.strip()
        marker = re.match(r"^(`{3,}|~{3,})", line)
        if marker:
            run = marker[1]
            fence = None if fence and run[0] == fence[0] and len(run) >= len(fence) else (fence or run)
        if fence or marker:
            if current == "narrative":
                narrative_lines.append(raw)
            elif current == "reader":
                reader_lines.append(raw)
            elif current == "other" and other is not None:
                other["lines"].append(raw)
            continue
        if not line:
            if current == "narrative":
                narrative_lines.append("")
            elif current in ("reader", "other"):
                (reader_lines if current == "reader" else other["lines"]).append("")
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            if "—" in title:
                title = title.split("—", 1)[1].strip()
            result["title"] = title
            continue
        if line.startswith("## "):
            current = _heading_role(line[3:].strip())
            if current == "other":
                other = {"heading": line[3:].strip(), "lines": []}
                result["other"].append(other)
            continue
        if current is None:
            if line.startswith("- Status:"):
                result["status"] = line.split(":", 1)[1].strip()
            elif line.startswith("- Source span:"):
                result["sourceSpan"] = line.split(":", 1)[1].strip()
            elif line.startswith("- Heading path:"):
                result["headingPath"] = line.split(":", 1)[1].strip()
            continue

        if current == "precis":
            precis_lines.append(line.lstrip("- ").strip())
            continue
        if current == "narrative":
            narrative_lines.append(raw)
            continue
        if current == "reader":
            reader_lines.append(raw)
            continue
        if current == "other":
            other["lines"].append(raw)
            continue
        if current == "quotations" and line.startswith(">"):
            quote = line.lstrip("> ").strip()
            if quote:
                result["quotations"].append({"quote": quote, "significance": "", "locator": result["sourceSpan"] or section_id,
                                             "section": section_id, "form": "blockquote"})
            continue

        if not line.startswith(("-", "*", "•")):
            continue
        body = line.lstrip("-*• ").strip()
        locator = _extract_field(body, "locator") or result["sourceSpan"] or section_id

        if current == "claims":
            stance = _extract_field(body, "stance") or _extract_field(body, "立场") or "unspecified"
            core = re.split(r"\s*[—–-]+\s*(?:stance|立场)\s*[:：]|[;；]\s*locator\s*[:：]", body, maxsplit=1, flags=re.I)[0].strip()
            if core:
                result["claims"].append({"text": core, "stance": stance, "locator": locator, "section": section_id})
        elif current in ("concepts", "definitions"):
            core = re.split(r"[;；]\s*locator\s*:", body, maxsplit=1, flags=re.I)[0].strip()
            if ":" in core or "：" in core:
                term, desc = re.split(r"[:：]", core, maxsplit=1)
                entry = {"term": term.strip(" *`"), "description": desc.strip(), "locator": locator, "section": section_id}
                result[current].append(entry)
            elif core:
                result[current].append({"term": _short_label(core, 16), "description": core, "locator": locator, "section": section_id})
        elif current == "evidence":
            status = _extract_field(body, "status") or "unspecified"
            bears_on = _extract_field(body, "bears on")
            limits = _extract_field(body, "limits")
            core = re.split(r"[;；]\s*(?:status|bears on|limits|locator)\s*:", body, maxsplit=1, flags=re.I)[0].strip()
            if core:
                result["evidence"].append({
                    "text": core, "status": status, "bearsOn": bears_on,
                    "limits": limits, "locator": locator, "section": section_id,
                })
        elif current == "methods":
            core = re.split(r"[;；]\s*locator\s*:", body, maxsplit=1, flags=re.I)[0].strip()
            if ":" in core or "：" in core:
                name, desc = re.split(r"[:：]", core, maxsplit=1)
                result["methods"].append({"name": name.strip(" *`"), "description": desc.strip(), "locator": locator, "section": section_id})
            elif core:
                result["methods"].append({"name": _short_label(core, 16), "description": core, "locator": locator, "section": section_id})
        elif current == "relations":
            core = re.split(r"[;；]\s*locator\s*:", body, maxsplit=1, flags=re.I)[0].strip()
            m = re.search(r"(.+?)\s+(supports|challenges|refines|depends-on|causes|contrasts-with|part-of)\s+(.+)", core, re.I)
            if m:
                result["relations"].append({
                    "from": m.group(1).strip(), "kind": m.group(2).lower(),
                    "to": m.group(3).strip(), "locator": locator, "section": section_id,
                })
            elif core:
                result["relations"].append({"from": core, "kind": "relates", "to": "", "locator": locator, "section": section_id})
        elif current == "questions":
            basis = _extract_field(body, "basis") or locator
            core = re.split(r"[;；]\s*basis\s*:", body, maxsplit=1, flags=re.I)[0].strip()
            if core:
                result["questions"].append({"question": core, "basis": basis, "locator": locator, "section": section_id})
        elif current == "quotations":
            sig = _extract_field(body, "significance")
            m = re.search(r"[“\"](.+?)[”\"]", body)
            quote = m.group(1).strip() if m else re.split(r"\s*[—–-]\s*significance\s*:|;\s*locator\s*:", body, maxsplit=1, flags=re.I)[0].strip()
            if quote:
                result["quotations"].append({"quote": quote, "significance": sig, "locator": locator, "section": section_id})

    result["precis"] = " ".join(precis_lines).strip()
    result["narrative"] = "\n".join(narrative_lines).strip()
    result["readerNotes"] = "\n".join(reader_lines).strip()
    for entry in result["other"]:
        entry["text"] = "\n".join(entry.pop("lines")).strip()
    result["other"] = [entry for entry in result["other"] if entry["text"]]
    return result


def compile_archive(archive_path, work_id=None):
    """Compile any deep-reading archive (schema v1 or v2, PDF or non-PDF) into a WorkWiki."""
    arch = Archive(archive_path)
    wid = safe_id(work_id or arch.root.name)
    meta = arch.meta
    parsed_sections = []
    for sec in arch.sections:
        sid = sec["section_id"]
        note_path = arch.notes.get(sid)
        status = sec["status"]
        note_is_available = note_path and note_path.is_file()
        text = note_path.read_text(encoding="utf-8") if note_is_available and status in READ else ""
        parsed = parse_section_note(text, sid, sec.get("heading_path", sid), sec.get("source_span", ""))
        parsed["status"] = status if note_is_available or status not in READ else "missing-note"
        parsed["sourceSpan"] = sec.get("source_span", "")
        if text:
            parsed["noteUrl"] = "/works?" + urlencode(
                {"book": arch.root.name, "doc": note_path.relative_to(arch.root).as_posix()}
            )
        if not parsed["precis"] and parsed["narrative"]:
            parsed["precis"] = parsed["narrative"].split("\n\n", 1)[0]
        parsed_sections.append(parsed)

    # Aggregate concepts with cross-section occurrences
    concept_index = OrderedDict()
    for sec in parsed_sections:
        for item in [*sec["definitions"], *sec["concepts"]]:
            key = item["term"].strip().lower()
            if not key:
                continue
            if key not in concept_index:
                concept_index[key] = {
                    "term": item["term"],
                    "definition": item["description"],
                    "occurrences": [],
                }
            concept_index[key]["occurrences"].append({
                "section": sec["title"],
                "sectionId": sec["sectionId"],
                "locator": item["locator"],
                "note": item["description"],
            })

    all_claims = [c for s in parsed_sections for c in s["claims"]]
    all_evidence = [e for s in parsed_sections for e in s["evidence"]]
    all_methods = [m for s in parsed_sections for m in s["methods"]]
    all_tensions = [q for s in parsed_sections for q in s["questions"]]
    all_quotes = [q for s in parsed_sections for q in s["quotations"]]
    section_status = [s["status"] for s in parsed_sections]
    imported = meta.get("intake") == "markdown-index" and not READ.intersection(section_status)
    sidecar_path = arch.root / "palace.json"
    sidecar = read_json(sidecar_path) if sidecar_path.is_file() else {}
    notes = allowed_notes(arch)
    read_materials = {
        name.removesuffix(".md"): {"url": "/works?" + urlencode({"book": arch.root.name, "doc": name})}
        for name in ("argument-map.md", "reading-map.md", "synthesis.md", "contradictions.md") if name in notes
    }

    wiki = {
        "schemaVersion": SCHEMA_VERSION,
        "id": wid,
        "origin": "indexed-markdown" if imported else "deep-reading-archive",
        "archive": arch.root.name,
        "title": sidecar.get("title") or meta["title"],
        "subtitle": sidecar.get("subtitle") or meta.get("edition", ""),
        "creator": "、".join(meta.get("creators", [])) or "未知作者",
        "year": sidecar.get("year") or meta.get("year", ""),
        "domain": sidecar.get("domain") or meta.get("domain") or "通用精读作品",
        "format": meta.get("format", "markdown"),
        "sourceId": meta.get("source_id", ""),
        "question": sidecar.get("question", ""),
        "thesis": sidecar.get("thesis", ""),
        "coverage": {s: section_status.count(s) for s in dict.fromkeys(section_status)},
        "materials": read_materials,
        "compiledAt": datetime.now(timezone.utc).isoformat(),
        "sections": parsed_sections,
        "concepts": list(concept_index.values()),
        "claims": all_claims,
        "evidence": all_evidence,
        "methods": sidecar.get("methods") or all_methods,
        "tensions": all_tensions,
        "quotations": all_quotes,
        "arguments": [],
        "explorables": [],
    }
    wiki["visualProfile"] = {"label": "精读档案" if not imported else "材料索引", "accent": "teal",
                             "rationale": "视图由作品编创时选定。"}
    wiki["discovery"] = discovery.analyze_work_discoveries(wiki)
    return wiki


def compile_curated_atlas_work(atlas_id):
    """Add checked Atlas material to the full archive of the same edition."""
    archive_name = read_json(catalog.HOME / "atlas" / f"{atlas_id}.json")["book"]
    wiki = compile_archive(archive_dirs()[archive_name], work_id=atlas_id)
    try:
        checked = atlas.load(atlas_id)
    except (OSError, ValueError) as err:
        wiki["atlasIssue"] = str(err)
        return wiki
    work = checked["work"]
    wiki.update(
        origin="curated-atlas", title=work["name"], subtitle=wiki.get("subtitle", ""),
        question=work["question"], thesis=work["thesis"], year=str(work.get("year", "")),
        domain=atlas.registered(atlas_id).get("domain") or wiki.get("domain", ""),
        legacyLab=work.get("lab"), atlasRelease=checked["release"],
        visualProfile={
            "label": "器物与文献的两条轨迹" if work["layout"] == "layers" else "同一器物的多种读法",
            "accent": "terracotta" if work["layout"] == "layers" else "indigo",
            "rationale": "保留已有图读的材料、解释与边界。",
        },
    )
    wiki["atlas"] = {"chapters": work["chapters"], "edges": work["edges"], "layout": work["layout"]}
    for path in sorted(reasons.EXAMPLES.glob("*.json")):
        result = read_json(path)
        if result.get("work") != atlas_id:
            continue
        try:
            result = reasons.inspect({"id": atlas_id, "release": checked["release"]}, result)
        except (OSError, ValueError) as err:
            wiki.setdefault("argumentIssues", {})[path.stem] = str(err)
            continue
        graph = result["answer"]
        refs = {}
        for key, row in result["refs"].items():
            page = row["p"]
            refs[key] = dict(row, p=f"PDF p. {page}", page=page, workUrl="/works?" + urlencode(
                {"book": work["book"], "doc": "source.md", "page": page}
            ))
        wiki["arguments"].append({
            "id": path.stem, "title": graph["title"], "lead": graph["lead"], "origin": "curated-reason",
            "review": result.get("review", ""), "graph": graph, "refs": refs,
            "phrases": result.get("phrases"), "contrast": result.get("contrast"),
            "argdown": argdown.to_argdown(graph, graph["title"], work["name"]),
        })
    if "ratio:zither" in atlas.features(atlas_id):
        wiki["explorables"].append({
            "id": "zither-ratio", "kind": "ratio_explorer", "title": "比值变化能推出总人数变化吗？",
            "subtitle": "以下人数是假想条件，可比较不同场面的听奏比。",
            "parameters": [
                {"id": "performers", "label": "奏者人数", "min": 1, "max": 8, "step": 1, "value": 2, "unit": "人"},
                {"id": "audience", "label": "听众人数", "min": 4, "max": 40, "step": 1, "value": 12, "unit": "人"},
            ],
            "formula": "zither_ratio",
            "proseTemplate": "当 {{performers}} 名奏者面对 {{audience}} 名听众时，听众与奏者之比为 {{ratio}}:1。",
            "insight": "听众人数维持 12 人，奏者由 4 人变为 2 人，比值就由 3:1 变成 6:1。比值上升与听众增多需要不同的证据。",
        })
    for row in work["edges"]:
        wiki["tensions"].append({
            "question": row["ask"], "basis": row["result"], "section": "跨章联系",
            "locator": f"PDF pp. {row['from']['p']} ↔ {row['to']['p']}",
        })
    wiki["discovery"] = discovery.analyze_work_discoveries(wiki)
    return wiki


def _markdown_sections(markdown, title):
    """Index headings and physical line spans, leaving close reading status unset."""
    lines = markdown.splitlines()
    headings = [(1, title)]
    fence = None
    for i, line in enumerate(lines, 1):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            run = marker[1]
            if fence and run[0] == fence[0] and len(run) >= len(fence):
                fence = None
            elif not fence:
                fence = run
        heading = re.match(r"^ {0,3}#{1,2}\s+(.+?)\s*#*\s*$", line)
        if heading and not fence:
            if i == 1:
                headings.clear()
            headings.append((i, heading[1]))
    rows = []
    for index, (first, label) in enumerate(headings):
        last = headings[index + 1][0] - 1 if index + 1 < len(headings) else len(lines)
        rows.append({"section_id": f"s{index + 1:02d}", "heading_path": label,
                     "source_span": f"L{first}–L{last}", "status": "unread"})
    return rows


def ingest_markdown(slug, title, creator, markdown_text, domain="通用材料", year=""):
    """Register Markdown as a searchable source. Close reading happens in the archive workflow."""
    if not isinstance(title, str) or not title.strip() or not isinstance(markdown_text, str) or not markdown_text.strip():
        raise ValueError("请填写作品标题及 Markdown 原文")
    slug = safe_id(slug) if slug else safe_id(_slugify(title))
    target = READINGS_DIR / slug
    PALACE_ROOT.mkdir(parents=True, exist_ok=True)
    READINGS_DIR.mkdir(parents=True, exist_ok=True)
    with edit_lock(PALACE_ROOT):
        if (target.exists() or slug in archive_dirs() or (WORKS_DIR / slug).exists()
                or (catalog.HOME / "atlas" / f"{slug}.json").is_file()):
            raise ValueError(f"作品标识 {slug} 已使用，请选择新标识")
        checkpoint = {
            "schema_version": 1,
            "source": {
                "source_id": "sha256:" + hashlib.sha256(markdown_text.encode("utf-8")).hexdigest(),
                "fingerprint_strength": "strong", "title": title,
                "creators": [creator] if creator else [], "edition": year or "导入稿",
                "format": "markdown", "path_or_url": "source.md", "intake": "markdown-index",
                "domain": domain or "通用材料", "year": year,
            },
            "reading_plan": {
                "purpose": "作品归档", "scope": "whole work", "mode": "sequential",
                "section_order": _markdown_sections(markdown_text, title),
            },
            "progress": {"status": "unread", "updated_at": datetime.now(timezone.utc).isoformat()},
            "rolling_state": {},
        }
        checkpoint["progress"]["next_section_id"] = checkpoint["reading_plan"]["section_order"][0]["section_id"]
        with TemporaryDirectory(dir=READINGS_DIR) as tmp:
            folder = Path(tmp) / slug
            folder.mkdir()
            (folder / "source.md").write_text(markdown_text, encoding="utf-8")
            write_json(folder / "checkpoint.json", checkpoint)
            wiki = compile_archive(folder, work_id=slug)
            os.rename(folder, target)
        save_work(wiki)
        compile_corpus()
    return wiki


def save_work(wiki):
    WORKS_DIR.mkdir(parents=True, exist_ok=True)
    out_dir = WORKS_DIR / wiki["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "wiki.json", wiki)
    for a in wiki.get("arguments", []):
        if a.get("argdown"):
            write_atomic(out_dir / "argdown" / f"{safe_id(a['id'])}.argdown", a["argdown"])
    return out_dir / "wiki.json"


def _synthesize_detached_work(wid):
    corpus = read_json(CORPUS_PATH) if CORPUS_PATH.is_file() else {}
    corpus_entry = next((w for w in corpus.get("works", []) if w.get("id") == wid), {})
    mono_path = WORKS_DIR / wid / "monograph.json"
    mono = read_json(mono_path) if mono_path.is_file() else {}
    ed_dir = WORKS_DIR / wid / "editions"
    edition = {}
    if (ed_dir / "current.json").is_file():
        token = read_json(ed_dir / "current.json").get("id", "")
        if token and (ed_dir / f"{token}.json").is_file():
            edition = read_json(ed_dir / f"{token}.json")
    if not edition and ed_dir.is_dir():
        for p in sorted(ed_dir.glob("*.json")):
            if p.stem != "current":
                edition = read_json(p)
                break
    if not (corpus_entry or mono or edition):
        return None
    content = edition.get("content", {}) if isinstance(edition, dict) else {}
    args = [item for item in mono.get("act3_hardKnots", {}).get("arguments", []) if item and item.get("graph")]
    return {
        "schemaVersion": SCHEMA_VERSION,
        "id": wid,
        "origin": corpus_entry.get("origin") or ("curated-atlas" if mono else "detached-exemplar"),
        "archive": mono.get("archive") or wid,
        "title": mono.get("title") or corpus_entry.get("title") or content.get("title") or wid,
        "subtitle": corpus_entry.get("subtitle", ""),
        "creator": mono.get("creator") or corpus_entry.get("creator") or "",
        "year": str(mono.get("year") or corpus_entry.get("year") or ""),
        "domain": corpus_entry.get("domain", ""),
        "format": "detached",
        "sourceId": "",
        "question": mono.get("question") or corpus_entry.get("question") or content.get("question") or "",
        "thesis": mono.get("thesis") or corpus_entry.get("thesis") or "",
        "sourceStatus": "detached-exemplar",
        "coverage": {},
        "materials": {},
        "sections": [],
        "concepts": [],
        "claims": [],
        "evidence": [],
        "methods": [],
        "tensions": [],
        "quotations": [],
        "arguments": args,
        "explorables": [],
        "visualProfile": corpus_entry.get("visualProfile") or {
            "label": "离线示例",
            "accent": "teal",
            "rationale": "未挂载原始精读档案，仅展示已编创版本。",
        },
        "discovery": {"insights": [], "questions": [], "methods": []},
    }


def load_work(work_id):
    wid = safe_id(work_id)
    path = WORKS_DIR / wid / "wiki.json"
    record = read_json(path) if path.is_file() else {}
    if record.get("schemaVersion") != SCHEMA_VERSION:
        archives = archive_dirs()
        atlas_path = catalog.HOME / "atlas" / f"{wid}.json"
        alias = read_json(atlas_path).get("book") if atlas_path.is_file() else None
        if alias and alias in archives:
            record = compile_curated_atlas_work(wid)
            PALACE_ROOT.mkdir(parents=True, exist_ok=True)
            with edit_lock(PALACE_ROOT):
                save_work(record)
        elif wid in archives:
            record = compile_archive(archives[wid], work_id=wid)
            PALACE_ROOT.mkdir(parents=True, exist_ok=True)
            with edit_lock(PALACE_ROOT):
                save_work(record)
        else:
            record = _synthesize_detached_work(wid) or {}
    if record.get("schemaVersion") != SCHEMA_VERSION:
        raise ValueError(f"找不到已编译的作品 {wid}")
    return record


def list_works():
    return load_corpus().get("works", [])


def load_corpus():
    corpus = read_json(CORPUS_PATH) if CORPUS_PATH.is_file() else {}
    if corpus.get("schemaVersion") != SCHEMA_VERSION:
        corpus = compile_all()["corpus"]
    return corpus


def compile_corpus(active_archives=None):
    """Aggregate all compiled works into palace/corpus.json with cross-work synthesis & discovery."""
    works = []
    if active_archives is None:
        active_archives = archive_dirs()
    if WORKS_DIR.is_dir():
        for wp in sorted(WORKS_DIR.glob("*/wiki.json")):
            record = read_json(wp)
            if record.get("schemaVersion") == SCHEMA_VERSION and record.get("archive") in active_archives:
                works.append(record)

    cross = discovery.synthesize_cross_work(works)
    summary_works = []
    for w in works:
        summary_works.append({
            "id": w["id"],
            "title": w["title"],
            "subtitle": w.get("subtitle", ""),
            "creator": w.get("creator", ""),
            "year": w.get("year", ""),
            "domain": w.get("domain", ""),
            "origin": w.get("origin", ""),
            "question": w.get("question", ""),
            "thesis": w.get("thesis", ""),
            "visualProfile": w.get("visualProfile", {}),
            "counts": {
                "sections": len(w.get("sections", [])),
                "concepts": len(w.get("concepts", [])),
                "evidence": len(w.get("evidence", [])),
                "arguments": len(w.get("arguments", [])),
                "explorables": len(w.get("explorables", [])),
                "insights": len(w.get("discovery", {}).get("insights", [])),
                "questions": len(w.get("discovery", {}).get("questions", [])),
                "methods": len(w.get("discovery", {}).get("methods", [])),
            },
        })

    corpus = {
        "schemaVersion": SCHEMA_VERSION,
        "compiledAt": datetime.now(timezone.utc).isoformat(),
        "works": summary_works,
        "crossWork": cross,
    }
    PALACE_ROOT.mkdir(parents=True, exist_ok=True)
    write_json(CORPUS_PATH, corpus)
    return corpus


def compile_all():
    """Compile all current archives while keeping checked Atlas alias IDs."""
    PALACE_ROOT.mkdir(parents=True, exist_ok=True)
    with edit_lock(PALACE_ROOT):
        archives = archive_dirs()
        alias_root = catalog.HOME / "atlas"
        aliases = {
            read_json(p)["book"]: p.stem for p in sorted(alias_root.glob("*.json"))
        }
        records = []
        for slug, path in archives.items():
            atlas_id = aliases.get(slug)
            if atlas_id and atlas_id != slug and atlas_id in archives:
                raise ValueError(f"档案名 {atlas_id} 与已存在的图读标识重复")
            records.append(compile_curated_atlas_work(atlas_id) if atlas_id else compile_archive(path))
        compiled = []
        for record in records:
            save_work(record)
            compiled.append(record["id"])
        return {"compiled": compiled, "corpus": compile_corpus(archives)}
