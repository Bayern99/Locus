"""Cross-work resonance engine: zero-LLM local signal scan and deep read-only verification."""

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import re

from . import composition as c, config, discovery, folio, runner, wiki
from .catalog import HOME, digest, read_json, safe_id
from .generation import _array as arr, _object as obj, _STRING as S, _STRINGS as many
from .releases import write_json


_INT = {"type": "integer"}
_STOP_WORDS = discovery.STOP_TERMS | {
    "the", "and", "for", "with", "that", "this", "from", "into", "between", "about",
    "他们", "我们", "可以", "没有", "可能", "不是", "已经", "如果", "因为", "所以", "但是", "然而", "进行", "通过",
    "一个", "一次", "一种", "一些", "不同", "之间", "其中", "如何", "什么", "这样", "这种", "那些", "这些",
    "所有", "任何", "相关", "重要", "主要", "基本", "本身", "同时", "因此", "作为", "成为", "发生", "出现",
    "存在", "具有", "导致", "形成", "表明", "指出", "说明", "讨论", "记录", "材料", "研究", "作者", "问题",
    "关系", "过程", "部分", "结构", "以及", "或者", "还是", "是否", "如何", "为何", "虽然", "不仅", "而且",
    "仍然", "依然", "无法", "不能", "只能", "需要", "应当", "应当", "可能", "或者",
}

QUOTE_REF_SCHEMA = obj(ref=S, excerpt=S)
DEEP_CHECK_LLM = obj(
    decision=c.enum("invite", "dismiss"),
    title=S,
    summary=S,
    reason=S,
    targetPart=_INT,
    newRefs=many,
    targetRefs=many,
    boundary=S,
    evidenceQuotes=arr(QUOTE_REF_SCHEMA),
)
RESONANCE_AUDIT_LLM = obj(
    verdict=c.enum("pass", "dismiss"),
    note=S,
)


def _palace_root(home=None):
    if home is not None:
        p = Path(home).expanduser().resolve()
        return p if p.name == "palace" else p / "palace"
    return wiki.PALACE_ROOT


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _tokens(text):
    out = set()
    low = str(text or "").lower()
    for word in re.findall(r"[a-z0-9_-]{3,}", low):
        if word not in _STOP_WORDS:
            out.add(word)
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", str(text or "")):
        if len(run) <= 4 and run not in _STOP_WORDS:
            out.add(run)
        for i in range(len(run) - 1):
            bg = run[i : i + 2]
            if bg not in _STOP_WORDS:
                out.add(bg)
    return out


def _load_compiled_works(palace_root):
    works_dir = palace_root / "works"
    if not works_dir.is_dir():
        return {}
    records = {}
    for wp in sorted(works_dir.glob("*/wiki.json")):
        try:
            rec = read_json(wp)
        except (OSError, ValueError):
            continue
        wid = rec.get("id")
        if wid:
            records[wid] = rec
    return records


def _load_current_editions(palace_root):
    works_dir = palace_root / "works"
    editions = {}
    if not works_dir.is_dir():
        return editions
    for cur in sorted(works_dir.glob("*/editions/current.json")):
        wid = cur.parent.parent.name
        try:
            token = read_json(cur).get("id", "")
            ed_path = cur.parent / f"{token}.json"
            if token and ed_path.is_file():
                editions[wid] = read_json(ed_path)
        except (OSError, ValueError):
            continue
    return editions


def _work_profile(w):
    concept_terms = {}
    for c_row in w.get("concepts", []):
        key = discovery._term_key(c_row.get("term", ""))
        if key and key not in _STOP_WORDS and re.search(r"\w{2}", key):
            concept_terms[key] = c_row.get("term", key)
    chunks = [w.get("question", ""), w.get("thesis", "")]
    for m in w.get("methods", []):
        chunks.append(m.get("name", ""))
        chunks.append(m.get("description", ""))
    for t in w.get("tensions", []):
        chunks.append(t.get("question", ""))
        chunks.append(t.get("basis", ""))
    for c_row in w.get("claims", [])[:40]:
        chunks.append(c_row.get("text", ""))
    tokens = _tokens(" ".join(chunks))
    return concept_terms, tokens


def _best_matching_part(edition, terms_and_tokens):
    if not edition:
        return 1
    parts = edition.get("content", {}).get("parts", [])
    if not parts:
        return 1
    best_idx = 1
    best_score = -1
    for idx, part in enumerate(parts, 1):
        txt = " ".join(
            [
                part.get("title", ""),
                part.get("pivot", ""),
                " ".join(p.get("text", "") for p in part.get("paragraphs", [])),
                (part.get("quotation") or {}).get("excerpt", ""),
            ]
        )
        p_tokens = _tokens(txt)
        score = len(p_tokens & terms_and_tokens)
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def scan_local_resonance(home=None) -> dict:
    """Zero-LLM scan over compiled works & published editions writing palace/resonance.json."""
    palace_root = _palace_root(home)
    works = _load_compiled_works(palace_root)
    editions = _load_current_editions(palace_root)

    profiles = {wid: _work_profile(w) for wid, w in works.items()}
    work_ids = sorted(works.keys())
    candidates = []

    for i, w1 in enumerate(work_ids):
        for w2 in work_ids[i + 1 :]:
            c1, t1 = profiles[w1]
            c2, t2 = profiles[w2]
            shared_concepts = sorted(set(c1) & set(c2))
            shared_tokens = sorted((t1 & t2) - _STOP_WORDS)
            score = len(shared_concepts) * 4 + len(shared_tokens)
            if score < 2 and not shared_concepts:
                continue

            # Order pair so the newer/uncomposed work sparks reopening an existing edition if possible
            ed1 = editions.get(w1)
            ed2 = editions.get(w2)
            if ed1 and not ed2:
                new_wid, tgt_wid, tgt_ed = w2, w1, ed1
            elif ed2 and not ed1:
                new_wid, tgt_wid, tgt_ed = w1, w2, ed2
            elif ed1 and ed2:
                # Newer compiledAt / newer edition sparks reopening the older edition
                t_a = works[w1].get("compiledAt", "")
                t_b = works[w2].get("compiledAt", "")
                if t_a >= t_b:
                    new_wid, tgt_wid, tgt_ed = w1, w2, ed2
                else:
                    new_wid, tgt_wid, tgt_ed = w2, w1, ed1
            else:
                new_wid, tgt_wid, tgt_ed = w2, w1, None

            display_terms = [c1.get(k) or c2.get(k) or k for k in shared_concepts[:6]]
            if not display_terms:
                display_terms = shared_tokens[:6]
            overlap_set = set(shared_concepts) | set(shared_tokens)
            part_no = _best_matching_part(tgt_ed, overlap_set)
            new_title = works[new_wid].get("title", new_wid)
            tgt_title = works[tgt_wid].get("title", tgt_wid)
            term_str = "、".join(display_terms[:4])
            reason = (
                f"《{new_title}》与《{tgt_title}》在「{term_str}」等议题上存在重合线索（局部初筛信号，尚未经跨书核证）。"
                if term_str
                else f"《{new_title}》与《{tgt_title}》存在方法或张力线索（局部初筛信号）。"
            )
            cand_id = "res-" + digest([new_wid, tgt_wid, display_terms])[:12]
            candidates.append(
                {
                    "id": cand_id,
                    "newWorkId": new_wid,
                    "newWorkTitle": new_title,
                    "targetWorkId": tgt_wid,
                    "targetWorkTitle": tgt_title,
                    "targetEditionId": tgt_ed["id"] if tgt_ed else "",
                    "workId": tgt_wid,
                    "workTitle": tgt_title,
                    "sparkedBy": f"新书《{new_title}》提示重读",
                    "title": f"对照《{new_title}》重看《{tgt_title}》",
                    "reason": reason,
                    "sharedTerms": display_terms,
                    "score": score,
                    "targetPart": part_no,
                    "part": part_no,
                    "status": "local-signal",
                    "createdAt": _now_iso(),
                }
            )

    candidates.sort(key=lambda x: (-int(bool(x["targetEditionId"])), -x["score"], x["id"]))
    payload = {
        "schemaVersion": 1,
        "status": "local-signal",
        "scannedAt": _now_iso(),
        "workCount": len(works),
        "candidates": candidates[:24],
    }
    palace_root.mkdir(parents=True, exist_ok=True)
    write_json(palace_root / "resonance.json", payload)
    return payload


def load_resonance(home=None) -> dict:
    """Load palace/resonance.json and palace/resonance_verified.json."""
    palace_root = _palace_root(home)
    res_path = palace_root / "resonance.json"
    ver_path = palace_root / "resonance_verified.json"
    if res_path.is_file():
        local = read_json(res_path)
    else:
        local = scan_local_resonance(home=home) if (palace_root / "works").is_dir() else {"status": "local-signal", "scannedAt": "", "candidates": []}
    if ver_path.is_file():
        verified = read_json(ver_path)
    else:
        verified = {"verifiedInvitations": []}

    invitations = list(verified.get("verifiedInvitations", []))
    candidates = list(local.get("candidates", []))
    verified_pairs = {(v.get("newWorkId"), v.get("targetWorkId")) for v in invitations}
    remaining = [cand for cand in candidates if (cand.get("newWorkId"), cand.get("targetWorkId")) not in verified_pairs]
    return {
        "status": local.get("status", "local-signal"),
        "scannedAt": local.get("scannedAt", ""),
        "candidates": candidates,
        "verifiedInvitations": invitations,
        "suggestions": [*invitations, *remaining],
    }


def _mount_pair(new_work_id, target_work_id):
    mounts = {}
    for wid in (new_work_id, target_work_id):
        try:
            arch = folio.archive_for(wid)
        except ValueError:
            continue
        for name in (
            "checkpoint.json",
            "source.md",
            "sections",
            "chapters",
            "contradictions.md",
            "synthesis.md",
            "argument-map.md",
            "reading-map.md",
        ):
            target = arch.root / name
            if target.exists():
                mounts[f"works/{wid}/{name}"] = target
    return mounts


def _build_pair_aliases(new_folio, tgt_folio):
    n_map = {}
    t_map = {}
    blocks = []

    def add_book(prefix, f_obj, alias_map):
        wid = f_obj["id"]
        blocks.append(f"=== {wid}: {f_obj.get('title', wid)} ===\n")
        refs = f_obj.get("references", {})
        ordered = sorted(
            refs.items(),
            key=lambda kv: (0 if kv[1]["kind"] in ("synthesis", "contradictions", "map") else 1 if kv[1]["kind"] == "source" else 2),
        )
        for idx, (rid, row) in enumerate(refs.items(), 1):
            alias_map[f"{prefix}{idx}"] = f"{wid}:{rid}"
        rev = {v: k for k, v in alias_map.items()}
        for rid, row in ordered[:24]:
            al = rev[f"{wid}:{rid}"]
            blocks.append(f"{al} [{row['kind']} | {row['locator']}]\n{row['text'][:450]}\n")

    add_book("N", new_folio, n_map)
    add_book("T", tgt_folio, t_map)
    return n_map, t_map, "".join(blocks)


def deep_resonance_check(
    new_work_id,
    target_work_id=None,
    runtime=None,
    *,
    home=None,
    cache_dir=None,
    packets=False,
) -> dict:
    """Mount new_work_id + target_work_id, run explore_readonly + --no-tools audit, and persist verifiedInvitations."""
    new_wid = safe_id(new_work_id)
    palace_root = _palace_root(home)
    local = load_resonance(home=home)
    works = _load_compiled_works(palace_root)
    editions = _load_current_editions(palace_root)

    if target_work_id:
        pairs = [(new_wid, safe_id(target_work_id))]
    else:
        cand_targets = [
            (c_row["newWorkId"], c_row["targetWorkId"])
            for c_row in local.get("candidates", [])
            if c_row.get("newWorkId") == new_wid or c_row.get("targetWorkId") == new_wid
        ]
        if cand_targets:
            pairs = [
                (new_wid, t if n == new_wid else n)
                for n, t in cand_targets[:2]
            ]
        else:
            others = [wid for wid in sorted(works) if wid != new_wid]
            c.require(bool(others), "馆藏中没有可供对照的另一部作品")
            pairs = [(new_wid, others[0])]

    rt_overrides = {}
    if isinstance(runtime, dict):
        for k in ("backend", "model", "fast_model", "effort", "fast_effort"):
            if runtime.get(k) is not None:
                rt_overrides[k] = runtime[k]

    eff_cache = Path(cache_dir) if cache_dir is not None else ((palace_root.parent / ".cache" / "resonance") if home else (HOME / ".cache" / "resonance"))

    ver_path = palace_root / "resonance_verified.json"
    existing_ver = read_json(ver_path).get("verifiedInvitations", []) if ver_path.is_file() else []
    by_pair = {(v["newWorkId"], v["targetWorkId"]): v for v in existing_ver if v.get("newWorkId") and v.get("targetWorkId")}
    checked_pairs = []

    for n_wid, t_wid in pairs:
        new_folio = c.book_for(n_wid)
        tgt_folio = c.book_for(t_wid)
        tgt_ed = editions.get(t_wid)
        max_parts = max(1, len((tgt_ed or {}).get("content", {}).get("parts", [])))
        n_map, t_map, material = _build_pair_aliases(new_folio, tgt_folio)
        all_aliases = {**n_map, **t_map}
        mounts = _mount_pair(n_wid, t_wid)

        ed_summary = ""
        if tgt_ed:
            ed_c = tgt_ed["content"]
            ed_summary = "\n目标作品已有研读概述：\n" + c.encode(
                {
                    "title": ed_c.get("title", ""),
                    "question": ed_c.get("question", ""),
                    "parts": [{"part": i, "title": p.get("title", ""), "pivot": p.get("pivot", "")} for i, p in enumerate(ed_c.get("parts", []), 1)],
                }
            )

        prompt = (
            "你是跨作品呼应核查编辑。检查新作品（N 编号）与既有作品（T 编号）之间是否存在实质的概念张力、方法挑战或值得重读的对照。\n"
            "仅凭表面词面相同不能发出重读邀请（若只是表面重合，给 decision='dismiss'）。\n"
            "若确实发现值得带着新书重开既有读法某一步的实质原因，给 decision='invite'，指定 targetPart (1..步骤数)、"
            "newRefs (N 编号)、targetRefs (T 编号)、evidenceQuotes（逐字摘录所引段落以供核查）与 boundary（不能跨界推论的边界）。\n\n"
            + material
            + ed_summary
        )

        def validate_check(ans):
            c.require(bool(ans["title"].strip() and ans["summary"].strip() and ans["reason"].strip() and ans["boundary"].strip()), "呼应核查说明不能为空")
            c.require(1 <= ans["targetPart"] <= max_parts, "targetPart 超出范围")
            c.require(set(ans["newRefs"]) <= n_map.keys(), "newRefs 须使用 N 编号")
            c.require(set(ans["targetRefs"]) <= t_map.keys(), "targetRefs 须使用 T 编号")
            if ans["decision"] == "invite":
                c.require(bool(ans["newRefs"]) and bool(ans["targetRefs"]) and bool(ans["evidenceQuotes"]), "invite 必须给出两端依据与逐字摘录")
            for q in ans["evidenceQuotes"]:
                c.require(q["ref"] in all_aliases, "evidenceQuotes.ref 无效")
                wid, rid = all_aliases[q["ref"]].split(":", 1)
                row = (new_folio if wid == n_wid else tgt_folio)["references"][rid]
                ex = c.one_space(q["excerpt"])
                c.require(len(ex) >= 6 and ex in c.one_space(row["text"]), "evidenceQuotes.excerpt 须逐字出自所引文献")

        if mounts:
            cand_ans, _ = runner.explore_readonly(
                prompt,
                DEEP_CHECK_LLM,
                read_mounts=mounts,
                tier="deep",
                max_tool_calls=16,
                cache_dir=eff_cache,
                validate=validate_check,
                salt=digest([n_wid, t_wid]),
                name=f"跨书呼应深核 · {n_wid} ↔ {t_wid}",
                backend=rt_overrides.get("backend"),
                model=rt_overrides.get("model"),
                effort=rt_overrides.get("effort"),
                packets=packets,
            )
        else:
            cand_ans, _ = runner.ask_json(
                prompt,
                DEEP_CHECK_LLM,
                tier="deep",
                cache_dir=eff_cache,
                validate=validate_check,
                salt=digest([n_wid, t_wid]),
                name=f"跨书呼应核对 · {n_wid} ↔ {t_wid}",
                backend=rt_overrides.get("backend"),
                model=rt_overrides.get("model"),
                effort=rt_overrides.get("effort"),
                packets=packets,
            )

        canon_new_refs = [n_map[r] for r in cand_ans["newRefs"]]
        canon_tgt_refs = [t_map[r] for r in cand_ans["targetRefs"]]
        canon_quotes = [
            {"ref": all_aliases[q["ref"]], "excerpt": q["excerpt"]}
            for q in cand_ans["evidenceQuotes"]
        ]

        # Independent --no-tools audit of the resonance candidate
        audit_evidence = []
        for tok in canon_new_refs + canon_tgt_refs:
            wid, rid = tok.split(":", 1)
            row = (new_folio if wid == n_wid else tgt_folio)["references"].get(rid)
            if row:
                audit_evidence.append(f"{tok} [{row['kind']}] {row['locator']}\n{row['text'][:600]}\n")

        audit_prompt = (
            "你是跨书呼应的独立终审者（不调用工具）。核对下方重读邀请的引用摘录是否真实见于原段、"
            "是否只根据现有材料提出实质对照而未夸大其词。核查通过给 verdict='pass'，否则给 verdict='dismiss'。\n\n"
            f"候选邀请：{c.encode(dict(cand_ans, newRefs=canon_new_refs, targetRefs=canon_tgt_refs, evidenceQuotes=canon_quotes))}\n\n"
            f"原文核对：\n{''.join(audit_evidence)}"
        )
        audit_ans, _ = runner.ask_json(
            audit_prompt,
            RESONANCE_AUDIT_LLM,
            tier="deep",
            cache_dir=eff_cache,
            validate=lambda a: c.require(bool(a["note"].strip()), "audit.note 不能为空"),
            salt=digest([n_wid, t_wid, "audit"]),
            name=f"跨书呼应终审 · {n_wid} ↔ {t_wid}",
            backend=rt_overrides.get("backend"),
            model=rt_overrides.get("model"),
            effort=rt_overrides.get("effort"),
            packets=packets,
        )

        accepted = cand_ans["decision"] == "invite" and audit_ans["verdict"] == "pass"
        checked_pairs.append(
            {
                "newWorkId": n_wid,
                "targetWorkId": t_wid,
                "decision": "invite" if accepted else "dismiss",
                "auditNote": audit_ans["note"],
            }
        )
        if accepted:
            new_title = new_folio.get("title", n_wid)
            tgt_title = tgt_folio.get("title", t_wid)
            entry = {
                "id": "ver-" + digest([n_wid, t_wid, cand_ans["title"]])[:12],
                "newWorkId": n_wid,
                "newWorkTitle": new_title,
                "targetWorkId": t_wid,
                "targetWorkTitle": tgt_title,
                "targetEditionId": tgt_ed["id"] if tgt_ed else "",
                "workId": t_wid,
                "workTitle": tgt_title,
                "sparkedBy": f"新书《{new_title}》经深读核证",
                "title": cand_ans["title"],
                "summary": cand_ans["summary"],
                "reason": cand_ans["reason"],
                "targetPart": cand_ans["targetPart"],
                "part": cand_ans["targetPart"],
                "refs": [*canon_new_refs, *canon_tgt_refs],
                "newRefs": canon_new_refs,
                "targetRefs": canon_tgt_refs,
                "evidenceQuotes": canon_quotes,
                "boundary": cand_ans["boundary"],
                "auditNote": audit_ans["note"],
                "status": "verified-invitation",
                "verifiedAt": _now_iso(),
            }
            by_pair[(n_wid, t_wid)] = entry
        else:
            by_pair.pop((n_wid, t_wid), None)

    verified_list = list(by_pair.values())
    palace_root.mkdir(parents=True, exist_ok=True)
    write_json(ver_path, {"schemaVersion": 1, "updatedAt": _now_iso(), "verifiedInvitations": verified_list})
    return {
        "verifiedInvitations": verified_list,
        "checkedPairs": checked_pairs,
        "suggestions": verified_list,
    }
