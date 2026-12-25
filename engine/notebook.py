"""Read-only indexes and structural comparisons for a single work's stored readings."""

from collections import defaultdict
import re

from . import wiki
from .catalog import HOME, digest, read_json, safe_id


TOKEN = re.compile(r"[a-f0-9]{40}\Z")
REVIEW_PATH = re.compile(r"^/(paragraphs|sources|claims|rules|items|links|frames)/(\d+)(?:/|$)")
WHOLE_FIELDS = {
    "question": "全篇问题",
    "opening": "开篇",
    "throughline": "主线",
    "returnTo": "收束",
    "links": "跨章对读",
    "experiment": "演练",
    "art": "全篇图",
    "research": "研究理解",
    "lenses": "读法",
    "review": "全篇复核",
    "editorialDossier": "选题档案",
    "landscape": "全篇地形",
    "palette": "配色",
    "typography": "版式",
    "pacing": "揭晓节奏",
    "boundaries": "材料边界",
    "rivalReadings": "并存读法",
    "revisionDiff": "修订对照",
    "assets": "辅助图版",
}
PART_FIELDS = {
    "title": "标题",
    "pivot": "问题",
    "sections": "原章范围",
    "readRefs": "取材范围",
    "readFigures": "原图范围",
    "imagePages": "原页图像",
    "quotation": "引文",
    "paragraphs": "释读",
    "visual": "局部图",
    "exhibit": "交互展台",
    "boundaryNote": "材料边界",
    "graph": "推导",
    "challenge": "待检验的解释",
    "review": "复核",
}


def strings(items):
    return list(dict.fromkeys(value for value in items if isinstance(value, str) and value))


def paragraphs(*items):
    return "\n\n".join(strings(items))


def valid_edition(row, work, *, filename=None, public=False):
    if not isinstance(row, dict) or not isinstance(row.get("content"), dict):
        return False
    token = row.get("id", "")
    content = row["content"]
    if not isinstance(token, str) or not TOKEN.fullmatch(token) or content.get("work") != work:
        return False
    if filename is not None and token != filename:
        return False
    fingerprint = digest(content)
    return row.get("digest") == fingerprint and (not public or token == fingerprint[:40])


def read_record(path):
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def public_editions(work):
    root = wiki.WORKS_DIR.resolve()
    folder = root / work / "editions"
    if folder.resolve() != folder:
        return []
    rows = []
    for path in folder.glob("*.json"):
        if path.is_symlink() or not TOKEN.fullmatch(path.stem):
            continue
        row = read_record(path)
        if valid_edition(row, work, filename=path.stem, public=True):
            rows.append(row)
    return sorted(rows, key=lambda row: (row.get("createdAt", ""), row["id"]), reverse=True)


def parents(row):
    content = row["content"]
    prior = content.get("previous") or {}
    origin = content.get("from") or {}
    return strings([origin.get("edition"), origin.get("against"), prior.get("id")])


def visible_editions(work, row):
    """Only visit private files named by the caller's selected reading and its ancestry."""
    public = public_editions(work)
    known = {item["id"] for item in public}
    result = [(item, "public") for item in public]
    if not valid_edition(row, work) or row["id"] in known:
        return result
    roots = (wiki.PALACE_ROOT.resolve() / "personal" / work, HOME / ".cache" / "studio" / work / "branches")
    roots = [path for path in roots if path.resolve() == path]
    selected = [row]
    while selected:
        item = selected.pop()
        token = item["id"]
        if token in known:
            continue
        known.add(token)
        result.append((item, "personal"))
        for origin in parents(item):
            if origin in known or not TOKEN.fullmatch(origin):
                continue
            for folder in roots:
                path = folder / (origin + ".json")
                if path.is_symlink():
                    continue
                ancestor = read_record(path)
                if valid_edition(ancestor, work, filename=origin):
                    selected.append(ancestor)
                    break
    return result


def _nested_refs(node):
    found = []
    if isinstance(node, list):
        for item in node:
            found.extend(_nested_refs(item))
    elif isinstance(node, dict):
        for k, v in node.items():
            if k == "ref" and isinstance(v, str) and v:
                found.append(v)
            elif k == "refs" and isinstance(v, list):
                found.extend(r for r in v if isinstance(r, str) and r)
            elif isinstance(v, (dict, list)):
                found.extend(_nested_refs(v))
    return found


def selected_refs(part):
    refs = [(part.get("quotation") or {}).get("ref")]
    for item in part.get("paragraphs", []) + (part.get("graph") or {}).get("sources", []):
        refs.extend(item.get("refs", []))
    refs.extend(item.get("ref") for item in (part.get("visual") or {}).get("items", []))
    if part.get("exhibit"):
        refs.extend(_nested_refs(part["exhibit"]))
    if isinstance(part.get("boundaryNote"), dict):
        refs.extend(part["boundaryNote"].get("refs", []))
    return strings(refs)


def used_refs(content):
    refs = [ref for part in content.get("parts", []) for ref in selected_refs(part)]
    for rival in content.get("rivalReadings", []):
        for part in rival.get("parts", []):
            refs.extend(selected_refs(part))
        if rival.get("landscape"):
            refs.extend(_nested_refs(rival["landscape"]))
    refs.extend((content.get("experiment") or {}).get("refs", []))
    for link in content.get("links", []):
        refs.extend([link.get("left"), link.get("right")])
    for frame in (content.get("art") or {}).get("frames", []):
        refs.extend(frame.get("refs", []))
    for container_key in ("editorialDossier", "landscape", "boundaries", "assets", "revisionDiff"):
        if content.get(container_key):
            refs.extend(_nested_refs(content[container_key]))
    if content.get("reopenRef"):
        refs.append(content["reopenRef"])
    research = content.get("research") or {}
    for item in research.get("findings", []) + research.get("issues", []):
        refs.extend(item.get("refs", []))
    for lens in content.get("lenses", []):
        refs.extend(ref for direction in lens.get("directions", []) for ref in direction.get("refs", []))
        for movement in lens.get("movements", []):
            passages = movement.get("paragraphs", []) + (movement.get("visual") or {}).get("panels", [])
            refs.extend(ref for passage in passages for ref in passage.get("refs", []))
    return strings(refs)


def graph_references(graph):
    nodes = {item["id"]: item.get("refs", []) for item in graph.get("sources", [])}
    incoming = defaultdict(list)
    for rule in graph.get("rules", []):
        incoming[rule["to"]].extend(rule.get("from", []))

    def visit(node, path):
        if node in path:
            return []
        return [
            *nodes.get(node, []),
            *[ref for parent in incoming.get(node, ()) for ref in visit(parent, path | {node})],
        ]

    return lambda node: strings(visit(node, set()))


def fix_refs(edit, data, fallback):
    """Resolve pointers to the fields reviewed, without interpreting model shorthand."""
    path = edit.get("path", "")
    for scope in ("graph", "visual", "art"):
        if path.startswith("/" + scope + "/"):
            data = data.get(scope) or {}
            path = path[len(scope) + 1 :]
            break
    if path.startswith("/quotation/"):
        return [(data.get("quotation") or {}).get("ref")]
    if path.startswith("/boundaryNote/"):
        bn = data.get("boundaryNote")
        return bn.get("refs", []) or fallback if isinstance(bn, dict) else fallback
    if path.startswith("/exhibit/"):
        return strings(_nested_refs(data.get("exhibit"))) or fallback
    match = REVIEW_PATH.match(path)
    if not match:
        return fallback
    group, offset = match[1], int(match[2])
    rows = data.get(group) or []
    if offset >= len(rows):
        return fallback
    row = rows[offset]
    if group == "links":
        return [row.get("left"), row.get("right")]
    if group == "claims":
        return graph_references(data)(row.get("id"))
    if group == "rules":
        collect = graph_references(data)
        return [ref for node in row.get("from", []) for ref in collect(node)]
    return row.get("refs") or ([row["ref"]] if row.get("ref") else fallback)


class Index:
    def __init__(self, folio):
        self.folio = folio
        self.refs = folio.get("references", {})
        self.sections = {row["id"]: row for row in folio.get("sections", [])}
        self.by_section = defaultdict(list)
        self.by_page = defaultdict(list)
        for ref, record in self.refs.items():
            if record.get("kind") == "note":
                for section in record.get("sectionIds", []):
                    self.by_section[section].append(ref)
            if record.get("kind") == "source" and record.get("page"):
                self.by_page[record["page"]].append(ref)
        self.entries = {}

    def add(
        self,
        kind,
        title,
        text,
        refs=(),
        sections=(),
        *,
        origin,
        identity=(),
        location=None,
        status="",
        locator="",
        **extra,
    ):
        if not isinstance(text, str) or not text.strip():
            return None
        refs = [ref for ref in strings(refs) if ref in self.refs]
        sections = strings(
            [*sections, *[section for ref in refs for section in self.refs[ref].get("sectionIds", [])]]
        )
        sections = [section for section in sections if section in self.sections]
        key = "n-" + digest([kind, title, text, refs, sections, origin, locator, identity])[:20]
        entry = self.entries.setdefault(
            key,
            dict(
                id=key,
                kind=kind,
                title=title,
                text=text,
                refs=refs,
                sections=sections,
                origin=origin,
                status=status,
                locator=locator,
                locations=[],
                **extra,
            ),
        )
        if location and location not in entry["locations"]:
            entry["locations"].append(location)
        return key

    def exact_source(self, page, text):
        if not text:
            return []
        quote = " ".join(text.split())
        matches = [ref for ref in self.by_page[page] if quote in " ".join(self.refs[ref]["text"].split())]
        return matches if len(matches) == 1 else []

    def archive(self, work):
        for index, q in enumerate(self.folio.get("questions", [])):
            if isinstance(q, str):
                self.add(
                    "研读问题",
                    "原精读计划",
                    q,
                    origin="精读档案",
                    identity=("plan", index),
                    status="待研究",
                    question=q,
                )
        for ref, record in self.refs.items():
            kind = {"map": "论证脉络", "contradictions": "核对记"}.get(record.get("kind"))
            if kind:
                locator = record.get("locator", "")
                self.add(
                    kind,
                    record.get("heading") or kind,
                    record.get("text", ""),
                    [ref],
                    origin="精读档案",
                    locator=locator,
                    identity=(ref,),
                    status="原档记录",
                )
        for section, ids in self.by_section.items():
            material = self.sections.get(section, {})
            notes = "\n\n".join(self.refs[ref]["text"] for ref in ids)
            parsed = wiki.parse_section_note(
                notes, section, material.get("heading", ""), material.get("locator", "")
            )
            for number, q in enumerate(parsed["questions"]):
                self.section_question(q, number)
        root = wiki.WORKS_DIR.resolve()
        path = root / work / "wiki.json"
        w = read_record(path) if path.resolve() == path else None
        if not isinstance(w, dict) or w.get("id") != work or w.get("sourceId") != self.folio.get("sourceId"):
            return
        if w.get("question") and w.get("atlasRelease") == self.folio.get("curatedRelease"):
            self.add(
                "研读问题",
                "作品研读问题",
                w["question"],
                origin="作品索引",
                identity=("question",),
                status="待研究",
                question=w["question"],
            )
        for index, q in enumerate(w.get("tensions", [])):
            if q.get("section") not in self.sections:
                self.curated_question(q, index, w)
        if w.get("atlasRelease") and w["atlasRelease"] == self.folio.get("curatedRelease"):
            for argument in w.get("arguments", []):
                self.curated_argument(argument)

    def section_question(self, q, index):
        question, section = q.get("question", ""), q.get("section", "")
        if not question:
            return
        basis, locator = q.get("basis", ""), q.get("locator", "")
        needle = " ".join(question.split())
        refs = [ref for ref in self.by_section[section] if needle in " ".join(self.refs[ref]["text"].split())]
        match = refs[:1] if len(refs) == 1 else []
        self.add(
            "精读问题",
            self.sections.get(section, {}).get("title", "精读疑问"),
            paragraphs(question, basis),
            match,
            [section],
            origin="精读档案",
            locator=locator,
            identity=(section, index),
            status="待研究",
            question=question,
        )

    def curated_question(self, q, index, wiki_record):
        question, section = q.get("question", ""), q.get("section", "")
        basis, locator = q.get("basis", ""), q.get("locator", "")
        if not wiki_record.get("atlasRelease") or wiki_record["atlasRelease"] != self.folio.get("curatedRelease"):
            return
        edges = [
            edge
            for edge in (wiki_record.get("atlas") or {}).get("edges", [])
            if edge.get("ask") == question and edge.get("result") == basis
        ]
        refs = [
            ref
            for edge in edges
            for end in ("from", "to")
            for ref in self.exact_source(edge[end]["p"], edge[end]["q"])
        ]
        self.add(
            "跨章对读",
            "精选图读问题",
            paragraphs(question, basis),
            refs,
            origin="精选图读",
            locator=locator,
            identity=(section, index),
            status="待研究",
            question=question,
        )

    def curated_argument(self, argument):
        mapping = {
            key: self.exact_source(row.get("page"), row.get("q")) for key, row in argument.get("refs", {}).items()
        }
        refs = [ref for ids in mapping.values() for ref in ids]
        graph = argument.get("graph") or {}
        collect = graph_references(graph)
        origin = "精选图读"
        identity = (argument.get("id"),)
        self.add(
            "精选论证",
            argument.get("title", "精选论证"),
            argument.get("lead", ""),
            refs,
            origin=origin,
            identity=identity,
            status="项目核读",
        )
        for claim in graph.get("claims", []):
            ids = [ref for key in collect(claim.get("id")) for ref in mapping.get(key, [])]
            self.add(
                "推论",
                claim.get("label", "精选论证"),
                claim.get("detail", ""),
                ids,
                origin=origin,
                identity=(*identity, claim.get("id")),
                status="项目核读",
            )
        for rule in graph.get("rules", []):
            ids = [ref for node in rule.get("from", []) for key in collect(node) for ref in mapping.get(key, [])]
            self.add(
                "推法",
                rule.get("label", "精选论证"),
                paragraphs(rule.get("warrant"), rule.get("boundary")),
                ids,
                origin=origin,
                identity=(*identity, rule.get("id")),
                status="项目核读",
            )
        self.add(
            "编创复核",
            argument.get("title", "精选论证"),
            argument.get("review", ""),
            refs,
            origin=origin,
            identity=identity,
            status="项目核读",
        )

    def review(self, data, refs, *, location, origin, context, art=False):
        review = data.get("review") or {}
        self.add(
            "编创复核",
            "扉页图审校" if art else "模型审校",
            review.get("note", ""),
            refs,
            origin=origin,
            identity=(context, art),
            location=location,
            status="模型复核",
        )
        for edit in review.get("edits", []):
            text = paragraphs(
                edit.get("reason"), "改稿　" + edit.get("text", ""), "原稿　" + edit.get("before", "")
            )
            self.add(
                "已核改动",
                "模型审校的改动",
                text,
                fix_refs(edit, data, refs),
                origin=origin,
                identity=(context, edit.get("path")),
                location=location,
                status="模型复核",
                pointer=edit.get("path", ""),
            )

    def edition(self, row, visibility, versions):
        content = row["content"]
        token = row["id"]
        stale = content.get("fingerprint") != self.folio.get("fingerprint")
        location = {"edition": token, "part": 0, "active": not stale}
        origin = "个人续读" if visibility == "personal" else "全篇编创"
        refs = used_refs(content)
        title = content.get("title") or "全篇研读"
        if stale:
            self.add(
                "历史读法",
                title,
                "全篇档案已变。仅列仍可定位的材料。",
                refs,
                origin=origin,
                identity=(token,),
                location=location,
                status="待重核",
                missingRefs=sum(ref not in self.refs for ref in refs),
            )
            return
        # Reuse exact copies of a local entry across publications while keeping
        # the same wording in two different interpretive contexts separate.
        context = digest(
            [content.get("question"), content.get("throughline"), content.get("returnTo"), parents(row)]
        )
        self.add(
            "全篇问题",
            title,
            content.get("question", ""),
            origin=origin,
            identity=(context,),
            location=location,
            status="模型读法",
            question=content.get("question", ""),
        )
        self.add(
            "全篇读法",
            title,
            content.get("throughline", ""),
            origin=origin,
            identity=(context,),
            location=location,
            status="模型读法",
        )
        self.add(
            "全篇收束",
            title,
            content.get("returnTo", ""),
            origin=origin,
            identity=(context,),
            location=location,
            status="模型读法",
        )
        for n, point in enumerate(content.get("survey", [])):
            ids = point.get("refs", [])
            used = any(ref in refs for ref in ids)
            self.add(
                "通读线索" if used else "未用线索",
                "通读留下的线索",
                point.get("thought", ""),
                ids,
                origin=origin,
                identity=(context, n),
                location=location,
                status="有引文在读法中" if used else "待展开",
            )
        for n, part in enumerate(content.get("parts", []), 1):
            self.part(part, n, location, origin, context)
        for link in content.get("links", []):
            self.add(
                "跨章对读",
                link.get("title", "跨章对读"),
                paragraphs(link.get("reading"), link.get("ask")),
                [link.get("left"), link.get("right")],
                origin=origin,
                identity=(context, link.get("a"), link.get("b")),
                location=location,
                status="模型读法",
                question=link.get("ask", ""),
                relatedParts=[link.get("a"), link.get("b")],
            )
        dossier = content.get("editorialDossier") or {}
        for idx, cand in enumerate(dossier.get("candidates", [])):
            self.add(
                "选题档案",
                f"{cand.get('entryKind', '候选')} · {cand.get('status', '')}",
                paragraphs(cand.get("question"), cand.get("appeal"), cand.get("verification"), cand.get("counterEvidence")),
                cand.get("refs", []),
                origin=origin,
                identity=(context, "cand", idx, cand.get("id")),
                location=location,
                status=cand.get("status", "模型读法"),
                question=cand.get("question", ""),
            )
        for idx, rej in enumerate(dossier.get("rejected", [])):
            self.add(
                "淘汰角度",
                rej.get("title", "淘汰角度"),
                rej.get("reason", ""),
                rej.get("refs", []),
                origin=origin,
                identity=(context, "rej", idx, rej.get("id")),
                location=location,
                status="rejected",
            )
        for idx, bd in enumerate(content.get("boundaries", [])):
            self.add(
                "材料边界",
                bd.get("label", "材料边界"),
                paragraphs(bd.get("gap"), bd.get("neededEvidence")),
                bd.get("refs", []),
                origin=origin,
                identity=(context, "boundary", idx),
                location=location,
                status="原档记录",
            )
        rev_diff = content.get("revisionDiff")
        if isinstance(rev_diff, dict):
            self.add(
                "修订对照",
                rev_diff.get("againstTitle") or "前版对照",
                paragraphs(rev_diff.get("summary"), rev_diff.get("before"), rev_diff.get("after")),
                origin=origin,
                identity=(context, "revisionDiff", rev_diff.get("againstEdition")),
                location=location,
                status="模型复核",
            )
        self.review(content, refs, location=location, origin=origin, context=context)
        if content.get("art"):
            self.review(content["art"], refs, location=location, origin=origin, context=context, art=True)
        self.research(content.get("research") or {}, location, origin, context, versions)
        self.lenses(row, location, origin, context)

    def lenses(self, row, location, origin, context):
        from . import lenses

        for number, lens in enumerate(lenses.available(self.folio, row)):
            ident = lens.get("id", "")
            lens_identity = (context, ident)
            location = dict(location, lens=number, movement=0)
            for step, movement in enumerate(lens["movements"]):
                visual = movement["visual"]
                labels = {"source": "据原文或图版", "author": "书中解释", "editor": "编读推论"}
                prose = [labels[x["voice"]] + "　" + x["text"] for x in movement["paragraphs"]]
                states = [s["caption"] for s in visual.get("stage", {}).get("states", [])]
                refs = strings(r for x in movement["paragraphs"] + visual["panels"] for r in x["refs"])
                self.add(
                    "图中发现",
                    movement["title"],
                    paragraphs(visual["turn"], *prose, *states),
                    refs,
                    origin=origin,
                    identity=(*lens_identity, step),
                    location=dict(location, movement=step),
                    status="编读推论",
                    lens=ident,
                )
            refs = strings(ref for passage in lenses.rows(lens) for ref in passage.get("refs", []))
            title = lens.get("title", "附读")
            closing = lens.get("returnTo", "")
            self.add(
                "全篇附读",
                title,
                closing,
                refs,
                origin=origin,
                identity=lens_identity,
                location=location,
                status="附读",
                lens=ident,
                question=lens.get("question", ""),
            )
            self.add(
                "分歧",
                title,
                lens.get("disagreement", ""),
                refs,
                origin=origin,
                identity=lens_identity,
                location=location,
                status="并存读法",
                lens=ident,
            )
            self.add(
                "附读待查",
                title,
                lens.get("open", ""),
                refs,
                origin=origin,
                identity=lens_identity,
                location=location,
                status="待研究",
                lens=ident,
                question=lens.get("open", ""),
            )
            for i, direction in enumerate(lens.get("directions", [])):
                question = direction.get("question", "")
                self.add(
                    "附读待查",
                    direction.get("title", title),
                    question,
                    direction.get("refs", []),
                    origin=origin,
                    identity=(*lens_identity, i),
                    location=location,
                    status="待研究",
                    lens=ident,
                    question=question,
                )

    def part(self, part, number, location, origin, full_context):
        here = dict(location, part=number)
        refs = selected_refs(part)
        context = digest(
            [full_context, part.get("title"), part.get("pivot"), part.get("paragraphs"), part.get("graph"), refs]
        )
        graph = part.get("graph") or {}
        collect = graph_references(graph)
        for claim in graph.get("claims", []):
            self.add(
                "推论",
                claim.get("label", "本步判断"),
                claim.get("detail", ""),
                collect(claim.get("id")),
                part.get("sections", []),
                origin=origin,
                identity=(context, claim.get("id")),
                location=dict(here, claim=claim.get("id")),
                status="模型读法",
            )
        for rule in graph.get("rules", []):
            ids = [ref for node in rule.get("from", []) for ref in collect(node)]
            self.add(
                "推法",
                rule.get("label", "从依据到判断"),
                paragraphs(rule.get("warrant"), rule.get("boundary")),
                ids,
                origin=origin,
                identity=(context, rule.get("id")),
                location=dict(here, claim=rule.get("id")),
                status="模型读法",
            )
        challenge = part.get("challenge") or {}
        for key, kind in (("hypothesis", "待检验的解释"), ("rival", "竞争解释"), ("observation", "改判条件")):
            self.add(
                kind,
                part.get("title", kind),
                challenge.get(key, ""),
                refs,
                part.get("sections", []),
                origin=origin,
                identity=(context, key),
                location=here,
                status="待研究",
                question=challenge.get(key, "") if key == "observation" else "",
            )
        bn = part.get("boundaryNote")
        if isinstance(bn, dict):
            self.add(
                "材料边界",
                bn.get("title") or part.get("title", "材料边界"),
                bn.get("text", ""),
                bn.get("refs", refs) or refs,
                part.get("sections", []),
                origin=origin,
                identity=(context, "boundaryNote"),
                location=here,
                status="原档记录",
            )
        elif isinstance(bn, str) and bn.strip():
            self.add(
                "材料边界",
                part.get("title", "材料边界"),
                bn,
                refs,
                part.get("sections", []),
                origin=origin,
                identity=(context, "boundaryNote"),
                location=here,
                status="原档记录",
            )
        exhibit = part.get("exhibit")
        if isinstance(exhibit, dict):
            ex_refs = strings(_nested_refs(exhibit)) or refs
            self.add(
                "交互展台",
                exhibit.get("title") or exhibit.get("kind", "交互展台"),
                paragraphs(exhibit.get("instruction"), exhibit.get("epistemicNote")),
                ex_refs,
                part.get("sections", []),
                origin=origin,
                identity=(context, "exhibit", exhibit.get("kind")),
                location=here,
                status="模型读法",
                exhibitKind=exhibit.get("kind", ""),
            )
        self.review(part, refs, location=here, origin=origin, context=context)

    def research(self, research, location, origin, context, versions):
        self.add(
            "研究理解",
            "本次研究",
            research.get("summary", ""),
            origin=origin,
            identity=(context, "summary"),
            location=location,
            status="模型读法",
        )
        for i, memo in enumerate(research.get("readings", [])):
            purpose = memo.get("purpose", "")
            text = paragraphs(memo.get("text"), memo.get("objection"))
            self.add(
                "重读札记",
                purpose or "本次补读",
                text,
                memo.get("refs", []),
                origin=origin,
                identity=(context, "memo", i),
                location=location,
                status="模型推论",
                objection=memo.get("objection", ""),
                readRefs=[ref for ref in strings(memo.get("readRefs", [])) if ref in self.refs],
                readFigures=[
                    ref for ref in strings(memo.get("readFigures", [])) if ref in self.folio.get("figures", {})
                ],
                imagePages=memo.get("imagePages", []),
            )
        review = research.get("review") or {}
        self.add(
            "编创复核",
            "本次研究与比较的核读",
            review.get("note", ""),
            origin=origin,
            identity=(context, "research-review"),
            location=location,
            status="模型复核",
            verdict=review.get("verdict", ""),
        )
        for i, finding in enumerate(research.get("findings", [])):
            knows = [item for item in finding.get("previous", []) if item.get("edition") in versions]
            parts = [part for part in finding.get("parts", []) if type(part) is int and part > 0]
            for part in parts or [0]:
                self.add(
                    "研究理解",
                    finding.get("title", "研究理解"),
                    finding.get("text", ""),
                    finding.get("refs", []),
                    origin=origin,
                    identity=(context, i, finding.get("kind"), finding.get("relation"), knows),
                    location=dict(location, part=part),
                    status=finding.get("relation", "模型读法"),
                    findingKind=finding.get("kind", ""),
                    alignment=finding.get("alignment", ""),
                    current=finding.get("current", []),
                    previous=knows,
                )
        for i, issue in enumerate(research.get("issues", [])):
            q = issue.get("question", "")
            self.add(
                "问题进展",
                q or "问题进展",
                paragraphs(q, issue.get("resolution"), issue.get("remaining")),
                issue.get("refs", []),
                origin=origin,
                identity=(context, i, issue.get("entry"), issue.get("status")),
                location=location,
                status=issue.get("status", "待研究"),
                issue=issue.get("entry", ""),
                question=q,
                remaining=issue.get("remaining", ""),
            )


def build(folio, row=None):
    work = safe_id(folio["id"])
    rows = visible_editions(work, row)
    current = row.get("id") if valid_edition(row, work) else ""
    versions = []
    index = Index(folio)
    index.archive(work)
    ids = {item["id"] for item, _ in rows}
    for item, visibility in rows:
        content = item["content"]
        token = item["id"]
        versions.append(
            dict(
                id=token,
                title=content.get("title", "全篇研读"),
                at=item.get("createdAt", ""),
                visibility=visibility,
                stale=content.get("fingerprint") != folio.get("fingerprint"),
                current=token == current,
                previous=[parent for parent in parents(item) if parent in ids],
            )
        )
        index.edition(item, visibility, ids)
    for entry in index.entries.values():
        if entry.get("issue") in index.entries:
            original = index.entries[entry["issue"]]
            original.setdefault("progress", []).append(entry["id"])
    return dict(work=work, entries=list(index.entries.values()), versions=versions)


def align(before, after):
    """Align identical parts, unique titles, then reciprocal overlaps of exact references."""
    old = set(range(len(before)))
    new = set(range(len(after)))
    matched = {}

    def take(a, b, reason):
        old.remove(a)
        new.remove(b)
        matched[b] = (a, reason)

    for key, reason in ((digest, "same"), (lambda part: part.get("title"), "title")):
        old_keys, new_keys = defaultdict(list), defaultdict(list)
        for i in sorted(old):
            old_keys[key(before[i])].append(i)
        for j in sorted(new):
            new_keys[key(after[j])].append(j)
        for value, indices in old_keys.items():
            if value and len(indices) == len(new_keys[value]) == 1:
                take(indices[0], new_keys[value][0], reason)

    old_refs = {i: set(selected_refs(before[i])) for i in old}
    new_refs = {j: set(selected_refs(after[j])) for j in new}
    options = defaultdict(list)
    reverse = defaultdict(list)
    for i, left in old_refs.items():
        for j, right in new_refs.items():
            overlap = len(left & right)
            if overlap >= 2 and 2 * overlap >= len(left | right):
                options[i].append(j)
                reverse[j].append(i)
    for i, offered in options.items():
        if len(offered) == 1 and len(reverse[offered[0]]) == 1:
            take(i, offered[0], "evidence")
    return matched, sorted(old)


def compare(folio, before_row, after_row):
    """Return an exact-field comparison. Alignment is editorial metadata, not a semantic conclusion."""
    work = safe_id(folio["id"])
    if not all(valid_edition(row, work) for row in (before_row, after_row)):
        raise ValueError("无法比较这些研读版本")
    before, after = before_row["content"], after_row["content"]
    known = folio.get("references", {})

    def summary(row):
        content = row["content"]
        return dict(
            id=row["id"],
            title=content.get("title", "全篇研读"),
            stale=content.get("fingerprint") != folio.get("fingerprint"),
            **{key: content.get(key, "") for key in ("question", "opening", "throughline", "returnTo")},
        )

    previous, current = summary(before_row), summary(after_row)
    same_sources = before.get("fingerprint") == after.get("fingerprint")
    old_refs, new_refs = set(used_refs(before)), set(used_refs(after))
    materials = dict(
        added=sorted((new_refs - old_refs) & known.keys()),
        removed=sorted((old_refs - new_refs) & known.keys()),
        shared=sorted(old_refs & new_refs & known.keys()),
        unknownBefore=len(old_refs - known.keys()),
        unknownAfter=len(new_refs - known.keys()),
    )
    old_parts, new_parts = before.get("parts", []), after.get("parts", [])
    matched, removed = align(old_parts, new_parts)
    sections = {row["id"] for row in folio.get("sections", [])}

    def difference(i, j, match):
        a = old_parts[i] if i is not None else {}
        b = new_parts[j] if j is not None else {}
        refs = [ref for ref in strings([*selected_refs(a), *selected_refs(b)]) if ref in known]
        return dict(
            before=None if i is None else i + 1,
            after=None if j is None else j + 1,
            beforeTitle=a.get("title", ""),
            afterTitle=b.get("title", ""),
            match=match,
            refs=refs,
            sections=[
                sid for sid in strings([*a.get("sections", []), *b.get("sections", [])]) if sid in sections
            ],
            moved=i is not None and j is not None and i != j,
            changed=[label for key, label in PART_FIELDS.items() if a.get(key) != b.get(key)],
        )

    parts = [
        difference(matched[j][0], j, matched[j][1]) if j in matched else difference(None, j, None)
        for j in range(len(new_parts))
    ]
    parts.extend(difference(i, None, None) for i in removed)
    readings = []
    if not previous["stale"] and not current["stale"]:
        for main, target in ((after_row, before_row), (before_row, after_row)):
            report = main["content"].get("research", {})
            findings = [
                item
                for item in report.get("findings", [])
                if any(x["edition"] == target["id"] for x in item.get("previous", []))
            ]
            if findings:
                readings.append(dict(edition=main["id"], findings=findings))
    out = dict(
        before=previous,
        after=current,
        comparable=same_sources and not previous["stale"],
        parts=parts,
        readings=readings,
        materials=materials,
        changed=[label for key, label in WHOLE_FIELDS.items() if before.get(key) != after.get(key)],
        schemaVersions={"before": before.get("schemaVersion", 1), "after": after.get("schemaVersion", 1)},
    )
    if after.get("revisionDiff") is not None:
        out["revisionDiff"] = after["revisionDiff"]
    return out
