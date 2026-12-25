"""Edition-specific diagrams. The same references drive the two reading modes."""
from .arguments import anchors, required, unique
from .catalog import Archive, HOME, allowed_notes, archive_dirs, digest, read_json, safe_id
from .inquiries import fields, materials, seq
from .material import normalize
from .work_reader import audit_notes, source_pages, structure, verified_pdf

ROOT = HOME / "atlas"
REGISTRY = ROOT / "registry" / "features.json"


def registered(work_id):
    """Curated per-work facts and features are declared as data, never as code branches."""
    return read_json(REGISTRY).get("works", {}).get(work_id, {}) if REGISTRY.is_file() else {}


def features(work_id):
    """Only registered, verified features are offered; nothing is switched on by default."""
    return list(registered(work_id).get("features", []))


def catalog():
    entries = []
    dirs = archive_dirs()
    for path in sorted(ROOT.glob("*.json")):
        try:
            work = read_json(path)
            if work["book"] in dirs and path.stem == work["id"]:
                entries.append(dict({k: work[k] for k in ("id", "book", "name", "year")}, features=features(work["id"])))
        except (KeyError, ValueError):
            continue
    return sorted(entries, key=lambda item: item["book"])


def check_box(box):
    x, y, w, h = box
    if not (x >= 0 and y >= 0 and w > 0 and h > 0 and x+w <= 1 and y+h <= 1):
        raise ValueError("图示范围超出原图")


def check_lab(lab, threads, cases, pages):
    fields(lab, "title intro insight")
    thread = threads[lab["thread"]]
    if lab["type"] == "roles":
        sources = {r["p"] for r in lab["refs"]}
        for place in seq(lab, "places"):
            fields(place, "name note")
            if not 0 <= place["spot"] < len(thread["fig"]["spots"]):
                raise ValueError("地名未在视图中定位")
        for row in seq(lab, "rows"):
            if (row["p"] not in sources or len(row["roles"]) != len(lab["places"])
                    or len(row["links"]) != len(row["roles"])
                    or any(i not in range(len(lab["roles"])) for i in row["roles"])):
                raise ValueError("地点与原页关系不齐")
    elif lab["type"] == "cast":
        refs = unique(lab["refs"], "use")
        bells = {b["id"] for b in lab["bells"]}
        if lab["case"] not in cases or lab["focus"] not in bells or len(bells) != len(lab["bells"]):
            raise ValueError("推演缺少器号或原图")
        layers = unique(lab["layers"], "id")
        if set(layers) != {"nest", "body", "tongue"}:
            raise ValueError("配对类别与推演不符")
        for layer in layers.values():
            for pair in layer["pairs"]:
                if len(pair) != 2 or pair[0] == pair[1] or set(pair) - bells:
                    raise ValueError("配对的器号有误")
            for item in layer.get("external", []):
                if set(item["bells"]) - bells:
                    raise ValueError("异地配对的器号有误")
        table = normalize(pages[refs["sizes"]["p"]])
        nests = {i: j for a,b in layers["nest"]["pairs"] for i,j in ((a,b),(b,a))}
        for b in lab["bells"]:
            row = f"|{b['id']}|{b['type']}|{b['height']}|{nests.get(b['id'], '')}|"
            if table.count(row) != 1:
                raise ValueError("型式、高度或套合与原表不符 " + row)
        for choice in lab["conflict"]["variants"]:
            if choice["ref"] not in refs or choice["bell"] not in bells:
                raise ValueError("冲突读法缺少原句或器号")
    else:
        raise ValueError("未知的图上推演")


def load(ident):
    ident = safe_id(ident)
    work = read_json(ROOT / (ident + ".json"))
    arch = Archive(archive_dirs()[work["book"]])
    if work["id"] != ident or work["sourceId"] != arch.meta["source_id"]:
        raise ValueError("图读与原作版次不符，请重新核读")
    verified_pdf(arch)
    fields(work, "name question thesis")
    pages = source_pages(arch)
    plan = read_json(ROOT / "structure" / (ident + ".json"))
    groups = structure(arch, allowed_notes(arch))
    chapter_keys = [g["key"] for g in groups if g["key"].startswith("ch") or g["key"] == "intro"]
    if set(chapter_keys) != set(plan["chapters"]):
        raise ValueError("全篇图与作品正文目录不符")
    chapters = []
    page_chapter = {}
    for group in groups:
        key = group["key"]
        if key not in chapter_keys:
            continue
        title, role = plan["chapters"][key]
        chapters.append(dict(key=key, title=required(title), role=required(role),
                             doc=group["doc"] or group["units"][0]["doc"]))
        for u in group["units"]:
            for lo, hi in u["pages"]:
                for p in range(lo, hi + 1):
                    page_chapter.setdefault(p, []).append(key)

    used = set()

    def number(item):
        p = item["p"]
        if type(p) is not int or p not in pages:
            raise ValueError(f"原作缺少 PDF {p}")
        used.add(p)
        return p

    def figure(fig):
        number(fig)
        required(fig["caption"])
        check_box(fig["box"])
        for spot in fig.get("spots", []):
            fields(spot, "name detail")
            check_box(spot["box"])

    def locate(ref):
        p = number(ref)
        required(ref["why"])
        anchors({"text": normalize(pages[p]), "ref": f"PDF {p}"}, {"excerpts": [ref["q"]]})
        ref["key"] = digest([p, normalize(ref["q"])])[:16]
        keys = page_chapter.get(p, [])
        if "ch" in ref and ref["ch"] not in keys:
            raise ValueError(f"PDF {p} 与所标章节不符")
        ref.setdefault("ch", next(iter(keys), ""))

    if work["layout"] not in ("score", "layers"):
        raise ValueError("未知的图读形式")
    score = work["layout"] == "score"
    cases = unique(seq(work, "cases"), "id") if score else {}
    for item in cases.values():
        fields(item, "name context")
        figure(item["fig"])
        if "thumbnail" in item:
            check_box(item["thumbnail"])
    threads = unique(seq(work, "threads"), "id")
    for t in threads.values():
        fields(t, "label title")
        nodes = unique(seq(t, "nodes"), "id")
        if score and nodes.keys() != cases.keys():
            raise ValueError("案例与线索不齐")
        if not score:
            figure(t["fig"])
            required(t["fig"]["notice"])
        if len(t["lanes"]) != (3 if score else 2):
            raise ValueError("图中类别与布局不符")
        for lane in t["lanes"]:
            required(lane)
        for n in nodes.values():
            fields(n, "cue seen read limit")
            if not score:
                fields(n, "name when")
            if type(n["lane"]) is not int or not 0 <= n["lane"] < len(t["lanes"]):
                raise ValueError("图中类别超出范围")
            for ref in seq(n, "refs"):
                locate(ref)
        a, b = t["pair"]["a"], t["pair"]["b"]
        if a == b or a not in nodes or b not in nodes:
            raise ValueError("对读需要两个不同的节点")
        fields(t["pair"], "join without rival test")
    edges = unique(seq(plan, "edges"), "id")
    if any(t.get("edge") and t["edge"] not in edges for t in threads.values()):
        raise ValueError("图版引用了未知的章节联系")
    covered = set()
    for edge in edges.values():
        fields(edge, "title kind result ask")
        for side in ("from", "to"):
            ref = edge[side]
            locate(ref)
            covered.add(ref["ch"])
    if covered != set(chapter_keys):
        raise ValueError("有正文篇章尚未连接到原句")

    lab_file = ROOT / "lab" / (ident + ".json")
    if lab_file.is_file():
        lab = read_json(lab_file)
        if lab.get("edge") and lab["edge"] not in edges:
            raise ValueError("推演引用了未知的章节联系")
        for ref in seq(lab, "refs"):
            locate(ref)
        check_lab(lab, threads, cases, pages)
        work["lab"] = lab
    recall = ROOT / "recall" / (ident + ".json")
    if recall.is_file():
        work["recall"] = read_json(recall)
        for question in work["recall"]["questions"]:
            for ref in question["refs"]:
                number(ref)
    arch.supporting_sections(used, [])
    offsets = read_json(arch.root / "checkpoint.json")["extraction"].get("printed_page_offsets", [])
    work.update(chapters=chapters, edges=plan["edges"], source=arch.descriptor(), offsets=offsets)
    release = digest([work, audit_notes(arch), pages, page_chapter])[:20]
    work["features"] = features(ident)
    return dict(work=work, release=release, pages=sorted(used))


def references(work):
    yield from work.get("lab", {}).get("refs", [])
    for thread in work["threads"]:
        for node in thread["nodes"]:
            yield from node["refs"]
    for edge in work["edges"]:
        yield edge["from"]
        yield edge["to"]


def current(request):
    record = load(request["id"])
    if record["release"] != request["release"]:
        raise ValueError("所用图读已经变动，请重新核对原页")
    return record["work"]


def passage(work, item):
    """Attach a reader's own selection to a chapter of this same edition."""
    p = int(item["p"])
    arch = Archive(archive_dirs()[work["book"]])
    units = arch.supporting_sections([p], [])
    keys = {u["section_id"].split("-")[0] for u in units}
    chapter = next((c for c in work["chapters"] if c["key"] in keys), None)
    if not chapter:
        raise ValueError("请选正文篇章中的原页")
    q = normalize(required(item["q"]))
    anchors(dict(ref=f"PDF {p}",text=normalize(source_pages(arch)[p])), dict(excerpts=[q]))
    return dict(p=p, q=q, ch=chapter["key"], key=digest([p,q])[:16],
                why=chapter["title"] + " · 自选原句", personal=True)


def packet(request):
    work = current(request)
    refs = {r["key"]: r for r in references(work)}
    selected = [passage(work,r) if isinstance(r,dict) else refs[r] for r in request["refs"]]
    if len(selected) != 2 or selected[0]["key"] == selected[1]["key"]:
        raise ValueError("请选择同一作品中的两处不同引句")
    note = required(request["note"])
    if len(note) > 3500:
        raise ValueError("每次提问最多 3500 字")
    sources = [dict(id=f"p{p}", page=p, book=work["book"], notes=[])
               for p in sorted({r["p"] for r in selected})]
    return dict(question=work["question"], release=request["release"], work=work["source"],
                method="比较 focus 两处。分别说明其作用或局限。在 basis 中为每页提供引句。",
                focus=[dict(p=r["p"], q=r["q"]) for r in selected], reader=note,
                previous=work["thesis"], sources=materials({"sources":sources}, {s["id"] for s in sources}))
