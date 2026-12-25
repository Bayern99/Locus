"""Complete alternative readings shared by the authoring protocol and the offline reader."""

import re

from .catalog import HOME, read_json, safe_id
from .generation import _object as obj, _array as arr, _STRING as S, _STRINGS as many


def enum(*choices):
    return dict(type="string", enum=list(choices))


PARAGRAPH = obj(text=S, refs=many, voice=enum("source", "author", "editor"))
PANEL = obj(
    label=S,
    focus=S,
    detail=S,
    status=enum("source", "author", "editor", "hypothesis"),
    refs=many,
    asset=obj(kind=enum("none", "figure", "frame"), key=S),
)
POINT = obj(id=S, x={"type": "integer"}, y={"type": "integer"})
STAGE = obj(
    title=S,
    marks=arr(obj(id=S, label=S, tone=enum("material", "relation", "unknown"))),
    states=arr(
        obj(label=S, caption=S, frame=S, marks=arr(POINT), links=arr(obj(**{"from": S, "to": S, "label": S})))
    ),
)
MOVEMENT = obj(
    title=S,
    paragraphs=arr(PARAGRAPH),
    visual=obj(title=S, form=enum("comparison", "sequence", "layers"), panels=arr(PANEL), turn=S, stage=STAGE),
)
LENS = obj(
    id=S,
    title=S,
    question=S,
    relation=S,
    opening=S,
    movements=arr(MOVEMENT),
    returnTo=S,
    disagreement=S,
    open=S,
    directions=arr(obj(title=S, question=S, refs=many)),
)


def rows(lens):
    for movement in lens["movements"]:
        yield from movement["paragraphs"]
        yield from movement["visual"]["panels"]
    yield from lens["directions"]


def check(lens, refs, figures, art):
    from .composition import check_shape, require

    # Offline editors can omit an empty stage. The model's strict schema uses an empty object.
    movements = [
        dict(m, visual={"stage": {"title": "", "marks": [], "states": []}, **m["visual"]})
        for m in lens["movements"]
    ]
    check_shape(dict(lens, movements=movements), LENS)
    require(re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", lens["id"]), "异读标识格式有误")
    require(
        all(
            lens[k].strip()
            for k in ("title", "question", "relation", "opening", "returnTo", "disagreement", "open")
        )
        and 2 <= len(lens["movements"]) <= 8
        and lens["directions"],
        "异读缺全篇解释或待研究的问题",
    )
    frames = {str(x["step"]) for x in (art or {}).get("frames", [])}
    for m in movements:
        v = m["visual"]
        require(
            m["title"].strip()
            and m["paragraphs"]
            and 2 <= len(v["panels"]) <= 6
            and v["turn"].strip()
            and v["title"].strip(),
            "异读需有正文、图上对照及其意义",
        )
        check_stage(v["stage"], frames)
    for r in rows(lens):
        require(r["refs"] and set(r["refs"]) <= refs.keys(), "异读材料超出本次核对范围")
        require(all(v.strip() for v in r.values() if isinstance(v, str)), "异读缺少文字")
        if r.get("voice", r.get("status")) == "source":
            require(any(refs[k]["kind"] == "source" for k in r["refs"]), "原文观察须附原文")
        if "asset" in r:
            kind, key = r["asset"]["kind"], r["asset"]["key"]
            require(
                (kind == "figure" and key in figures)
                or (kind == "frame" and key in frames)
                or (kind == "none" and key == ""),
                "异读图版或画幅不在该版本内",
            )


def check_stage(stage, frames):
    from .composition import require

    if not stage["states"]:
        require(not stage["marks"] and not stage["title"], "缺少可对照的图示条件")
        return
    actors = {m["id"] for m in stage["marks"]}
    require(
        stage["title"].strip()
        and 2 <= len(actors) == len(stage["marks"]) <= 6
        and 2 <= len(stage["states"]) <= 4,
        "图示需有稳定的对象及不同观察条件",
    )
    require(
        all(re.fullmatch(r"[a-z][a-z0-9-]{0,31}", m["id"]) and m["label"].strip() for m in stage["marks"]),
        "图示对象编号或名称无效",
    )
    seen, layouts = set(), set()
    for state in stage["states"]:
        visible = {m["id"] for m in state["marks"]}
        require(
            state["label"].strip() and state["caption"].strip() and state["frame"] in frames | {""},
            "条件、图注或画幅无效",
        )
        require(
            visible
            and visible <= actors
            and len(visible) == len(state["marks"])
            and all(12 <= m["x"] <= 88 and 12 <= m["y"] <= 88 for m in state["marks"]),
            "对象超出画幅或重复",
        )
        require(
            all(e["from"] in visible and e["to"] in visible and e["from"] != e["to"] for e in state["links"]),
            "图示关系端点必须可见且不同",
        )
        seen.update(visible)
        layouts.add(
            (
                state["frame"],
                tuple(sorted((m["id"], m["x"], m["y"]) for m in state["marks"])),
                tuple(sorted((e["from"], e["to"], e["label"]) for e in state["links"])),
            )
        )
    require(seen == actors and len(layouts) > 1, "图上切换须有实质差别")


def available(f, row):
    if not row or row["content"]["fingerprint"] != f["fingerprint"]:
        return []
    result = list(row["content"].get("lenses", []))
    for lens in result:
        check(lens, f["references"], f["figures"], row["content"].get("art"))
    path = HOME / "atlas" / "lenses" / (safe_id(f["id"]) + ".json")
    if path.is_file():
        attached = read_json(path)
        if attached.get("fingerprint") == f["fingerprint"]:
            seen = {r.get("id") for r in result}
            extra = [x for x in attached.get("lenses", []) if x.get("id") not in seen]
            if attached.get("edition") == row["id"]:
                art = row["content"].get("art")
                for lens in extra:
                    check(lens, f["references"], f["figures"], art)
                result += extra
            elif row["content"].get("schemaVersion", 1) >= 2:
                from . import composition

                base_row = None
                try:
                    base_row = composition.open_edition(f["id"], attached.get("edition", ""))
                except (ValueError, OSError):
                    base_row = None
                art = (base_row or {}).get("content", {}).get("art") if base_row else row["content"].get("art")
                for lens in extra:
                    check(lens, f["references"], f["figures"], art)
                result += extra
    return result
