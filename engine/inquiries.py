"""Versioned readings that carry a method from a worked inference to a new case."""
from datetime import datetime, timezone

from .arguments import anchors, unique, required
from .catalog import (Archive, HOME, allowed_notes, archive_dirs, digest,
                      hash_file, pages_for, read_json, safe_id)
from .material import normalize
from .releases import edit_lock, folder, released, write_atomic, write_json
from .work_reader import verified_pdf, audit_notes

ROOT = HOME / "inquiries"


def fields(row, names):
    for key in names.split():
        required(row[key])


def seq(row, name):
    items = row[name]
    if not isinstance(items, list) or not items:
        raise ValueError("请填写 " + name)
    return items


def validate(d):
    fields(d, "id title subtitle lead question limits reviewer")
    for key in ("summary", "method"):
        for item in seq(d, key):
            required(item)
    for topic in d["topics"]:
        safe_id(topic)
    steps = unique(seq(d, "steps"), "id")
    sources = unique(seq(d, "sources"), "id")
    used, prior = set(), set()
    for s in sources.values():
        fields(s, "title context reading quote book")
        seq(s, "notes")
    for step in steps.values():
        fields(step, "title prior reason gain condition")
        refs = set(seq(step, "refs"))
        if not refs <= sources.keys() or not set(step["parents"]) <= prior:
            raise ValueError("推导缺少来源或所需的上一步 " + step["id"])
        used.update(refs)
        prior.add(step["id"])
    if used != sources.keys():
        raise ValueError("有未用于推导的材料")
    for r in seq(d, "rivals"):
        fields(r, "title explains test")
        if not set(seq(r, "refs")) <= sources.keys():
            raise ValueError("竞争解释缺来源")
    for probe in seq(d, "probes"):
        fields(probe, "title effect")
        if probe["step"] not in prior:
            raise ValueError("变动未指到推导")
    for row in seq(d, "reread"):
        fields(row, "old now")
        if row["ref"] not in sources:
            raise ValueError("改读未指到原文")
    exercise = d.get("exercise") or d.get("trial", {}).get("exercise")
    if exercise:
        if exercise["step"] not in steps:
            raise ValueError("演算未指到步骤")
        if exercise["kind"] == "count":
            fields(exercise, "title note")
            cols = seq(exercise,"columns")
            for item in seq(exercise, "rows"):
                fields(item, "name info")
                if len(item["values"]) != len(cols) or any(type(x) is not bool for x in item["values"]):
                    raise ValueError("演算标记与列数不符")
        elif exercise["kind"] != "deposition":
            raise ValueError("未知演算种类")


def all_anchors(d):
    for s in d["sources"]:
        yield s["id"], s
    trial = d.get("trial")
    if trial:
        for stage in ("before", "after"):
            for i, s in enumerate(trial[stage]):
                yield f"trial/{stage}/{i}", s


def evidence_stamp(s, book, notes, checks):
    n = s["page"]
    if type(n) is not int or n <= 0:
        raise ValueError("无效页码")
    rows = book.supporting_sections([n], [])
    raw = pages_for(book.root / "source.md")[n]
    start, end = anchors(dict(ref=f"PDF {n}", text=normalize(raw)),
                         {"excerpts": [s["quote"]]})[0]
    names = {book.notes[x["section_id"]].relative_to(book.root).as_posix() for x in rows}
    for link in s.get("notes", []):
        name, line = link["doc"], link["line"]
        if name not in notes or type(line) is not int or not 1 <= line <= len(notes[name].read_text().splitlines()):
            raise ValueError(f"无效精读定位 {name} {line}")
        names.add(name)
    chapters = {x["section_id"].split("-")[0] for x in rows}
    names.update(k for k in notes if k in ("argument-map.md", "contradictions.md", "synthesis.md")
                 or any(k.startswith("chapters/" + c + "-") for c in chapters))
    return dict(source=book.meta["source_id"], text=digest(raw), offsets=[start, end],
                context=digest([book.meta, rows, [c for c in checks if n in c["pages"]]]),
                notes={k: hash_file(notes[k]) for k in sorted(names)})


def stamps(d):
    """Missing inputs invalidate a reading without hiding its prior reasoning."""
    dirs = archive_dirs()
    cache, result = {}, {}
    for ref, s in all_anchors(d):
        try:
            slug = s["book"]
            if slug not in cache:
                a = Archive(dirs[slug])
                verified_pdf(a)
                cache[slug] = a, allowed_notes(a), audit_notes(a)
            result[ref] = evidence_stamp(s, *cache[slug])
        except (OSError, KeyError, ValueError) as exc:
            result[ref] = {"error": str(exc)}
    for t in d["topics"]:
        current = released(folder(t))
        key = "topic/" + t
        result[key] = ({"release": current.name, "text": hash_file(current / "topic.json")}
                       if current and (current / "topic.json").exists() else {"error": "未发布的专题"})
    return result


def delta(old, new):
    return sorted(k for k in set(new) | set(old) if new.get(k) != old.get(k))


def affected(d, changed):
    touched = set()
    for step in d["steps"]:
        if (any(x.startswith("topic/") for x in changed) or
                set(changed).intersection(step["refs"]) or touched.intersection(step["parents"])):
            touched.add(step["id"])
    return sorted(touched)


def snapshot(ident, rev=None):
    base = ROOT / safe_id(ident)
    rev = rev or (base / "current").read_text().strip()
    row = read_json(base / "releases" / (safe_id(rev) + ".json"))
    if digest(row)[:20] != rev or row["reading"]["id"] != ident:
        raise ValueError("版本内容与指纹不符")
    return dict(row, release=rev)


def check_trial(d, stamp):
    t = d.get("trial")
    if not t:
        return
    fields(t, "basedOn title prompt prediction finding verdict revise reviewer")
    original = snapshot(d["id"], t["basedOn"])
    if {k:v for k,v in d.items() if k != "trial"} != original["reading"]:
        raise ValueError("检验只对应推导封存时的内容。请用新案例重验，旧版检验保留在历史。")
    if {k:v for k,v in stamp.items() if not k.startswith("trial/")} != original["stamp"]:
        raise ValueError("检验后的开发依据已变化，请重审方法")
    used = {(s["book"], s["page"]) for s in d["sources"]}
    for stage in ("before", "after"):
        pages = set()
        for s in seq(t, stage):
            fields(s, "reading quote")
            key = (s["book"], s["page"])
            if key in used:
                raise ValueError("案例新证与已知材料重叠")
            pages.add(key)
        used.update(pages)
    for criterion in seq(t, "criteria"):
        fields(criterion, "item outcome")
    steps = {s["id"]:s for s in d["steps"]}
    for change in seq(t, "adjustments"):
        required(change["effect"])
        if change["ref"] not in steps[change["step"]]["refs"]:
            raise ValueError("案例修订未指到该步骤的依据")


def publish(ident, reason, reviewer):
    base = ROOT / safe_id(ident)
    with edit_lock(base):
        d = read_json(base / "draft.json")
        if ident != d["id"]:
            raise ValueError("目录与认识编号不符")
        validate(d)
        if d["reviewer"].strip() == "候选待核":
            raise ValueError("先按原页核查草稿，注明实际核查者和范围")
        stamp = stamps(d)
        for ref, item in stamp.items():
            if "error" in item:
                raise ValueError(ref + " " + item["error"])
        check_trial(d, stamp)
        previous = snapshot(ident) if (base / "current").exists() else {}
        if previous.get("reading") == d and previous["stamp"] == stamp:
            return previous["release"]
        row = dict(reading=d, stamp=stamp, reason=required(reason), reviewer=required(reviewer),
                   time=datetime.now(timezone.utc).isoformat(), previous=previous.get("release"))
        rev = digest(row)[:20]
        write_json(base / "releases" / (rev+".json"), row)
        snapshot(ident, rev)
        write_atomic(base / "current", rev+"\n")
        return rev


def inspect(ident, rev=None):
    row = snapshot(ident, rev)
    d = row["reading"]
    current = stamps(d)
    changed = delta(row["stamp"], current)
    details = {}
    for ref in changed:
        old = row["stamp"].get(ref, {})
        new = current.get(ref, {})
        details[ref] = (new.get("error") or
                        "、".join(delta(old.get("notes", {}), new.get("notes", {}))) or
                        "作品、页段或关联专题有变化")
    dirs = archive_dirs()
    authors = {}
    for book in {x["book"] for _,x in all_anchors(d)}:
        if book in dirs:
            authors[book] = "、".join(read_json(dirs[book]/"checkpoint.json")["source"]["creators"])
    topics = {}
    for t in d["topics"]:
        saved = folder(t)/"releases"/row["stamp"]["topic/"+t]["release"]/"topic.json"
        if saved.is_file():
            topics[t] = read_json(saved)["title"]
    return dict(row, authors=authors, topics=topics, changed=details, affected=affected(d, changed))


def catalog():
    entries = []
    for path in sorted(ROOT.glob("*/current")):
        row = snapshot(path.parent.name)
        d = row["reading"]
        pages = {}
        for _, s in all_anchors(d):
            pages.setdefault(s["book"], set()).add(s["page"])
        entries.append(dict(id=d["id"], title=d["title"], subtitle=d["subtitle"], lead=d["lead"], trial=bool(d.get("trial")),
                            topics=d["topics"], release=row["release"],
                            pages={k:sorted(v) for k,v in pages.items()}))
    return sorted(entries, key=lambda entry: (not entry["trial"],entry["id"]))


def materials(d, refs):
    """Bring precision reading, corrections and primary text together, labelled by voice."""
    dirs = archive_dirs()
    books, results = {}, []
    for s in d["sources"]:
        if s["id"] not in refs:
            continue
        slug = s["book"]
        if slug not in books:
            books[slug] = Archive(dirs[slug])
        book = books[slug]
        notes = allowed_notes(book)
        context = []
        for loc in s["notes"]:
            lines = notes[loc["doc"]].read_text().splitlines()
            item = lines[loc["line"]-1].strip() or next((v for v in lines[loc["line"]:] if v.strip()), "")
            context.append(dict(loc, passage=item))
        results.append(dict(s, text=normalize(pages_for(book.root / "source.md")[s["page"]]),
                            precisionReading=context,
                            corrections=[c["note"] for c in audit_notes(book)
                                         if s["page"] in c["pages"]]))
    return results

