"""Project reviewed reasoning onto stable claims, verifiable anchors and meaning-specific views."""

import re
from collections import Counter
from copy import deepcopy
from datetime import date

from .catalog import digest, safe_id
from .material import normalize


def unique(rows, key):
    result = {}
    for row in rows:
        ident = safe_id(row[key])
        if ident in result:
            raise ValueError("重复标识 " + ident)
        result[ident] = row
    return result


def required(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("有未填的推理、引句或理由")
    return text.strip()


def projection(status, basis, requires):
    if status == "insufficient":
        return "gap"
    if status == "disputed" or any(e["role"] == "challenge" for e in basis):
        return "conflict"
    if requires:
        return "chain"
    return "joint" if len(basis) > 1 else "single"


def dependency_sets(places):
    """Only a declared, earlier prerequisite contributes evidence transitively."""
    mapping = {}
    for p in places:
        refs = set(p["evidence"])
        for edge in p.get("reasoning", {}).get("requires", []):
            parent = edge["id"]
            if parent not in mapping:
                raise ValueError(f"{p['id']} 的前提 {parent} 缺失、成环或位置顺序不当")
            refs.update(mapping[parent])
        mapping[p["id"]] = refs
    return mapping


def anchors(unit, record, generated=False):
    excerpts = record["excerpts"]
    if (
        not isinstance(excerpts, list)
        or not excerpts
        or (generated and len(excerpts) > 3)
    ):
        raise ValueError(f"{unit['ref']} 需要 1–3 条可核引句")
    offsets = []
    for raw in excerpts:
        quote = normalize(required(raw))
        txt = unit["text"]
        if not min(8, len(txt)) <= len(quote) <= 320 or quote not in txt:
            raise ValueError(f"{unit['ref']} 找不到完整、足够具体的原句 {quote[:80]!r}")
        # A repeated caption or phrase must be disambiguated by a longer quotation.
        if txt.count(quote) != 1:
            raise ValueError(f"{unit['ref']} 引句多次出现，请增加定位上下文")
        start = txt.index(quote)
        offsets.append([start, start + len(quote)])
    return offsets


def identifiers(text):
    return {
        re.sub(r"\s+", "", x).upper()
        for x in re.findall(r"(?<![a-zA-Z])[A-Za-z]\s*\d{3,}(?!\d)", text)
    }


def numerals(s):
    return set(re.findall(r"\d+\.\d+", normalize(s))) | identifiers(normalize(s))


def guard_numbers(text, raw, where):
    # Decimal values and specimen IDs are common places for stale details to survive a withdrawal.
    extra = numerals(text) - numerals(raw)
    if extra:
        raise ValueError(f"{where} 出现当前所引材料之外的编号或小数 {sorted(extra)}")


def check_relations(places, evidence):
    deps = dependency_sets(places)
    previous = {}
    for p in places:
        r = p["reasoning"]
        required(r["conclusion"])
        basis = unique(r["basis"], "ref")
        prereqs = unique(r["requires"], "id")
        if list(basis) != p["evidence"] or (set(basis) - evidence.keys()):
            raise ValueError(f"{p['id']} 的作用关系与依据不一致")
        for edge in [*basis.values(), *prereqs.values()]:
            required(edge["reason"])
        roles = {x["role"] for x in basis.values()}
        status = r["status"]
        if roles - {"support", "limit", "challenge", "context"} or status not in {
            "supported",
            "conditional",
            "disputed",
            "insufficient",
        }:
            raise ValueError("不认识的证据作用或判断强度")
        if status != "insufficient" and "support" not in roles:
            raise ValueError(f"{p['id']} 缺少直接支持")
        if status == "supported" and (
            "challenge" in roles or any(previous[k] != "supported" for k in prereqs)
        ):
            raise ValueError(f"{p['id']} 将受挑战或前提未定的判断写成直接成立")
        if status == "disputed" and "challenge" not in roles:
            raise ValueError(f"{p['id']} 缺少分歧的另一方")
        if r["view"] != projection(status, list(basis.values()), prereqs):
            raise ValueError(f"{p['id']} 视图与论证结构不符")
        previous[p["id"]] = status
    if set(evidence) != set().union(*deps.values()):
        raise ValueError("有记录未进入论证，请注明未采用原因或补写关系")
    return deps


def records_to_evidence(units, records, proof):
    common = Counter(
        token for unit in units.values() for token in identifiers(unit["text"])
    )
    result = {}
    for ref, rec in records.items():
        u = units[ref]
        offsets = anchors(u, rec, generated=True)
        shared = []
        for token in rec["shared"]:
            if normalize(required(token)).casefold() not in u["text"].casefold():
                raise ValueError(f"{ref} 的同源线索缺少原文 {token}")
            shared.append(token)
        shared.extend(k for k in sorted(identifiers(u["text"])) if common[k] > 1)
        observation = required(rec["observation"])
        guard_numbers(observation, u["text"], ref)
        result[ref] = {
            "id": ref,
            "source": u["source"],
            "locator": u["locator"],
            "pages": [u["page"]] if u["page"] else [],
            "printed": "",
            "sections": [a[0] for a in proof[ref]["sections"]],
            "kind": required(rec["kind"]),
            "observation": observation,
            "check": "原句在此版提取文本中有唯一位置。解释强度与原图的核对范围见发布说明。",
            "dependsOn": [],
            "shared": list(dict.fromkeys(shared)),
            "excerpts": [u["text"][a:b] for a, b in offsets],
            "offsets": offsets,
        }
    return result


def compile_topic(draft, work, answer, previous_release):
    packet = work["packet"]
    units = unique(packet["units"], "ref")
    records = unique(answer["records"], "ref")
    unused = unique(answer["unused"], "ref")
    if records.keys() & unused.keys() or records.keys() | unused.keys() != units.keys():
        raise ValueError("每份现行材料须恰好进入论证或列明未采用理由")
    for item in unused.values():
        required(item["why"])
    evidence = records_to_evidence(units, records, work["proof"])
    for ref, text in packet.get("approvedReadings", {}).items():
        if ref not in evidence or evidence[ref]["observation"] != text:
            raise ValueError(
                f"{ref} 覆盖了原页已核改的读法。若要改读，请 propose --reopen {ref} 并核对原件。"
            )
    claims = unique(answer["claims"], "id")
    old = unique(draft["places"], "id")
    if not claims or list(claims)[: len(old)] != list(old):
        raise ValueError("请按原顺序保留所有判断入口，失去支持时说明证据缺口")
    places = []
    for pid, c in claims.items():
        if pid in old and old[pid]["landmark"] != c["landmark"]:
            raise ValueError(f"{pid} 熟悉的地标名发生了变化")
        r = {k: c[k] for k in ("conclusion", "status", "basis", "requires")}
        r["view"] = projection(r["status"], r["basis"], r["requires"])
        p = {
            k: c[k]
            for k in (
                "id",
                "landmark",
                "title",
                "question",
                "explanation",
                "conditions",
                "alternative",
                "update",
                "prediction",
                "recall",
            )
        }
        p.update(evidence=[e["ref"] for e in r["basis"]], reasoning=r)
        places.append(p)
    annotate_values(places, evidence, units, draft["sources"])
    deps = check_relations(places, evidence)
    prior_deps = dependency_sets(list(old.values()))
    previous = draft.get("synthesis", {})
    prior_evidence = unique(draft["evidence"], "id")
    orphaned = set()
    for ref, e in prior_evidence.items():
        if ref not in work["proof"] or previous["proof"][ref] != work["proof"][ref]:
            orphaned.update(
                numerals(" ".join([e["observation"], *e.get("excerpts", [])]))
            )
    orphaned.difference_update(numerals(" ".join(u["text"] for u in units.values())))
    orphaned.difference_update(identifiers(draft["question"]))
    affected, notes = [], []
    for p in places:
        pid = p["id"]
        r = p["reasoning"]
        why = required(claims[pid]["why"])
        framing = " ".join(
            [
                p["prediction"],
                p["question"],
                p["recall"],
                p["alternative"],
                p["update"],
                *p["conditions"],
                *[link["reason"] for link in r["requires"]],
            ]
        )
        stale = numerals(framing) & orphaned
        if stale:
            raise ValueError(
                f"{pid} 的练习、条件或竞争解释仍依赖已撤下的编号或小数 {sorted(stale)}"
            )
        corpus = " ".join(units[k]["text"] for k in deps[pid])
        guard_numbers(" ".join([r["conclusion"], *p["explanation"]]), corpus, pid)
        for b in r["basis"]:
            # A comparison may legitimately mention another basis value.
            guard_numbers(b["reason"], corpus, pid)
        if pid in old:
            before = old[pid]["reasoning"]
            was = prior_deps[pid]
            now = deps[pid]
            edited = sorted(
                k
                for k in (was & now)
                if previous["proof"][k] != work["proof"][k]
                or prior_evidence[k] != evidence[k]
            )
            prior_place = deepcopy(old[pid])
            prior_place["reasoning"].pop("delta", None)
            parent_changed = any(x["id"] in affected for x in r["requires"])
            if not edited and prior_place == p and not parent_changed:
                p["reasoning"] = deepcopy(before)
                continue
            r["delta"] = {
                "previous": before["conclusion"],
                "previousStatus": before["status"],
                "why": why,
                "previousRelease": previous_release,
                "previousView": before["view"],
                "added": sorted(now - was),
                "removed": sorted(was - now),
                "changed": edited,
            }
        affected.append(pid)
        notes.append(p["landmark"] + " · " + why)
    candidate = deepcopy(draft)
    ident = str(len(draft["changes"]) + 1)
    candidate.update(
        places=places,
        evidence=list(evidence.values()),
        revision=ident,
        synthesis={
            "selection": work["selection"],
            "proof": work["proof"],
            "unused": list(unused.values()),
            "withdrawn": packet["withdrawn"],
            "inputDigest": digest(packet),
        },
    )
    candidate["changes"].append(
        {
            "date": date.today().isoformat(),
            "summary": "\n".join(notes) or "核查新增材料，原判断仍成立。",
            "affected": affected,
        }
    )
    return candidate


def annotate_values(places, evidence, units, sources):
    """Link distinct decimal values in a judgment to unambiguous original occurrences.

    Recording two values need not imply that they measure the same object. The claim
    and its qualifiers establish that relation. The comparison only aligns readings.
    """
    names = {s["id"]: s["creator"] for s in sources}
    for place in places:
        values = list(
            dict.fromkeys(re.findall(r"\d+\.\d+", place["reasoning"]["conclusion"]))
        )
        if len(values) < 2:
            continue
        hits = []
        for value in values:
            pattern = r"(?<![\d.])" + re.escape(value) + r"(?!\d)"
            found = [
                (ref, m)
                for ref in place["evidence"]
                for m in re.finditer(pattern, units[ref]["text"])
            ]
            if len(found) == 1:
                ref, m = found[0]
                hits.append((value, ref, m))
        if len({units[ref]["source"] for _, ref, _ in hits}) < 2:
            continue
        rows = []
        for value, ref, m in hits:
            txt = units[ref]["text"]
            # Extend to nearby word boundaries. Keep offset coordinates in the normalized text.
            start = max(0, m.start() - 58)
            end = min(len(txt), m.end() + 44)
            prior = txt.rfind(" ", max(0, start - 18), start)
            after = txt.find(" ", end, end + 18)
            if prior >= 0:
                start = prior + 1
            if after >= 0:
                end = after
            sample = txt[start:end].strip()
            start = txt.index(sample)
            end = start + len(sample)
            e = evidence[ref]
            if not any(lo <= m.start() and m.end() <= hi for lo, hi in e["offsets"]):
                e["offsets"].append([start, end])
                e["excerpts"].append(sample)
            rows.append([value, names[e["source"]] + " · " + e["locator"], sample])
        place["comparison"] = {
            "caption": "逐项对照判断中的数值",
            "headers": ["原数值", "出处", "原文片段"],
            "rows": rows,
        }
