"""Prepare source packets, retain model results and stage reviewable updates."""

from datetime import datetime, timezone
from pathlib import Path
import time
import uuid

from . import generation
from .arguments import compile_topic, dependency_sets, unique
from .catalog import digest, read_json, safe_id
from .material import material, select
from .releases import assemble, edit_lock, released, write_atomic, write_json


def base_state(path):
    draft = read_json(path / "topic.json")
    intake = read_json(path / "intake.json") if (path / "intake.json").exists() else {}
    current = released(path)
    base = {
        "draft": digest(draft),
        "intake": digest(intake),
        "release": current.name if current else None,
    }
    return draft, intake, base


def approved_readings(path, topic):
    """Retain corrections to what a source says, independently of the judgments it supports."""
    state = topic.get("synthesis", {})
    if "approvedReadings" in state:
        return dict(state["approvedReadings"])
    # Recover a review made before receipts included the structured correction list.
    if not state.get("proposal"):
        return {}
    folder = path / "proposals" / safe_id(state["proposal"])
    return (
        observation_edits(folder, topic)
        if (folder / "attempts/1.json").exists()
        else {}
    )


def observation_edits(dest, topic):
    first = read_json(dest / "attempts/1.json")
    old = {
        e.get("ref"): e.get("observation")
        for e in (first.get("answer") or {}).get("records", [])
        if isinstance(e, dict)
    }
    return {
        e["id"]: e["observation"]
        for e in topic["evidence"]
        if first["telemetry"].get("model") == "interactive"
        or old.get(e["id"]) != e["observation"]
    }


def prepare(path, page_args, line_args, withdraw, auto, reopen=()):
    with edit_lock(path):
        draft, _, base = base_state(path)
        if draft["places"] and not draft.get("synthesis"):
            raise ValueError(
                "现有专题由作者逐站编写。请用 focus 从其中一个地标的原页开立可重新统合的专题。"
            )
        selection, discovered = select(draft, page_args, line_args, withdraw, auto)
        units, proof = material(draft, selection)
        old = draft.get("synthesis", {}).get("proof", {})
        added = sorted(proof.keys() - old.keys())
        removed = sorted(old.keys() - proof.keys())
        modified = sorted(k for k in proof.keys() & old.keys() if old[k] != proof[k])
        approved = approved_readings(path, draft)
        if set(reopen) - approved.keys():
            raise ValueError("重新核查的编号没有对应的已核改读法")
        protected = {
            k: v
            for k, v in approved.items()
            if k in proof and k not in modified and k not in reopen
        }
        depends = dependency_sets(draft["places"])
        touched = [
            k for k, refs in depends.items() if refs.intersection(removed + modified)
        ]
        delta = {
            "added": added,
            "removed": removed,
            "modified": modified,
            "affected": touched,
            "considerNew": [p["id"] for p in draft["places"]] if added else [],
        }
        withdrawn = sorted(
            (set(draft.get("synthesis", {}).get("withdrawn", [])) | set(removed))
            - proof.keys()
        )
        active = {u["source"] for u in units}
        sources = [
            {k: s[k] for k in ("id", "title", "creator", "edition")}
            for s in draft["sources"]
            if s["id"] in active
        ]
        previous = [
            {
                **{k: p[k] for k in ("id", "title", "landmark", "question", "explanation",
                                     "conditions", "alternative", "update", "comparison") if k in p},
                **{
                    k: p["reasoning"][k]
                    for k in ("conclusion", "status", "basis", "requires")
                },
            }
            for p in draft["places"]
        ]
        packet = {
            "title": draft["title"],
            "question": draft["question"],
            "sources": sources,
            "units": units,
            "previous": previous,
            "withdrawn": withdrawn,
            "impact": delta,
        }
        if protected:
            packet["approvedReadings"] = protected
        if set(reopen) or set(approved) & set(modified):
            delta["reopened"] = sorted(set(reopen) | (set(approved) & set(modified)))
        if len(generation.prompt(packet)) > 100000:
            raise ValueError("本次输入超过 100,000 字符，请按研究问题缩小页段")
        key = uuid.uuid4().hex[:14]
        dest = path / "proposals" / key
        dest.mkdir(parents=True)
        work = {
            "id": key,
            "base": base,
            "selection": selection,
            "automatic": discovered,
            "proof": proof,
            "packet": packet,
            "preparedUTC": datetime.now(timezone.utc).isoformat(),
        }
        write_json(dest / "input.json", work)
        return dest, work


def verify_base(path, work):
    draft, intake, base = base_state(path)
    if base != work["base"]:
        raise ValueError("当前草稿、待办或发布版本已改变，请基于新版本重做建议")
    units, proof = material(draft, work["selection"])
    if units != work["packet"]["units"] or proof != work["proof"]:
        raise ValueError("建议生成后，原页、笔记或阅读状态已改变，请重新核对")
    return draft, intake


def stage(path, dest, work, answer):
    draft, _ = verify_base(path, work)
    topic = compile_topic(draft, work, answer, work["base"]["release"])
    assemble(path, topic)
    write_json(dest / "candidate.json", topic)
    write_atomic(dest / "review.md", review_text(topic, work["packet"]["previous"]))
    return {
        "proposal": dest.name,
        "status": "ready-for-review",
        "changes": topic["changes"][-1],
        "review": str(dest / "review.md"),
        "impact": work["packet"]["impact"],
    }


def process_result(path, dest, work, answer, telemetry):
    # Each attempt is immutable, even when an interactive agent supplies a correction.
    attempts = dest / "attempts"
    attempts.mkdir(exist_ok=True)
    attempt = attempts / (str(len(list(attempts.glob("*.json"))) + 1) + ".json")
    info = {"telemetry": telemetry, "answer": answer}
    try:
        if not answer:
            raise ValueError(telemetry.get("error", "没有生成结果"))
        done = stage(path, dest, work, answer)
        info["acceptedByChecks"] = True
        write_json(
            dest / "ready.json",
            {
                "attempt": attempt.name,
                "hash": digest(read_json(dest / "candidate.json")),
            },
        )
        return done
    except (KeyError, TypeError, ValueError, OSError) as exc:
        info["error"] = str(exc)
        raise ValueError(
            f"建议 {dest.name} 未通过校验，结果与费用记录在 {attempt}。{exc}"
        ) from exc
    finally:
        write_json(attempt, info)


def propose(path, args):
    start = time.perf_counter()
    dest, work = prepare(
        path,
        args.pages,
        args.lines,
        args.withdraw,
        args.auto,
        getattr(args, "reopen", ()),
    )
    if args.prepare:
        write_atomic(dest / "prompt.txt", generation.prompt(work["packet"]))
        return {
            "proposal": dest.name,
            "prompt": str(dest / "prompt.txt"),
            "impact": work["packet"]["impact"],
            "automatic": work["automatic"],
        }
    if not work["packet"]["units"]:
        result, stats = (
            retired(work),
            {"model": None, "elapsedSeconds": 0, "usage": None, "costUSD": 0},
        )
    else:
        result, stats = generation.generate(
            work["packet"], args.model, args.effort, args.timeout
        )
    with edit_lock(path):
        report = process_result(path, dest, work, result, stats)
    report["seconds"] = round(time.perf_counter() - start, 3)
    return report


def supply(path, ident, file):
    dest = path / "proposals" / safe_id(ident)
    with edit_lock(path):
        work = read_json(dest / "input.json")
        return process_result(
            path,
            dest,
            work,
            read_json(Path(file)),
            {
                "model": "interactive",
                "elapsedSeconds": None,
                "usage": None,
                "costUSD": None,
            },
        )


def review_text(topic, previous=()):
    before = {p["id"]: p for p in previous}
    lines = [
        f"# {topic['title']}",
        "",
        topic["question"],
        "",
        "请核对每条引句的上下文、页图、图注和脚注。逐项判断原文是否支持所标的作用，当前解释是否保留了作者的条件和分歧。",
        "自动校验可核引句位置、依赖和受保护的来源读法。正文有无扩大推断、删改比较的理由是否充分，仍须逐项审读。",
    ]
    for p in topic["places"]:
        r = p["reasoning"]
        lines.extend(
            [
                "",
                f"## {p['landmark']} · {p['title']}",
                "",
                r["conclusion"],
                f"判断 {r['status']}　视图 {r['view']}",
                "",
                *p["explanation"],
                "",
            ]
        )
        if r.get("delta"):
            lines.extend(["先前判断　" + r["delta"]["previous"], r["delta"]["why"], ""])
            old = before.get(p["id"], {})
            for key, label in (("explanation", "解释"), ("conditions", "条件"), ("alternative", "竞争解释")):
                if key in old and old[key] != p[key]:
                    values = old[key] if isinstance(old[key], list) else [old[key]]
                    lines.extend([f"历史{label}（仅供核对删改）", *("> " + v for v in values), ""])
        lines.extend(f"- {e['role']} · {e['ref']}　{e['reason']}" for e in r["basis"])
        lines.extend(f"- 依赖 {e['id']}　{e['reason']}" for e in r["requires"])
        lines.extend(
            [
                "",
                "条件　" + " / ".join(p["conditions"]),
                "另一解释　" + p["alternative"],
                "改判　" + p["update"],
            ]
        )
    for e in topic["evidence"]:
        lines.extend(
            [
                "",
                f"### {e['id']} · {e['source']} · {e['locator']}",
                "",
                e["observation"],
                "",
            ]
        )
        lines.extend("> " + q for q in e["excerpts"])
    for x in topic["synthesis"]["unused"]:
        lines.extend(["", f"暂不采用 {x['ref']}　{x['why']}"])
    return "\n".join(lines) + "\n"


def retired(work):
    claims = []
    for old in work["packet"]["previous"]:
        claims.append(
            dict(
                id=old["id"],
                landmark=old["landmark"],
                title=old["title"],
                question="撤下全部依据后还能保留什么判断？",
                conclusion="现行材料不足以继续判断。",
                status="insufficient",
                explanation=["先前依据已经全部撤下。可以从修订记录追溯原判断。"],
                conditions=["须取得与原问题相对应的现行材料。"],
                alternative="原来的几种解释目前无法取舍。",
                update="加入可定位的新材料后重新判定。",
                prediction="原先哪一步最依赖已撤下的材料？",
                recall="什么材料能恢复这个判断？",
                basis=[],
                requires=[],
                why="全部依据撤回，暂停原判断。",
            )
        )
    return {"records": [], "claims": claims, "unused": []}


def validate_current(topic):
    from .arguments import anchors, check_relations

    data = topic["synthesis"]
    raw, proof = material(topic, data["selection"])
    units = unique(raw, "ref")
    if proof != data["proof"]:
        raise ValueError("原文、精读范围或笔记改变，请 propose 重新统合")
    evidence = unique(topic["evidence"], "id")
    unused = unique(data["unused"], "ref")
    if (
        evidence.keys() & unused.keys()
        or (evidence.keys() | unused.keys()) != units.keys()
    ):
        raise ValueError("依据与选定材料不一致")
    if units.keys() & set(data["withdrawn"]):
        raise ValueError("已撤下材料仍在现行范围内")
    for ref, e in evidence.items():
        u = units[ref]
        if (
            e["source"] != u["source"]
            or e["pages"] != ([u["page"]] if u["page"] else [])
            or e["locator"] != u["locator"]
            or anchors(u, e) != e["offsets"]
        ):
            raise ValueError("引句或原文位置已改变 " + ref)
    check_relations(topic["places"], evidence)


def accept(path, ident, reviewer, reason, branch=False):
    from .releases import publish_locked

    if not reviewer.strip() or not reason.strip():
        raise ValueError("请填写实际核证者及核证结论")
    dest = path / "proposals" / safe_id(ident)
    with edit_lock(path):
        work = read_json(dest / "input.json")
        ready = read_json(dest / "ready.json")
        if max(int(p.stem) for p in (dest / "attempts").glob("*.json")) != int(
            Path(ready["attempt"]).stem
        ):
            raise ValueError("最后一次修订未通过校验，请先检查该次结果")
        answer = read_json(dest / "attempts" / safe_id(ready["attempt"]))
        draft, intake = verify_base(path, work)
        topic = compile_topic(draft, work, answer["answer"], work["base"]["release"])
        # Publication may take place on another day than generation.
        saved = read_json(dest / "candidate.json")
        topic["changes"][-1]["date"] = saved["changes"][-1]["date"]
        if digest(saved) != ready["hash"] or digest(topic) != ready["hash"]:
            raise ValueError("候选或输入已改变，请通过 supply 重新核证")
        deps = dependency_sets(topic["places"])
        checked = dict(work["packet"].get("approvedReadings", {}))
        checked.update(observation_edits(dest, topic))
        topic["synthesis"]["approvedReadings"] = checked
        for slug, item in intake.items():
            if item["state"] != "pending":
                continue
            refs = {
                x["ref"] for x in work["selection"] if x["source"] == item["source"]
            }
            if not refs:
                raise ValueError(f"新增档案 {slug} 尚未检查，请选取原页或记录暂缓理由")
            item.update(
                state="reviewed",
                note=reason,
                places=[k for k, v in deps.items() if v & refs],
            )
        # Old receipts remain in their respective immutable releases.
        audits = [
            s
            for s in draft.get("auditFiles", [])
            if s != draft.get("synthesis", {}).get("audit")
        ]
        name = f"proposals/{ident}/" + ("branch-review.md" if branch else "reviewed.md")
        if branch:
            topic["subtitle"] = "对照分支 · " + reason
        receipt = f"核证者　{reviewer}\n\n范围及结论　{reason}\n\n" + review_text(topic, work["packet"]["previous"])
        write_atomic(path / name, receipt)
        topic["auditFiles"] = audits + [name]
        topic["synthesis"].update(audit=name, proposal=ident)
        manifest, _ = publish_locked(path, reason, reviewer, topic, intake, branch)
        return {
            "release": manifest["release"],
            "affected": manifest["affected"],
            "revision": topic["revision"],
        }


def focus(source_path, place_id, new_path):
    """Reuse a curated landmark's original reading range without rewriting its authored comparisons."""
    from .material import page_spec

    active = released(source_path)
    if not active:
        raise ValueError("请先发布来源专题")
    topic = read_json(active / "topic.json")
    p = unique(topic["places"], "id")[place_id]
    sources = unique(topic["sources"], "id")
    evidence = unique(topic["evidence"], "id")
    refs = dependency_sets(topic["places"])[place_id].copy()
    todo = list(refs)
    while todo:
        more = set(evidence[todo.pop()].get("dependsOn", [])) - refs
        refs.update(more)
        todo.extend(more)
    originals = {}
    omitted = []
    scope = {}
    for ref in sorted(refs):
        e = evidence[ref]
        src = sources[e["source"]]
        if not src.get("archive") or not e.get("pages"):
            omitted.append(ref)
            continue
        originals[src["id"]] = src
        for page in e["pages"]:
            row = page_spec(src["id"], page)
            scope[row["ref"]] = row
    if not scope:
        raise ValueError("此位置没有可承接的精读原页，请用 init 选择材料")
    seed = {
        "topic": topic["id"],
        "release": active.name,
        "place": place_id,
        "omitted": omitted,
        "selection": list(scope.values()),
    }
    draft = {
        "id": new_path.name,
        "title": p["title"],
        "question": p["question"],
        "revision": "1",
        "subtitle": "沿《" + topic["title"] + "》的" + p["landmark"] + "回查原页。",
        "origin": seed,
        "sources": list(originals.values()),
        "places": [],
        "evidence": [],
        "changes": [],
    }
    new_path.mkdir(parents=True, exist_ok=False)
    write_json(new_path / "topic.json", draft)
    return {
        "topic": new_path.name,
        "pages": len(scope),
        "otherEvidenceNotImported": omitted,
    }
