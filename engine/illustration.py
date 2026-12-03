"""Compile model-authored illustrations with a bounded, declarative SVG vocabulary."""

from html import escape
from itertools import combinations
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from .catalog import digest
from .generation import _object as obj, _array as arr, _STRING as S, _STRINGS as many

WIDTH, HEIGHT = 720, 400
I = {"type": "integer"}
BRUSHES = ("outline", "body", "solid", "wash", "rule", "dash", "arrow", "hatch")
TONES = ("ink", "teal", "rust", "gold", "grey")
COLOURS = {"ink": "#263f3d", "teal": "#17655c", "rust": "#a34932", "gold": "#89682a", "grey": "#68756b"}
ID = re.compile(r"[a-z][a-z0-9-]{0,26}\Z")
NUM = re.compile(r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,3})?\Z")
COMMANDS = {"M": "xy", "L": "xy", "Q": "xyxy", "C": "xyxyxy", "H": "x", "V": "y", "Z": ""}


def enum(values):
    return dict(type="string", enum=list(values))


SHAPE = obj(d=S, brush=enum(BRUSHES))
STROKE = obj(d=S, brush=enum(BRUSHES), tone=enum(TONES))
GLYPH = obj(id=S, shapes=arr(SHAPE))
OBJECT = obj(id=S, glyph=S, x=I, y=I, w=I, h=I, tone=enum(TONES))
PIN = obj(x=I, y=I, label=S)
FRAME = obj(step=I, caption=S, refs=many, objects=arr(OBJECT), strokes=arr(STROKE), pins=arr(PIN))
ART = obj(overview=S, glyphs=arr(GLYPH), frames=arr(FRAME))
CHANGES = ("pin", "object", "stroke", "caption", "removePin", "removeObject", "removeStroke")
EDIT = obj(step=I, kind=enum(CHANGES), item=I, x=I, y=I, w=I, h=I, text=S)
REVIEW = obj(note=S, edits=arr(EDIT))

ART_GUIDE = """为已审过的全书研读设计一幅随各步演变的书籍扉页图。读者应当看见解释怎样发生，能指认什么变了、什么始终存在。挑本书独有、能反复辨认的形象或空间关系。例如沿一条声音路径改变发声者的位置和距离，沿两层地图翻转物品流向，或用一个思想模型的不同边界解释相同观测。适合表达几何、位置、连线、层叠及显隐变化；切忌把各节文摘塞入方框、画成进度树，或给每步随意画一幅新画。可以使用作品中具体的形态为 glyph 局部参照；在 caption 准确说清图中的重构、假设、比喻与原文见证的边界，切勿冒充原图、测量或考古复原。overview 一句简短的全画描述供辅助阅读。
画布固定 720 × 400。避免所有内容聚在中央或角落，注意大形和留白的层次。glyphs 是在局部 100 × 100 坐标内由 1–8 条矢量路径组成的自定义轮廓、构件或形象，图内没有由你绘制的文字。每步 objects 用 id、glyph、x、y、w、h、tone 指定 glyph 的图上位置和尺寸。固定对象在前后帧务必保留同一 id、glyph，可移动、缩放、换色或暂时隐藏。strokes 是直接用画布坐标绘制的底层路径，用于地面、空间、相互关系、流动、分界等。objects 和 strokes 都可以多笔并用，侧重精确的线而非装饰。主题 tone 用 ink 深墨、teal 青铜绿、rust 赭红、gold 土黄、grey 灰。brush 用 outline 轮廓、body 浅填与线、solid 实填、wash 半透明、rule 实线、dash 虚线、arrow 线尾箭头、hatch 浅色线纹。描线视需要变化，允许笔数足够形成可辨识的画面。路径 d 只支持大写 M L Q C H V Z，命令与所有坐标均用单空格分隔，每个命令明确写出，不可省略后续的 L。仅在坐标尺范围内填非负数字，Z 后的新子路必须从 M 开始。
frames 必须与正文步数完全对应，step 从 1 开始。每帧用 caption 约 50–100 字说明本步最该看到的差别及限定，refs 只可选本步 refs 中的 1–4 个现成编号。pins 是 1–4 条图内编号标记，以 x,y 定位，用 label 指认一个细节或读图动作（10–45 字）。编号由系统画在图上。把 pins 放在靠近所述对象的空白处；两枚间距至少 36，离画布边各至少 18。优先使用关系的空间变化和真实可见差别作为视觉引导。"""

REVIEW_GUIDE = """你收到扉页连续各帧的实渲图、几何和已复核内容。按图逐步查看轮廓是否可辨，转折是否实质可见，编号是否遮蔽，空间关系有无冒充实测、错误因果或不可核的复原。联系本步的正文与依据。无问题给空 edits 与具体确认过的 note。有问题时先看能否谨慎限定或调几何，给出局部编辑。step 从 1 起，item 是该层原数组序号，从 1 起。pin 替换其坐标与 text（图注）。object 替换 x,y,w,h。stroke 用 text 替换安全路径 d，沿用画笔。caption 用 text 替换全图图注。removePin/removeObject/removeStroke 删除该层里一项。所有编辑均按原始序号，未使用的数值字段填 0，文字字段填空串。note 写实际看见的改进内容。"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(text, limit, field):
    require(isinstance(text, str) and 1 <= len(text.strip()) <= limit, f"{field}缺失或过长")


def check_path(d, width, height):
    require(len(d) <= 1500, "一条路径的向量过多")
    tokens = d.split()
    require(3 <= len(tokens) <= 280 and tokens[0] == "M", "路径从 M 坐标开始")
    i, open_subpath = 0, False
    drew = False
    while i < len(tokens):
        cmd = tokens[i]
        require(cmd in COMMANDS, "只允许绝对路径 M L Q C H V Z，每段需写明命令 " + cmd)
        require(cmd == "M" or open_subpath, "Z 后的新子路径应从 M 开始")
        open_subpath = cmd != "Z"
        axes = COMMANDS[cmd]
        require(i + len(axes) < len(tokens), "路径坐标缺失")
        for axis, token in zip(axes, tokens[i + 1 : i + 1 + len(axes)]):
            require(NUM.fullmatch(token), "路径数值应为非负且最多三位小数")
            require(float(token) <= (width if axis == "x" else height), "路径点超出画布或 glyph")
        drew |= cmd not in ("M", "Z")
        i += len(axes) + 1
    require(drew, "路径需要至少一笔")


def part_refs(part):
    refs = {ref for row in part.get("paragraphs", []) for ref in row.get("refs", [])}
    refs.update(item["ref"] for item in part.get("visual", {}).get("items", []) if item.get("ref"))
    if part.get("quotation", {}).get("ref"):
        refs.add(part["quotation"]["ref"])
    for source in part.get("graph", {}).get("sources", []):
        refs.update(source.get("refs", []))
    if part.get("readRefs"):
        refs &= set(part["readRefs"])
    return sorted(refs)


def check(art, content):
    from .composition import check_shape

    core = {k: v for k, v in art.items() if k != "review"}
    check_shape(core, ART)
    if "review" in art:
        check_shape(art["review"], obj(method=enum(("raster", "geometry")), note=S))
        label(art["review"]["note"], 470, "复核记录")
    require(len(json.dumps(core, ensure_ascii=False)) <= 48000, "扉页图过于复杂")
    label(art["overview"], 180, "全图描述")
    require(1 <= len(art["glyphs"]) <= 18, "图形种类需为 1–18 个")
    glyphs = set()
    for glyph in art["glyphs"]:
        require(ID.fullmatch(glyph["id"]) and glyph["id"] not in glyphs, "图形编号不合法或重复")
        glyphs.add(glyph["id"])
        require(1 <= len(glyph["shapes"]) <= 8, "每个图形需 1–8 笔")
        for stroke in glyph["shapes"]:
            check_path(stroke["d"], 100, 100)
    require(len(art["frames"]) == len(content["parts"]), "图帧数和研读步骤须相同")
    shared_ids = {}
    previous = None
    previous_ids = set()
    previous_paths = set()
    for step, (frame, part) in enumerate(zip(art["frames"], content["parts"]), 1):
        require(frame["step"] == step, "图帧依照正文顺序编号")
        label(frame["caption"], 230, "图注")
        refs = frame["refs"]
        require(
            1 <= len(refs) <= 4 and len(set(refs)) == len(refs) and set(refs) <= set(part_refs(part)),
            f"第 {step} 帧的依据必须取自本步研读正文、引句或图中材料",
        )
        require(1 <= len(frame["objects"]) <= 20 and len(frame["strokes"]) <= 28, "画幅对象或线条数超限")
        present = set()
        for mark in frame["objects"]:
            ident, glyph = mark["id"], mark["glyph"]
            require(ID.fullmatch(ident) and ident not in present and glyph in glyphs, "画中图形标号不合法或重复")
            require(shared_ids.get(ident, glyph) == glyph, "同一个对象 id 换用了不同 glyph")
            present.add(ident)
            shared_ids[ident] = glyph
            x, y, w, h = (mark[k] for k in ("x", "y", "w", "h"))
            require(
                x >= 8 and y >= 8 and w >= 10 and h >= 10 and x + w <= WIDTH - 8 and y + h <= HEIGHT - 8,
                f"第 {step} 帧图形 {ident} 超出画布或太小",
            )
        for stroke in frame["strokes"]:
            check_path(stroke["d"], WIDTH, HEIGHT)
        require(1 <= len(frame["pins"]) <= 4, "每帧需 1–4 个编号")
        for pin in frame["pins"]:
            label(pin["label"], 64, "编号图注")
            require(18 <= pin["x"] <= WIDTH - 18 and 18 <= pin["y"] <= HEIGHT - 18, "编号离边缘太近")
        for a, b in combinations(frame["pins"], 2):
            require((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2 >= 36**2, "编号图注之间应相距至少 36")
        visible = sorted(frame["objects"], key=lambda mark: mark["id"]), frame["strokes"]
        require(visible != previous, "相邻步骤在图中至少应有一处实质变化")
        paths = {tuple((s["d"], s["brush"], s["tone"])) for s in frame["strokes"]}
        if previous is not None:
            require(present & previous_ids or paths & previous_paths, "相邻步骤要共享至少一个可辨认的对象或边界")
        previous = visible
        previous_ids = present
        previous_paths = paths


def revise(draft, review):
    require(len(review["edits"]) <= 20, "扉页修订项超出 20 处")
    label(review["note"], 470, "复核记录")
    out = json.loads(json.dumps(draft))
    removals = set()
    for patch in review["edits"]:
        step, kind, i = patch["step"], patch["kind"], patch["item"]
        require(1 <= step <= len(out["frames"]), "校改的帧编号无效")
        frame = out["frames"][step - 1]
        if kind == "caption":
            frame["caption"] = patch["text"]
            continue
        field = kind.removeprefix("remove").lower() + "s"
        require(1 <= i <= len(frame[field]), "校改项目不在该层")
        if kind.startswith("remove"):
            removals.add((step, field, i))
        elif kind == "pin":
            frame[field][i - 1] = dict(x=patch["x"], y=patch["y"], label=patch["text"])
        elif kind == "object":
            frame[field][i - 1].update({k: patch[k] for k in ("x", "y", "w", "h")})
        else:
            frame[field][i - 1]["d"] = patch["text"]
    for step, field, i in sorted(removals, reverse=True):
        out["frames"][step - 1][field].pop(i - 1)
    return out


def _path(stroke, colour):
    brush = stroke["brush"]
    fill = colour if brush in ("body", "solid", "wash") else "url(#hatch)" if brush == "hatch" else "none"
    fill_opacity = {"body": "0.18", "wash": "0.10"}.get(brush, "1")
    line = "none" if brush in ("solid", "wash") else colour
    dash = ' stroke-dasharray="6 5"' if brush == "dash" else ""
    arrow = ' marker-end="url(#arrow)"' if brush == "arrow" else ""
    weight = "2" if brush in ("rule", "arrow") else "1.5"
    return (
        f'<path d="{escape(stroke["d"], quote=True)}" fill="{fill}" fill-opacity="{fill_opacity}" '
        f'stroke="{line}" stroke-width="{weight}" stroke-linejoin="round" stroke-linecap="round" '
        f'vector-effect="non-scaling-stroke"{dash}{arrow}/>'
    )


def _contact_sheet(art, filename):
    rows = (len(art["frames"]) + 1) // 2
    gap, top = 24, 46
    cell_height = HEIGHT + top + gap
    sheet_width = 2 * WIDTH + 3 * gap
    atlas = {glyph["id"]: glyph for glyph in art["glyphs"]}
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_width}" height="{rows * cell_height + gap}">']
    svg.append("""<defs>
      <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto" markerUnits="userSpaceOnUse" viewBox="0 0 8 8">
        <path d="M 0 0 L 8 4 L 0 8 Z" fill="#263f3d"/>
      </marker>
      <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse">
        <path d="M 0 6 L 6 0" fill="none" stroke="#68756b" opacity="0.45"/>
      </pattern>
    </defs><rect width="100%" height="100%" fill="#faf8f2"/>""")
    for index, frame in enumerate(art["frames"]):
        x, y = gap + (index % 2) * (WIDTH + gap), gap + (index // 2) * cell_height
        svg.append(
            f'<g transform="translate({x} {y})"><text x="0" y="30" fill="#263f3d" font-size="24">STEP {index + 1}</text>'
        )
        svg.append(
            f'<svg x="0" y="{top}" width="{WIDTH}" height="{HEIGHT}"><rect width="100%" height="100%" fill="#f3efe3" stroke="#c9c6b5"/>'
        )
        for stroke in frame["strokes"]:
            svg.append(_path(stroke, COLOURS[stroke["tone"]]))
        for mark in frame["objects"]:
            x, y, w, h = (mark[k] for k in ("x", "y", "w", "h"))
            colour = COLOURS[mark["tone"]]
            svg.append(f'<g transform="translate({x} {y}) scale({w / 100} {h / 100})">')
            svg.extend(_path(shape, colour) for shape in atlas[mark["glyph"]]["shapes"])
            svg.append("</g>")
        for i, pin in enumerate(frame["pins"], 1):
            x, y = pin["x"], pin["y"]
            svg.append(f'<circle cx="{x}" cy="{y}" r="13" fill="#faf8f2" stroke="#263f3d"/>')
            svg.append(
                f'<text x="{x}" y="{y + 5}" fill="#263f3d" font-size="15" font-family="sans-serif" font-weight="bold" text-anchor="middle">{i}</text>'
            )
        svg.append("</svg></g>")
    svg.append("</svg>")
    Path(filename).write_text("\n".join(svg), encoding="utf-8")


def _preview(run, draft):
    converter = shutil.which("rsvg-convert")
    if not converter:
        return None
    folder = run.cache / "illustrations"
    folder.mkdir(parents=True, exist_ok=True)
    durable = folder / (digest(draft) + ".png")
    if not durable.is_file():
        with TemporaryDirectory(prefix=".vector-", dir=folder) as tmp:
            work = Path(tmp)
            svg = work / "contact.svg"
            png = work / "contact.png"
            _contact_sheet(draft, svg)
            subprocess.run(
                [converter, "-w", "1400", "-o", str(png), str(svg)], check=True, capture_output=True, timeout=20
            )
            os.replace(png, durable)
    return durable


def _material(content, refs):
    keys = {key: f"A{i + 1}" for i, key in enumerate(refs)}
    compact = {k: content[k] for k in ("title", "question", "opening", "throughline", "returnTo")}
    compact["links"] = [
        dict(link, left=keys[link["left"]], right=keys[link["right"]]) for link in content.get("links", [])
    ]
    if content.get("experiment"):
        lab = content["experiment"]
        compact["hypothetical"] = dict(
            setup=lab["setup"], insight=lab["insight"], refs=[keys[r] for r in lab["refs"]]
        )
    compact["parts"] = []
    for i, part in enumerate(content["parts"], 1):
        part_row = {k: part[k] for k in ("title", "pivot", "design") if k in part}
        part_row.update(step=i, refs=[keys[r] for r in part_refs(part)])
        part_row["reading"] = [p["text"] for p in part.get("paragraphs", [])]
        if graph := part.get("graph"):
            part_row.update(limits=graph["boundary"], claims=graph["claims"],
                            premises=[dict(s, refs=[keys[r] for r in s["refs"]]) for s in graph["sources"]])
        part_row["visual"] = [
            dict(label=v["label"], detail=v["detail"], ref=keys.get(v["ref"], ""))
            for v in part.get("visual", {}).get("items", [])
        ]
        compact["parts"].append(part_row)
    return json.dumps(compact, ensure_ascii=False), {small: key for key, small in keys.items()}


def paint(run, content):
    refs = sorted({ref for part in content["parts"] for ref in part_refs(part)})
    data, keys = _material(content, refs)

    def unpack(draft):
        result = json.loads(json.dumps(draft))
        for row in result["frames"]:
            row["refs"] = [keys.get(ref, ref) for ref in row["refs"]]
        return result

    # Restate the hard boundaries before generation, including those across frames.
    limits = (
        "\n结合 links 中跨步对照的两端安排反复出现的形象，使人看出关系怎样改变。"
        "每帧仍只取本步依据。hypothetical 是辨别推理的假想，不得画成书中发生过的事。"
        "\n相邻每对画幅必须有一个 id 和 glyph 完全相同的可见对象或同一根描线。"
        "全图最多18种 glyph，每帧1–20个对象和0–28条描线。"
        "对象四边离画纸边缘至少8，宽高各至少10。"
        "图形、对象用小写英文字母开头的短编号。"
    )
    draft = run.ask("编创全篇扉页图", ART_GUIDE + limits, data, ART, lambda a: check(unpack(a), content))
    try:
        image = _preview(run, draft)
    except (OSError, subprocess.SubprocessError):
        image = None
    drawing = unpack(draft)
    if image is None:
        drawing["review"] = dict(
            method="geometry", note="已核对坐标、编号位置和档案依据。未生成可供模型复核的渲染图。"
        )
        return drawing
    packet = data + "\n画稿：\n" + json.dumps(draft, ensure_ascii=False)
    review = run.ask(
        "核对扉页实渲",
        REVIEW_GUIDE,
        packet,
        REVIEW,
        lambda a: check(unpack(revise(draft, a)), content),
        plates=[image],
    )
    drawing = unpack(revise(draft, review))
    drawing["review"] = dict(method="raster", note=review["note"])
    check(drawing, content)
    return drawing
