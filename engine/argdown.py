"""Universal computable Argdown engine: evaluation, sensitivity landscape, and .argdown interop."""
from collections import OrderedDict
import json
import re


def _compile_order(graph):
    sources = graph.get("sources", [])
    claims = graph.get("claims", [])
    rules = graph.get("rules", [])
    nodes = {n["id"]: n for n in [*sources, *rules, *claims]}
    if len(nodes) != len(sources) + len(rules) + len(claims):
        raise ValueError("推演中的命题和推法编号须唯一")
    incoming = {c["id"]: [] for c in claims}
    statement_ids = set(incoming) | {s["id"] for s in sources}
    for rule in rules:
        premises = rule["from"]
        if (rule["to"] not in incoming or not premises
                or len(set(premises)) != len(premises) or set(premises) - statement_ids):
            raise ValueError(f"推法缺少有效前提或结论: {rule['id']}")
        incoming[rule["to"]].append(rule)

    def parents(nid):
        if nid in incoming:
            return [r["id"] for r in incoming[nid]]
        return nodes[nid]["from"] if nid not in statement_ids else []

    order = OrderedDict()
    visiting = set()

    def visit(nid):
        if nid in order:
            return
        if nid in visiting:
            raise ValueError(f"检测到循环推理: {nid}")
        visiting.add(nid)
        for p in parents(nid):
            visit(p)
        visiting.remove(nid)
        order[nid] = parents(nid)

    root = graph.get("root")
    if root is not None:
        if root not in incoming:
            raise ValueError("推演入口须是判断")
        visit(root)
    for c in claims:
        visit(c["id"])
    for s in sources:
        visit(s["id"])
    return nodes, incoming, order


def evaluate(graph, off=None):
    """Return 3-valued support map: 0=缺理由, 1=有争议, 2=有理由."""
    off = set(off or ())
    nodes, incoming, order = _compile_order(graph)
    out = {}
    for nid, pids in order.items():
        if nid in incoming:
            if not pids:
                val = 0
            else:
                val = max(out.get(p, 0) for p in pids)
            if nid in off:
                val = min(1, val)
        else:
            if nid in off:
                val = 0
            elif not pids:
                val = 2
            else:
                val = min(2, *(out.get(p, 0) for p in pids))
        out[nid] = val
    return out


def _minimal_masks(masks):
    kept = []
    for mask in sorted(set(masks)):
        if not any((mask & k) == k for k in kept):
            kept.append(mask)
    return kept


def support_and_cut_sets(graph, target_id, off=None):
    """Compute minimal support sets and minimal cut sets of sources for target_id."""
    off = set(off or ())
    sources = graph.get("sources", [])
    nodes, incoming, order = _compile_order(graph)
    if target_id not in order:
        return {"supports": [], "cuts": []}
    bits = {s["id"]: 1 << i for i, s in enumerate(sources)}

    def decode(mask):
        return [s["id"] for s in sources if bits[s["id"]] & mask]

    memo = {}

    def supports(nid):
        if nid in off:
            return []
        if nid in bits:
            return [bits[nid]]
        if nid not in memo:
            pids = order.get(nid, [])
            if not pids:
                memo[nid] = []
            elif nid in incoming:
                rows = [supports(p) for p in pids]
                memo[nid] = _minimal_masks([m for row in rows for m in row])
            else:
                acc = [0]
                for p in pids:
                    row = supports(p)
                    acc = _minimal_masks([a | b for a in acc for b in row])
                    if not acc:
                        break
                memo[nid] = acc
        return memo[nid]

    ways = supports(target_id)
    cuts = [0] if ways else []
    for way in ways:
        members = [bits[sid] for sid in decode(way)]
        next_cuts = []
        for mask in cuts:
            if mask & way:
                next_cuts.append(mask)
            else:
                for b in members:
                    next_cuts.append(mask | b)
        cuts = _minimal_masks(next_cuts)
    return {
        "supports": sorted([decode(m) for m in ways], key=len),
        "cuts": sorted([decode(m) for m in cuts], key=len),
    }


def sensitivity_landscape(graph):
    """Bret Victor Ladder-of-Abstraction sweep: evaluate every single-node intervention across all claims."""
    sources = graph.get("sources", [])
    rules = graph.get("rules", [])
    claims = graph.get("claims", [])
    root = graph.get("root")
    baseline = evaluate(graph, set())
    interventions = []
    for s in sources:
        interventions.append({"id": s["id"], "label": s["label"], "type": "source", "kind": s.get("kind", "材料")})
    for r in rules:
        interventions.append({"id": r["id"], "label": r["label"], "type": "rule", "kind": "推法"})

    matrix = []
    node_stats = {}
    for item in interventions:
        after = evaluate(graph, {item["id"]})
        row_states = {}
        broken = []
        contested = []
        for c in claims:
            cid = c["id"]
            val = after.get(cid, 0)
            row_states[cid] = val
            if baseline.get(cid, 0) == 2 and val == 0:
                broken.append(cid)
            elif baseline.get(cid, 0) == 2 and val == 1:
                contested.append(cid)
        collapses_root = bool(root and baseline.get(root, 0) == 2 and after.get(root, 0) == 0)
        entry = {
            "id": item["id"],
            "label": item["label"],
            "type": item["type"],
            "kind": item["kind"],
            "states": row_states,
            "brokenClaims": broken,
            "contestedClaims": contested,
            "impactCount": len(broken) + len(contested),
            "collapsesRoot": collapses_root,
        }
        matrix.append(entry)
        node_stats[item["id"]] = entry

    root_sets = support_and_cut_sets(graph, root) if root else {"supports": [], "cuts": []}
    load_bearing = sorted(
        [m for m in matrix if m["impactCount"] > 0],
        key=lambda x: (-int(x["collapsesRoot"]), -len(x["brokenClaims"]), -x["impactCount"], x["id"]),
    )
    claim_resilience = []
    for c in claims:
        cs = support_and_cut_sets(graph, c["id"])
        claim_resilience.append({
            "id": c["id"],
            "label": c["label"],
            "supportRouteCount": len(cs["supports"]),
            "minCutSize": len(cs["cuts"][0]) if cs["cuts"] else 0,
            "singlePointsOfFailure": [cut[0] for cut in cs["cuts"] if len(cut) == 1],
        })
    return {
        "root": root,
        "claimIds": [c["id"] for c in claims],
        "claimLabels": {c["id"]: c["label"] for c in claims},
        "rootSupports": root_sets["supports"],
        "rootCuts": root_sets["cuts"],
        "interventions": matrix,
        "loadBearing": load_bearing[:6],
        "claimResilience": claim_resilience,
    }


def _inline(text):
    """Render arbitrary prose as one Argdown text span, never as syntax."""
    return re.sub(r'([\\\[\]<>*_#{}:,=;\-/+.`~!])', r'\\\1', " ".join(str(text).split()))


def to_argdown(graph, title="", work_title=""):
    """Export named statements, reconstructed arguments and directed objections."""
    nodes, _, _ = _compile_order(graph)
    challenges = graph.get("challenges", [])
    ids = [*nodes, *(c["id"] for c in challenges)]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", ident) for ident in ids):
        raise ValueError("Argdown 编号须唯一，并由字母或数字开头，只可使用字母、数字、点、连字符和下划线")
    if any(c["target"] not in nodes for c in challenges):
        raise ValueError("质疑对象未在推论图中找到")
    def yaml_string(text):
        # The Argdown front matter lexer recognizes any three literal equals signs.
        return json.dumps(text, ensure_ascii=False).replace("=", r"\u003d")

    lines = ["===", f"title: {yaml_string(title or graph.get('title', 'Memory Palace Argument'))}"]
    if work_title:
        lines.append(f"subTitle: {yaml_string(work_title)}")
    lines.extend(("model:", "  mode: strict", "===", ""))

    def comment(text):
        if text:
            lines.extend(("// " + " ".join(str(text).split()), ""))

    def statement(node, tag):
        label = _inline(node["label"])
        detail = _inline(node.get("detail", ""))
        refs = node.get("refs", [])
        locators = f" {json.dumps({'refs': list(refs)}, ensure_ascii=False)}" if refs else ""
        lines.extend((f"[{node['id']}]: {label}" + (f" — {detail}" if detail else "") + f" #{tag}{locators}", ""))

    comment(graph.get("lead"))
    for node in graph.get("sources", []):
        statement(node, {"材料":"evidence","精读转述":"reading-note"}.get(node.get("kind"),"author-claim"))
    for node in graph.get("claims", []):
        tag = "root" if node["id"] == graph.get("root") else "author-claim" if node.get("kind") == "作者解释" else "inference"
        statement(node, tag)
    for rule in graph.get("rules", []):
        ident = rule["id"]
        lines.extend((f"<{ident}>: {_inline(rule['label'])}", "", f"<{ident}>", ""))
        for index, premise in enumerate(rule["from"], 1):
            lines.append(f"({index}) [{premise}]")
        warrant = _inline(rule.get("warrant") or rule["label"])
        lines.extend((f"-- {warrant} --", f"({len(rule['from']) + 1}) [{rule['to']}]", ""))

    rules = {r["id"] for r in graph.get("rules", [])}
    for challenge in challenges:
        ident = challenge["id"]
        target = challenge["target"]
        statement({**challenge, "detail": challenge.get("why", "")}, "challenge")
        lines.extend((f"[{ident}]", f"  _> <{target}>" if target in rules else f"  -> [{target}]", ""))
        comment(challenge.get("test"))
    comment(graph.get("boundary"))
    comment(graph.get("next"))
    return "\n".join(lines).rstrip() + "\n"
