"""Reject misleading reconstructions; check reachable sections and count actual quotations."""
from copy import deepcopy
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import atlas, diagrams, reasons as r


def check(work):
    current = atlas.load(work)
    row = dict(id=work, release=current["release"])
    w, a, units = r.edition(row)
    body = [s for s in units.values() if s["id"].startswith("ch")]
    all_pages = {p for s in body for p in s["pages"]}
    index = diagrams.index_for(a, units, all_pages)
    represented = {v["p"] for v in index.values()}
    for s in body:
        diagrams.inputs(dict(section=s["id"]), units)
        assert represented.intersection(s["pages"]), s["id"]
    prior = set(current["pages"])
    examples = {}
    if work == "memory":
        for example in diagrams.listing(row)["examples"]:
            prior.update(example["cited"])
    for entry in r.listing(row)["examples"]:
        key = entry["id"]
        raw = r.read_json(r.EXAMPLES / (key+".json"))
        data = r.inspect(row,raw)
        ans = data["answer"]
        keys = {k for part in ("sources","claims","challenges") for n in ans[part] for k in n["refs"]}
        keys.update(line[side]["ref"] for line in data["phrases"]["rows"]
                    for side in "ab" if line[side]["ref"])
        refs = [data["refs"][k] for k in keys]
        used = {ref["p"] for ref in refs}
        examples[key] = dict(version=data["version"], selection=len(data["selection"]["pages"]),
                             quotes=len(keys), pages=sorted(used), newPages=sorted(used-prior),
                             chapters=sorted({v["section"].split("-")[0] for v in refs}))
        if raw.get("parent"):
            assert r.parent_record(dict(row,parent=raw["parent"]))["detail"] == raw["parent"]["detail"]
    return dict(work=work, sections=len(body), chapters=len({s["id"][:4] for s in body}),
                textPages=len(represented), examples=examples)


def reject():
    subject = r.read_json(r.EXAMPLES/"oracle.json")
    row = dict(id="memory",release=subject["release"])
    checks = {
        "版次变化":lambda b,a:b.update(release="old"),
        "跨书":lambda b,a:b.update(work="music"),
        "取材指纹变化":lambda b,a:b.update(stamp="other"),
        "依据异页":lambda b,a:a["sources"][0].update(refs=["999.1"]),
        "器号错用":lambda b,a:a["sources"][0].update(detail="这里是 M9999 墓。"),
        "冒称作者":lambda b,a:a["claims"][0].update(kind="作者解释",refs=[]),
        "推理循环":lambda b,a:a["rules"][0]["from"].append(a["root"]),
        "未知前提":lambda b,a:a["rules"][0]["from"].append("absent"),
        "孤立材料":lambda b,a:a["sources"].append(dict(a["sources"][0],id="orphan")),
        "错把材料当推法":lambda b,a:a["challenges"][0].update(target=a["sources"][0]["id"]),
        "失去判断质疑":lambda b,a:a.update(challenges=[c for c in a["challenges"] if c["id"]!="genre"]),
        "布局离界":lambda b,a:a["sources"][0].update(x=-1),
        "对读错引":lambda b,a:b["phrases"]["rows"][0]["a"].update(quote="altered witness"),
        "思想实验错配":lambda b,a:b["contrast"].update(target="other"),
    }
    for name,change in checks.items():
        b=deepcopy(subject)
        change(b,b["answer"])
        try:
            r.inspect(row,b)
        except ValueError:
            continue
        raise AssertionError("accepted " + name)
    return list(checks)


if __name__ == "__main__":
    print(json.dumps(dict(works=[check("memory"),check("music")],rejected=reject()),ensure_ascii=False,indent=2))
