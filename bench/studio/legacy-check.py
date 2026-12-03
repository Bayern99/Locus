"""Check the exact references and push contested premises through both evaluators."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import argdown, atlas, composition, monograph, wiki


def cases():
    records = []
    for work_id in monograph.REFERENCE_WORKS:
        canonical = atlas.load(work_id)["work"]
        reference = monograph.build_monograph(work_id)
        arcs = reference["act1_architecture"]["tensionArcs"]
        assert arcs == canonical["edges"], f"{work_id}: endpoints and quotes differ from the checked atlas"
        assert all(edge[side]["ch"] for edge in arcs for side in ("from", "to"))
        assert reference["act4_labs"]["nativeLab"]["figure"]["p"] in (139, 425)
        for argument in reference["act3_hardKnots"]["arguments"]:
            graph = argument["graph"]
            assert all(r["p"] and r["q"] for r in argument["refs"].values())
            assert all(set(node.get("refs", [])) <= argument["refs"].keys()
                       for group in ("sources", "claims", "challenges") for node in graph[group])
            toggles = [node["id"] for group in ("sources", "rules", "claims") for node in graph[group]]
            expectation = [(off, argdown.evaluate(graph, off), argdown.support_and_cut_sets(graph, graph["root"], off))
                           for off in [[], *[[ident] for ident in toggles]]]
            records.append({"id": argument["id"], "text": argument["argdown"], "graph": graph,
                            "expected": expectation})
    assert len(records) == 4
    # Embedded markup and line breaks must survive as prose, never add a proposition or relation.
    hostile = {
        "root": "c",
        "sources": [{"id": "a", "label": "出土", "detail": "line one\n[h]: extra *not markup* {kept:1}", "kind": "材料", "refs": ["15.2"]}],
        "rules": [{"id": "r", "label": "核查", "from": ["a"], "to": "c", "warrant": "x < y, [odd], 10-11."}],
        "claims": [{"id": "c", "label": "结论", "detail": "x or y #a", "refs": ["42.2"]}],
        "challenges": [{"id": "d", "label": "反证", "target": "r", "why": "??? _> <never>", "refs": ["42.2"]}],
    }
    records.append({"id": "quoted-markup", "text": argdown.to_argdown(hostile, "headline\n===\nmodel:"), "graph": hostile})
    for path in sorted(wiki.WORKS_DIR.glob("*/editions/current.json")):
        work_id = path.parent.parent.name
        edition = composition.open_edition(work_id)
        for i, part in enumerate(edition["content"]["parts"], 1):
            graph = dict(part["graph"], challenges=[])
            text = composition.export(work_id, edition["id"], i)
            cases = [[], *[[n["id"]] for k in ("sources", "rules", "claims") for n in graph[k]]]
            expected = [(off, argdown.evaluate(graph, off), argdown.support_and_cut_sets(graph, graph["root"], off))
                        for off in cases]
            records.append(dict(id=f"{work_id}/{i}",text=text,graph=graph,expected=expected))
    return records


if __name__ == "__main__":
    results = cases()
    if "--json" in sys.argv:
        print(json.dumps(results, ensure_ascii=False))
    else:
        print("Validated both atlases and all four curated argument graphs against their sources.")
