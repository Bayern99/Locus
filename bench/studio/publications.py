"""Recheck all currently published editions and report their actual coverage and provenance."""

from collections import Counter
from pathlib import Path
from datetime import datetime, timedelta
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import composition, folio


def receipt(work, version=""):
    record = composition.open_edition(work, version)
    book = folio.build(work)
    content = record["content"]
    composition.check_edition(content, book)
    parts = content["parts"]
    sent = {r for step in parts for r in step["readRefs"]}
    cited = {r for step in parts for r in composition.scene_refs(step)}
    original = book["references"]
    calls = list(record["calls"].values())
    automatic = [entry for entry in calls if entry.get("ok")]
    start = [datetime.fromisoformat(entry["at"]) for entry in automatic]
    end = [t + timedelta(seconds=entry["elapsedSeconds"]) for t, entry in zip(start, automatic)]
    usage = Counter()
    for entry in automatic:
        usage.update(entry.get("usage") or {})
    return dict(
        work=work,
        version=record["id"],
        title=content["title"],
        question=content["question"],
        sourceStatus=book["sourceStatus"],
        fingerprint=book["fingerprint"],
        archiveUnits=len(book["sections"]),
        archiveCoverage=book["coverage"],
        archiveFragments=record["notesCount"],
        surveyPoints=len(content["survey"]),
        parts=[p["title"] for p in parts],
        forms=[p["visual"]["form"] for p in parts],
        selectedSourceFragments=sum(original[k]["kind"] == "source" for k in sent),
        citedByKind=dict(Counter(original[k]["kind"] for k in cited)),
        originalImages=sorted({n for p in parts for n in p["imagePages"]}),
        diagramReview=content.get("art", {}).get("review", {}).get("method"),
        editorialCorrections=sum(len(s["review"]["edits"]) for s in parts + [content]),
        links=len(content["links"]),
        experimentInputs=len(content["experiment"]["tests"]),
        cliCalls=len(automatic),
        suppliedSteps=len(calls) - len(automatic),
        models=sorted({entry["model"] for entry in automatic}),
        firstCliStart=min(start).isoformat() if start else None,
        lastCliFinish=max(end).isoformat() if end else None,
        acceptedCallsElapsedSeconds=sum(entry["elapsedSeconds"] for entry in automatic),
        acceptedCallsUsage=dict(usage),
    )


if __name__ == "__main__":
    results = [receipt(w["id"]) for w in composition.catalog()["works"] if w["composed"]]
    print(json.dumps(results, ensure_ascii=False, indent=2))
