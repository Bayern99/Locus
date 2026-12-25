"""Correct provenance labels in a saved edition without regenerating it.

A generated item may claim a layer its references cannot support (for example "source" while
citing only reading notes). The fix is deterministic: lower the label to what the cited passages
are. Text, references and structure stay as they were. The corrected content gets a new version;
the old version is kept and the change is recorded, so it can be reverted by pointing
current.json back.
"""
from copy import deepcopy

from . import composition as c, folio, visual_conception
from .catalog import digest, safe_id


def _supported(claimed, rows):
    if claimed == "source" and not any(r.get("kind") == "source" for r in rows):
        return "reader" if all(r.get("layer") == "reader" for r in rows) else "note"
    if claimed in ("note", "author") and all(r.get("layer") == "reader" for r in rows):
        return "reader"
    return claimed


def _walk(node, references, path, changes):
    if isinstance(node, dict):
        key = "epistemicKind" if isinstance(node.get("epistemicKind"), str) else "voice" if isinstance(node.get("voice"), str) else None
        if key:
            refs = [node["ref"]] if isinstance(node.get("ref"), str) and node["ref"] else []
            refs += [r for r in node.get("refs", []) if isinstance(r, str)]
            rows = [references[r] for r in refs if r in references]
            if rows:
                lowered = _supported(node[key], rows)
                if lowered != node[key]:
                    changes.append({"path": path, "field": key, "from": node[key], "to": lowered})
                    node[key] = lowered
        for k, v in node.items():
            _walk(v, references, f"{path}.{k}", changes)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, references, f"{path}[{i}]", changes)


def plan(work):
    """Return (corrected content, changes) for the current edition, writing nothing."""
    work = safe_id(work)
    row = c.open_edition(work)
    c.require(row, "这部作品还没有成稿")
    f = folio.build(work)
    content = deepcopy(row["content"])
    changes = []
    for key in ("parts", "landscape"):
        if content.get(key) is not None:
            _walk(content[key], f["references"], key, changes)
    for i, rival in enumerate(content.get("rivalReadings") or []):
        for key in ("parts", "landscape"):
            if rival.get(key) is not None:
                _walk(rival[key], f["references"], f"rivalReadings[{i}].{key}", changes)
    return row, content, changes, f


def apply(work):
    """Save a relabelled version, point current.json at it, and keep the old version."""
    row, content, changes, f = plan(work)
    if not changes:
        return dict(work=work, edition=row["id"], changes=[])
    visual_conception.check_layer_claims({"parts": content.get("parts", []), "landscape": content.get("landscape")},
                                         f["references"])
    c.check_edition(content, f)
    key = digest(content)
    ident = key[:40]
    record = dict(row, id=ident, digest=key, content=content,
                  relabelledFrom=row["id"], relabelChanges=changes, relabelNote="确定性纠正声部标签，正文与引用未改")
    home = c.destination(work)
    c.save(home / (ident + ".json"), record)
    c.save(home / "current.json", dict(id=ident))
    return dict(work=work, edition=ident, previous=row["id"], changes=changes)
