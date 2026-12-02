"""Replay source changes and unsafe proposals in isolation. No Codex calls or human responses."""

import json
import os
from copy import deepcopy
from pathlib import Path
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))
from engine.arguments import compile_topic
from engine.catalog import read_json, archive_dirs
from engine.releases import released
from engine.synthesis import prepare, propose, accept, verify_base, validate_current
from engine.material import select
from palace import record_source


def expects_failure(label, f):
    try:
        f()
    except (ValueError, KeyError) as exc:
        return {"case": label, "blocked": True, "why": str(exc)}
    raise AssertionError(label)


def run():
    now = time.perf_counter()
    checks = []
    case = BASE / "topics/taosi-setting"
    draft = read_json(case / "topic.json")
    workdir = next(
        p
        for p in (case / "proposals").iterdir()
        if read_json(p / "input.json")["packet"]["withdrawn"]
    )
    work = read_json(workdir / "input.json")
    original = read_json(workdir / "attempts/1.json")["answer"]

    def check(name, mutate):
        result = deepcopy(original)
        mutate(result)
        checks.append(
            expects_failure(
                name,
                lambda: compile_topic(draft, work, result, work["base"]["release"]),
            )
        )

    check(
        "引句不存在",
        lambda result: result["records"][0].update(
            excerpts=["No sentence like this is in the original."]
        ),
    )
    check(
        "把已撤回的数值写回练习",
        lambda result: result["claims"][0].update(recall="用 84.14 厘米作证。"),
    )
    check(
        "把已撤回的依据当成现行支持",
        lambda result: result["claims"][0]["basis"].append(
            {
                "ref": work["packet"]["withdrawn"][0],
                "role": "support",
                "reason": "仍沿用旧页",
            }
        ),
    )
    check(
        "自己支持自己",
        lambda result: result["claims"][0].update(
            requires=[{"id": result["claims"][0]["id"], "reason": "循环"}]
        ),
    )
    check(
        "改变熟悉的地标身份", lambda result: result["claims"][0].update(landmark="别名")
    )
    check(
        "无异议却标作有相反证据",
        lambda result: result["claims"][0].update(status="disputed"),
    )
    with tempfile.TemporaryDirectory() as temp:
        t = Path(temp)
        path = t / "topics" / case.name
        shutil.copytree(case, path)
        archives = t / "books"
        for name, src in archive_dirs().items():
            root = archives / name
            root.mkdir(parents=True)
            for file in ("checkpoint.json", "source.md"):
                shutil.copy2(src / file, root / file)
            shutil.copytree(
                src / "sections", root / "sections", ignore=shutil.ignore_patterns(".*")
            )
        os.environ.update(
            PALACE_TOPICS=str(t / "topics"), PALACE_READINGS=str(archives)
        )
        # A reviewed reading remains binding on the same source. A deliberate re-reading is visible.
        bells = t / "topics/held-bells"
        shutil.copytree(BASE / "topics/held-bells", bells)
        topic = read_json(bells / "topic.json")
        _, protected = prepare(bells, [], [], [], None)
        locked = protected["packet"]["approvedReadings"]
        assert len(locked) == 2
        faulty = read_json(
            BASE / "topics/held-bells/proposals/b40807540d7645/attempts/1.json"
        )["answer"]
        checks.append(
            expects_failure(
                "再次写强已校正的图题",
                lambda: compile_topic(topic, protected, faulty, released(bells).name),
            )
        )
        unbind = next(iter(locked))
        _, reopened = prepare(bells, [], [], [], None, [unbind])
        assert (
            unbind not in reopened["packet"]["approvedReadings"]
            and unbind in reopened["packet"]["impact"]["reopened"]
        )
        current = released(path).name
        proposed, receipt = prepare(path, [], [], [], None)
        section = draft["evidence"][0]["sections"][0]
        source = draft["sources"][0]["archive"]
        note = next((archives / source / "sections").glob(section + "*.md"))
        note.write_text(note.read_text() + "\n复核者在隔离副本追记一个条件。\n")
        checks.append(
            expects_failure("改笔记后旧建议过期", lambda: verify_base(path, receipt))
        )
        checks.append(
            expects_failure("旧判断的来源校验已过期", lambda: validate_current(draft))
        )
        _, fresh = prepare(path, [], [], [], None)
        impact = fresh["packet"]["impact"]
        modified = draft["evidence"][0]["id"]
        assert modified in impact["modified"] and set(impact["affected"]) == {
            p["id"] for p in draft["places"]
        }
        drop = [s["ref"] for s in draft["synthesis"]["selection"]]
        result = propose(
            path,
            SimpleNamespace(
                auto=None, prepare=False, pages=[], lines=[], withdraw=drop
            ),
        )
        retired = accept(path, result["proposal"], "隔离测试", "模拟撤回全部依据")
        assert (
            released(path).name == retired["release"] and retired["release"] != current
        )
        later = read_json(path / "topic.json")
        assert not later["evidence"] and all(
            p["reasoning"]["status"] == "insufficient" for p in later["places"]
        )
        assert [p["id"] for p in later["places"]] == [p["id"] for p in draft["places"]]
        assert (path / "releases" / current / "topic.json").exists()
    return {
        "rejections": checks,
        "modifiedSectionImpact": impact,
        "allWithdrawn": {
            "places": len(later["places"]),
            "activeEvidence": len(later["evidence"]),
            "previousAvailable": True,
        },
        "seconds": round(time.perf_counter() - now, 3),
    }


def discovery():
    results = []
    for name in ["dev.json", "cases/held.json"]:
        task = read_json(BASE / "bench/round2" / name)
        expected = {**task["initial"], **task["addition"]}
        q = {
            **task,
            "sources": [record_source(slug) for slug in expected],
            "places": [],
        }
        start = time.perf_counter()
        _, selected = select(q, [], [], [], auto=5)
        results.append(
            {
                "topic": task["id"],
                "selected": selected,
                "fixedPages": expected,
                "found": sum(
                    len(set(selected[k]) & set(v)) for k, v in expected.items()
                ),
                "denominator": sum(map(len, expected.values())),
                "seconds": round(time.perf_counter() - start, 3),
            }
        )
    return results


if __name__ == "__main__":
    print(
        json.dumps(
            dict(discovery=discovery(), checks=run()), indent=2, ensure_ascii=False
        )
    )
