"""Bounded source inputs, with immutable identities and exact text locators."""

import re
import unicodedata

from .catalog import digest, hash_file, load_archives, pages_for
from .retrieval import rank_pages


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def numbers(spec):
    result = []
    for part in spec.split(","):
        match = re.fullmatch(r"([1-9]\d*)(?:[-–]([1-9]\d*))?", part.strip())
        if not match:
            raise ValueError(f"页码格式无效 {part}")
        low, high = int(match[1]), int(match[2] or match[1])
        if not low <= high < low + 500:
            raise ValueError("请按问题分批指定连续范围")
        result.extend(range(low, high + 1))
    return sorted(set(result))


def page_spec(sid, n):
    return {"source": sid, "page": n, "ref": f"r-{digest(sid)[:10]}-p{n}"}


CAPTION = re.compile(
    r"^[\s#*]*(?:\d{1,2}\.\d{1,3}\.\s|(?:figure|fig\.?|plate|table|图|表)\s*\d+)",
    re.I | re.M,
)


def include_caption(ranked, count, pages, exact_codes):
    """Close at most one one-page gap. Preserve the top hits and direct object matches."""
    chosen = ranked[:count]
    if len(chosen) < 3 or len(ranked) <= count:
        return chosen
    cutoff, last, _ = chosen[-1]
    if any(code in re.sub(r"\s+", "", pages[last]).casefold() for code in exact_codes):
        return chosen
    anchors = {p: t.get("section") for score, p, t in chosen[:-1][:3] if score >= 1.1 * cutoff}
    for score, p, trail in ranked[count:]:
        if score < 0.75 * cutoff:
            break
        section = trail.get("section")
        if not section or not (anchors.get(p - 1) == section == anchors.get(p + 1)):
            continue
        if CAPTION.search(pages[p]):
            why = dict(trail, between=[p - 1, p + 1], replaced=last,
                       reason="同节两处高分命中之间有图表题，补选该页供核读")
            return chosen[:-1] + [(score, p, why)]
    return chosen


def discover(topic, src, archive, count, retired=()):
    ranked = rank_pages(topic, archive)
    if retired:
        ranked = [row for row in ranked if page_spec(src["id"], row[1])["ref"] not in retired]
    query = topic["title"] + " " + topic["question"]
    codes = re.findall(r"[a-z]+\d+", query.casefold())
    selected = include_caption(ranked, count, pages_for(archive.root / "source.md"), codes)
    return [dict(page_spec(src["id"], n), foundVia=t) for _, n, t in selected]


def select(topic, page_args, line_args, withdraw, auto):
    origin = topic.get("synthesis") or topic.get("origin", {})
    inputs = {x["ref"]: x for x in origin.get("selection", [])}
    archives = load_archives(topic)
    aliases = {
        key: src
        for src in topic["sources"]
        for key in (src.get("archive"), src["id"])
        if key
    }
    for spec in page_args:
        book, sep, value = spec.rpartition(":")
        if not sep or book not in aliases:
            raise ValueError(
                f"请指定已加入档案的标识及物理页，如 档案名:12-14,17。收到 {spec}"
            )
        for n in numbers(value):
            row = page_spec(aliases[book]["id"], n)
            inputs[row["ref"]] = row
    for spec in line_args:
        book, section, portion = spec.rsplit(":", 2)
        if book not in aliases or "," in portion:
            raise ValueError("结构文本需用已加入的档案名:节标识:连续行段")
        ns = numbers(portion)
        src = aliases[book]["id"]
        bounds = [ns[0], ns[-1]]
        ref = "r-" + digest([src, section, bounds])[:16]
        inputs[ref] = {
            "ref": ref,
            "source": src,
            "page": None,
            "section": section,
            "lines": bounds,
        }
    automatic = {}
    if auto:
        if auto < 1:
            raise ValueError("自动选择的每书页数需为正数")
        for src in topic["sources"]:
            if any(item["source"] == src["id"] for item in inputs.values()):
                continue
            a = archives[src["archive"]]
            if a.meta.get("format") != "pdf":
                raise ValueError(f"请用 --lines 指定 {src['id']} 的节标识及原文行段")
            retired = set(topic.get("synthesis", {}).get("withdrawn", []))
            rows = discover(topic, src, a, auto, retired)
            if not rows:
                raise ValueError(f"{src['id']} 未找到相关已读页，请指定 --pages")
            automatic[src["id"]] = [row["page"] for row in rows]
            inputs.update({row["ref"]: row for row in rows})
    for ref in set(withdraw):
        if ref not in inputs:
            raise ValueError("撤回编号不在当前材料范围内 " + ref)
        del inputs[ref]
    if not inputs and not (withdraw and topic.get("synthesis")):
        raise ValueError("请至少选择一页或一段可核材料，用 --auto、--pages 或 --lines")
    return list(inputs.values()), automatic


def material(topic, selection):
    """Rebuild at preparation and acceptance. An edited anchor invalidates the proposal."""
    archives = load_archives(topic)
    sources = {s["id"]: s for s in topic["sources"]}
    keys, units, proof = {}, [], {}
    for item in selection:
        sid = item["source"]
        src = sources[sid]
        book = archives[src["archive"]]
        if sid not in keys:
            original = book.original()
            if not original:
                raise ValueError("无法复核精读对应版本的原件 " + sid)
            sha = hash_file(original)
            saved = book.meta.get("source_id", "")
            if saved.startswith("sha256:") and sha != saved[7:]:
                raise ValueError("原件版次与精读不一致 " + sid)
            keys[sid] = digest([src, book.meta, sha])
        n = item["page"]
        if n is not None:
            if book.meta["format"].lower() != "pdf":
                raise ValueError("无 PDF 页标的原件请用 --lines")
            segments = book.supporting_sections([n], [])
            raw = pages_for(book.root / "source.md")[n]
            locator = f"PDF {n}"
        else:
            if book.meta["format"].lower() == "pdf":
                raise ValueError("PDF 原件请用 --pages")
            segments = book.supporting_sections([], [item["section"]])
            lo, hi = item["lines"]
            lines = (book.root / "source.md").read_text().splitlines()
            if not 0 < lo <= hi <= len(lines):
                raise ValueError("结构文本行号超出原文")
            raw = "\n".join(lines[lo - 1 : hi])
            locator = f"{segments[0]['source_span']} · source.md 第 {lo}–{hi} 行"
        txt = normalize(raw)
        if not txt:
            raise ValueError(f"{sid} {locator} 缺文字层，需先核查原页或补 OCR")
        anchors = [
            [
                s["section_id"],
                s["status"],
                s["source_span"],
                hash_file(book.notes[s["section_id"]]),
            ]
            for s in segments
        ]
        ref = item["ref"]
        if ref in proof:
            raise ValueError("材料标识重复 " + ref)
        proof[ref] = {"edition": keys[sid], "text": digest(raw), "sections": anchors}
        units.append(
            {"ref": ref, "source": sid, "page": n, "locator": locator, "text": txt}
        )
    return units, proof
