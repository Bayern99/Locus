"""Read the curated atlas through the reference edition of Studio."""

from urllib.parse import urlencode
from . import argdown, atlas, diagrams, reasons
from .catalog import read_json, safe_id


def reference_works():
    """Discover curated reference works from atlas/*.json."""
    return tuple(p.stem for p in sorted(atlas.ROOT.glob("*.json")) if p.is_file())


def is_reference_work(work_id):
    return work_id in reference_works()


REFERENCE_WORKS = reference_works()


def open_monograph(work_id):
    """Build a checked monograph from the live archive, or fall back to compiled monograph.json."""
    ident = safe_id(work_id)
    try:
        result = build_monograph(ident)
    except (KeyError, ValueError, OSError):
        from . import wiki

        path = wiki.WORKS_DIR / ident / "monograph.json"
        if not path.is_file():
            raise
        result = read_json(path)
    return dict(result, features=atlas.features(ident))


def companions(work_id):
    """Offer native operations at the exact pages they use in this edition."""
    if not is_reference_work(work_id):
        return []
    try:
        m = open_monograph(work_id)
    except (KeyError, ValueError, OSError):
        return []
    results = []
    sections = m["act3_hardKnots"]
    for view, items in [
        ("reason", sections["arguments"]),
        ("diagram", sections["probes"]),
        ("lab", [m["act4_labs"]["nativeLab"]]),
    ]:
        for item in items:
            if not item:
                continue
            refs = item["refs"]
            pages = sorted({r["p"] for r in (refs.values() if isinstance(refs, dict) else refs)})
            params = {"id": work_id, "view": view}
            if view != "lab":
                params["key"] = item["id"]
            results.append(dict(title=item["title"], pages=pages, url="/atlas?" + urlencode(params)))
    return results


def _curated_arguments(row):
    request = {"id": row["work"]["id"], "release": row["release"]}
    for path in sorted(reasons.EXAMPLES.glob("*.json")):
        raw = read_json(path)
        if raw.get("work") != request["id"] or not raw.get("review"):
            continue
        checked = reasons.inspect(request, raw)
        graph = checked["answer"]
        yield {
            "id": path.stem,
            "title": graph["title"],
            "graph": graph,
            "version": checked["version"],
            "refs": checked["refs"],
            "figures": checked["figures"],
            "illustration": checked.get("illustration"),
            "sensitivity": argdown.sensitivity_landscape(graph),
            "argdown": argdown.to_argdown(graph, graph["title"], row["work"]["name"]),
            "review": checked["review"],
            "phrases": checked["phrases"],
            "contrast": checked.get("contrast"),
            "further": checked.get("further", []),
        }


def _curated_probes(row):
    work_id = row["work"]["id"]
    request = {"id": work_id, "release": row["release"]}
    for path in sorted(diagrams.EXAMPLES.glob("*.json")):
        raw = read_json(path)
        if raw.get("work") != work_id or not raw.get("review"):
            continue
        checked = diagrams.inspect(request, raw)
        yield {
            **checked["answer"],
            "id": path.stem,
            "refs": checked["refs"],
            "figures": checked["figures"],
        }


def build_monograph(work_id):
    """Return the published material with exact source locators and no disk writes."""
    ident = safe_id(work_id)
    if not is_reference_work(ident):
        raise ValueError("此作暂无精选图读。可在研读工坊编创。")
    row = atlas.load(ident)
    work = row["work"]
    lab = work.get("lab")
    if lab:
        thread = next(t for t in work["threads"] if t["id"] == lab["thread"])
        fig = (
            next(c["fig"] for c in work["cases"] if c["id"] == lab["case"])
            if lab["type"] == "cast"
            else thread["fig"]
        )
        lab = {**lab, "figure": fig}

    return {
        "schemaVersion": 4,
        "id": ident,
        "archive": work["book"],
        "title": work["name"],
        "creator": work["source"]["creator"],
        "year": work.get("year", ""),
        "question": work["question"],
        "thesis": work["thesis"],
        "release": row["release"],
        "act1_architecture": {"chapters": work["chapters"], "tensionArcs": work["edges"]},
        "act2_lens": {
            "kind": "reclassification_lens" if work["layout"] == "score" else "dual_track",
            "title": "同一批器物怎样随问题重新分组"
            if work["layout"] == "score"
            else "人们做了什么，后人怎样讲述",
            "threads": work["threads"],
            "cases": work.get("cases", []),
        },
        "act3_hardKnots": {"arguments": list(_curated_arguments(row)), "probes": list(_curated_probes(row))},
        "act4_labs": {"nativeLab": lab},
        "act5_retention": {
            "recallQuestions": work.get("recall", {}).get("questions", []),
            "references": list(atlas.references(work)),
        },
    }
