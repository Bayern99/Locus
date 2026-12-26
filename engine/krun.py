"""k-run check: is a locus-workflow run directory complete, and did each stage pass its gate? Zero-model.

This module is the rule; the workflow Skill only names the roles. A file that is absent is not a problem by
itself, because a light run skips stages. Presence of a later stage makes its inputs required.
"""
import hashlib
import json
from pathlib import Path

from . import kernel, unslop

# file -> gates. "verify": k-verify with no failed locations and no issues.
# "unslop": no errors. "unslop-strict": no errors and no warnings (the final verify copy).
GATES = {
    "10-简表.md": ("verify",),
    "20-破题.md": ("verify",),
    "21-对照.md": ("verify",),
    "30-样张.md": ("verify", "unslop"),
    "40-底本.md": ("verify",),
    "50-复核.md": ("verify",),
    "60-叙事.md": ("verify",),
    "70-核证版.md": ("verify", "unslop-strict"),
    "71-阅读版.md": ("unslop",),
}
# if the key exists, these must exist too
REQUIRES = {
    "60-叙事.md": ("40-底本.md", "61-diff.json", "62-语义核对.md"),
    "70-核证版.md": ("71-阅读版.md", "71-阅读版.notes.json"),
    "71-阅读版.md": ("70-核证版.md", "71-阅读版.notes.json"),
}
NOTES = "71-阅读版.notes.json"
DRAFT = "70-核证版.md"


def check(run_dir):
    d = Path(run_dir)
    if not d.is_dir():
        return dict(ok=False, stages=[], problems=[dict(file=str(run_dir), kind="missing", detail="运行目录不存在")])
    present = sorted(n for n in set(GATES) | {NOTES, "61-diff.json", "62-语义核对.md"} if (d / n).is_file())
    problems = []
    for name, gates in GATES.items():
        f = d / name
        if not f.is_file():
            continue
        text = f.read_text(encoding="utf-8")
        if "verify" in gates:
            s = kernel.verify(text)["summary"]
            if s["located"]["failed"] or s["issues"]:
                problems.append(dict(file=name, kind="verify",
                                     detail=f"定位失败 {s['located']['failed']}，issues {s['issues']}"))
        if "unslop" in gates or "unslop-strict" in gates:
            u = unslop.check(text)
            strict = "unslop-strict" in gates
            if u["errors"] or (strict and u["warnings"]):
                problems.append(dict(file=name, kind="unslop",
                                     detail=f"错误 {len(u['errors'])}，警告 {len(u['warnings'])}"
                                            + ("（核证版要求零警告）" if strict else "")))
    for name, needs in REQUIRES.items():
        if (d / name).is_file():
            for need in needs:
                if not (d / need).is_file() and not any(p["file"] == need and p["kind"] == "missing" for p in problems):
                    problems.append(dict(file=need, kind="missing", detail=f"{name} 存在时必须有 {need}"))
    notes = d / NOTES
    if notes.is_file() and (d / DRAFT).is_file():
        try:
            recorded = json.loads(notes.read_text(encoding="utf-8")).get("draftSha256")
        except ValueError:
            recorded = None
        current = hashlib.sha256((d / DRAFT).read_bytes()).hexdigest()
        if recorded != current:
            problems.append(dict(file=NOTES, kind="export-stale",
                                 detail="阅读版不是由当前核证版导出的：重跑 k-export"))
    return dict(ok=not problems, stages=present, problems=problems)
