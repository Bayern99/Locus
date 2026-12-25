"""Compile preview HTML for landscapes/exhibits, capture Chrome screenshots, and run visual self-audit."""

from base64 import b64encode
from copy import deepcopy
from html import escape
import json
import mimetypes
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import config
from .generation import _array as arr, _object as obj, _STRING as S
from .visual_conception import (
    DEFAULT_PALETTE,
    EXHIBIT_KINDS,
    LIGHTWEIGHT_EXHIBIT_KINDS,
    PALETTE_KEYS,
    _allowed_set,
    _call_run,
    _check_sandbox_safety_and_limits,
    _encode,
    _normalize_landscape,
    check_conception,
    check_exhibit,
    check_palette,
    check_shape,
    check_typography,
    editorial_advisories,
    require,
)


def _enum(*values):
    return {"type": "string", "enum": list(values)}


_INT = {"type": "integer"}
SAFE_FILE_RE = re.compile(r"[^A-Za-z0-9._-]+")

AUDIT_CHECKS = obj(
    focalClarity=S,
    overlapClipping=S,
    whitespaceRhythm=S,
    stateTransition=S,
    epistemicBoundary=S,
)
AUDIT_REPAIR = obj(
    target=_enum("landscape", "exhibit"),
    partIndex=_INT,
    reason=S,
    patchJson=S,
)
AUDIT_SCHEMA = obj(
    verdict=_enum("pass", "revise"),
    note=S,
    checks=AUDIT_CHECKS,
    repairs=arr(AUDIT_REPAIR),
)

AUDIT_GUIDE = """你正在审查一部作品或跨作品专题视觉系统的实际 Chrome 渲染截图（含桌面 1440×1040 默认态、切换状态及窄屏 390×844 预览）。
必须逐张看图，严格检查以下 5 项视觉、内嵌尺度与认识论质量：
1. focalClarity（无图例一眼可辨的焦点）：不依赖大段文字或图例时，能否立刻看清中心张力、主次结构与空间重心？（去中心化或并列对比主题允许各组等重，不必强行把某一卡片改为通栏大块。）
2. overlapClipping（遮蔽、溢出与防呆）：是否存在文字重叠、卡片碰撞、横向溢出、100vh 塌缩、内嵌定高滚动箱、过小字号（< 12px）、未解析模板标记（如 {{...}} / 【...】）或前背景对比度不足的问题？注意：多条目的长展台自然向下滚动延续不算页面裁切，无需因此删减材料；窄屏 390×844 下应保持单行可滚控制条与清晰纵向相邻次序。
3. whitespaceRhythm（留白、去外壳与节奏）：检查页眉、舞台与边界注记内部的呼吸感与留白平衡；留意前台是否残留施工说明、冗长外壳或与正文重复的话术（非阻断项写入 note 供编辑复读，不必强加装饰卡片）。重要：底部“材料与推演边界”页脚（footer）下方因固定 1440×1040 截图窗口高度而留出的空白纸面属于正常视口余量，绝不算作空洞死区，也不得据此要求“填满窗口”或修改列数！
4. stateTransition（状态切换实质变化）：从 state 0 切换到 state 1（或不同视角/语境）时，画面结构、位置、显隐或连线是否发生直观可见且有意义的差异？
5. epistemicBoundary（边界清晰）：示意图、构想实验或 AI 示意插图与一手原文/原图版的界限（epistemicNote 与层位标识）是否清晰可辨、绝不冒充实测或原证？

若 5 项均无实质重叠、无横向裁切或未解析占位符、状态切换可见且边界清楚，请直接给 verdict="pass"、repairs=[]，在 checks 各字段与 note 写出实际观察到的图面判断。
仅当存在真正的内容碰撞、遗漏或边界越界时才给 verdict="revise"，并在 repairs 中给出精确数据修补：
- target="landscape" 时 partIndex=0，patchJson 仅可更新既定顶层字段（nodes、edges、title、subtitle、centralTension、tracks、strata、voidSpans、sandbox、palette、typography、placement、afterPart）。其中 tracks 每项严格为 {"id","label","tone","events"}（不可改用 nodeIds/columns/title）。
- target="exhibit" 时 partIndex 为 1 起算的步骤号，patchJson 仅可更新既定顶层字段（title、instruction、prompt、epistemicNote、data、sandbox）。
- 严格遵守各幕 dataKeys 与 dataShape 给定的既有键名和数组/对象类型：例如 spatial_constellation 的 data.views 严格为数组 [{"label","result","groups","links"}]，negative_space_plate 的 data 只允许 lines 与 states。绝不可把数组改成对象，也绝不可发明 columns、focus、nodeIds、glossary 等任何未定义字段或 CSS 排版键！
绝不能编造或引入输入之外的新 R/F 依据编号。"""


def _safe_json_for_script(value):
    text = json.dumps(value, ensure_ascii=False)
    return text.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _merge_palette(palette):
    out = dict(DEFAULT_PALETTE)
    if isinstance(palette, dict):
        for key in PALETTE_KEYS:
            if isinstance(palette.get(key), str) and palette[key].strip():
                out[key] = palette[key].strip()
    return out


def _tone_color(tone, palette):
    return {
        "primary": palette["ink"],
        "counter": palette["counter"],
        "tension": palette["accent"],
        "boundary": palette["inkMuted"],
        "origin": palette["accent"],
        "material": palette["ink"],
        "relation": palette["counter"],
        "unknown": palette["inkMuted"],
    }.get(tone, palette["ink"])


def _file_to_data_uri(path):
    p = Path(path)
    if not p.is_file():
        return ""
    mime, _ = mimetypes.guess_type(p.name)
    if not mime:
        mime = "image/png"
    encoded = b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _resolve_figure(fig_id, figures_data_uris):
    """Normalize figure entry into {id, src, box, caption} with data URI when available."""
    if not fig_id:
        return None
    mapping = figures_data_uris or {}
    entry = mapping.get(fig_id)
    if entry is None:
        return {"id": fig_id, "src": "", "box": None, "caption": fig_id}
    if isinstance(entry, Path):
        return {"id": fig_id, "src": _file_to_data_uri(entry), "box": None, "caption": fig_id}
    if isinstance(entry, str):
        src = entry if entry.startswith("data:") else _file_to_data_uri(entry)
        return {"id": fig_id, "src": src, "box": None, "caption": fig_id}
    if isinstance(entry, dict):
        src = entry.get("dataUri") or ""
        if not src and entry.get("path"):
            src = _file_to_data_uri(entry["path"])
        if not src and isinstance(entry.get("url"), str) and entry["url"].startswith("data:"):
            src = entry["url"]
        box = entry.get("box")
        valid_box = (
            isinstance(box, (list, tuple))
            and len(box) == 4
            and all(isinstance(v, (int, float)) for v in box)
            and box[2] > 0
            and box[3] > 0
        )
        return {
            "id": fig_id,
            "src": src,
            "box": list(box) if valid_box else None,
            "caption": entry.get("caption") or entry.get("text") or fig_id,
        }
    return {"id": fig_id, "src": "", "box": None, "caption": fig_id}


def _render_figure_box(fig_id, figures_data_uris, *, overlay_html="", height_px=340):
    fig = _resolve_figure(fig_id, figures_data_uris)
    if not fig or not fig["src"]:
        return (
            f'<div class="plate-frame plate-placeholder" style="min-height:{height_px}px">'
            f'<div class="plate-meta">图版 {escape(fig_id or "")}</div>'
            f'<div class="plate-caption">{escape(fig["caption"] if fig else "示意框位")}</div>'
            f"{overlay_html}</div>"
        )
    box = fig["box"]
    if box:
        x, y, w, h = box
        img_style = f"width:{100.0 / w:.3f}%;height:{100.0 / h:.3f}%;left:{-100.0 * x / w:.3f}%;top:{-100.0 * y / h:.3f}%;position:absolute;max-width:none;"
        inner = f'<img src="{escape(fig["src"], quote=True)}" alt="{escape(fig["caption"], quote=True)}" style="{img_style}"/>'
    else:
        inner = f'<img src="{escape(fig["src"], quote=True)}" alt="{escape(fig["caption"], quote=True)}" style="width:100%;height:100%;object-fit:contain;display:block;"/>'
    return (
        f'<div class="plate-frame" style="height:{height_px}px">'
        f'<div class="plate-crop">{inner}{overlay_html}</div>'
        f"</div>"
    )


def _sandbox_srcdoc(sandbox, palette, figures_data_uris, state_index):
    _check_sandbox_safety_and_limits(sandbox)
    states = sandbox.get("states") or []
    idx = max(0, min(int(state_index), len(states) - 1)) if states else 0
    active_state = states[idx] if states else {"id": "default", "label": "默认", "caption": ""}
    fig_payload = {}
    for fid in sandbox.get("bindings", {}).get("figures", []):
        resolved = _resolve_figure(fid, figures_data_uris)
        if resolved:
            fig_payload[fid] = resolved
    init_payload = {
        "stateIndex": idx,
        "state": active_state,
        "states": states,
        "palette": palette,
        "bindings": sandbox.get("bindings", {"refs": [], "figures": []}),
        "figures": fig_payload,
    }
    csp = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:;"
    bridge_script = (
        "window.__LOCUS_INIT__ = " + _safe_json_for_script(init_payload) + ";"
        "window.locusBridge = {"
        "  inspectRef: function(refId){ window.dispatchEvent(new CustomEvent('locus:inspectRef', {detail:{ref:refId}})); },"
        "  openFigure: function(figId){ window.dispatchEvent(new CustomEvent('locus:openFigure', {detail:{figure:figId}})); },"
        "  askFromHere: function(refId, excerpt){ window.dispatchEvent(new CustomEvent('locus:askFromHere', {detail:{ref:refId, excerpt:excerpt}})); },"
        "  stateChange: function(i){ window.dispatchEvent(new CustomEvent('locus:stateChange', {detail:{stateIndex:i}})); },"
        "  resize: function(h){ window.dispatchEvent(new CustomEvent('locus:resize', {detail:{height:h}})); }"
        "};"
    )
    palette_css = (
        ":root{"
        f"--locus-paper:{palette['paper']};--locus-paper-alt:{palette['paperAlt']};"
        f"--locus-surface:{palette['paperAlt']};"
        f"--locus-border:{palette['voidTone']};--locus-border-subtle:{palette['voidTone']};"
        f"--locus-ink:{palette['ink']};--locus-ink-muted:{palette['inkMuted']};"
        f"--locus-accent:{palette['accent']};--locus-counter:{palette['counter']};"
        f"--locus-void:{palette['voidTone']};"
        f"--locus-ep-source:{palette['counter']};--locus-ep-note:{palette['inkMuted']};"
        f"--locus-ep-author:{palette['ink']};--locus-ep-editor:{palette['accent']};"
        f"--locus-ep-reader:{palette['counter']};--locus-ep-hypothesis:{palette['inkMuted']};"
        "}"
        "*{box-sizing:border-box;min-width:0;}body{margin:0;padding:12px 0;background:transparent;color:var(--locus-ink);"
        'font-family:"PingFang SC","Noto Sans SC",system-ui,sans-serif;font-size:14px;line-height:1.55;}'
    )
    return (
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
        f"<meta http-equiv='Content-Security-Policy' content=\"{escape(csp, quote=True)}\">"
        f"<style>{palette_css}\n{sandbox.get('css', '')}</style>"
        f"</head><body>{sandbox.get('html', '')}"
        f"<script>{bridge_script}</script>"
        f"<script>{sandbox.get('js', '')}</script>"
        "</body></html>"
    )


def _render_sandbox_host(sandbox, palette, figures_data_uris, state_index):
    states = sandbox.get("states") or []
    idx = max(0, min(int(state_index), len(states) - 1)) if states else 0
    active_state = states[idx] if states else {"id": "default", "label": "默认", "caption": ""}
    srcdoc = _sandbox_srcdoc(sandbox, palette, figures_data_uris, idx)
    init_msg = {
        "type": "locus:init",
        "source": "locus-bridge",
        "stateIndex": idx,
        "state": active_state,
        "states": states,
        "palette": palette,
    }
    state_msg = {
        "type": "locus:stateChange",
        "source": "locus-bridge",
        "stateIndex": idx,
        "state": active_state,
    }
    pills = "".join(
        f'<span class="state-pill {"active" if i == idx else ""}">{escape(st["label"])}</span>'
        for i, st in enumerate(states)
    )
    return (
        f'<div class="state-strip">{pills}'
        f'<span class="state-caption">{escape(active_state.get("caption", ""))}</span></div>'
        f'<iframe id="locus-sandbox" class="sandbox-frame" sandbox="allow-scripts" '
        f'srcdoc="{escape(srcdoc, quote=True)}"></iframe>'
        "<script>"
        "(function(){"
        "var f=document.getElementById('locus-sandbox');"
        "if(!f)return;"
        "var initMsg=" + _safe_json_for_script(init_msg) + ";"
        "var stateMsg=" + _safe_json_for_script(state_msg) + ";"
        "f.addEventListener('load',function(){"
        "try{f.contentWindow.postMessage(initMsg,'*');f.contentWindow.postMessage(stateMsg,'*');}catch(e){}"
        "});"
        "})();"
        "</script>"
    )


def _wrap_svg_lines(text, width=16, max_lines=2):
    raw = " ".join(str(text or "").split())
    if not raw:
        return []
    lines = []
    pos = 0
    while pos < len(raw) and len(lines) < max_lines:
        if len(raw) - pos <= width:
            lines.append(raw[pos:])
            pos = len(raw)
        elif len(lines) == max_lines - 1:
            lines.append(raw[pos : pos + max(1, width - 1)] + "…")
            pos = len(raw)
        else:
            lines.append(raw[pos : pos + width])
            pos += width
    return lines


def _render_constellation_svg(nodes, edges, palette, *, width=1160, height=520, transparent_bg=False):
    by_id = {n["id"]: n for n in nodes}
    bg_rect = (
        f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12" fill="none" stroke="none"/>'
        if transparent_bg
        else f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12" fill="{palette["paperAlt"]}" stroke="{palette["voidTone"]}"/>'
    )
    parts = [
        f'<svg viewBox="0 0 {width} {height}" class="stage-svg" role="img" aria-label="宏观关系图">',
        "<defs>"
        f'<marker id="arr-solid" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
        f'<path d="M0 0 L8 4 L0 8 Z" fill="{palette["inkMuted"]}"/></marker>'
        f'<marker id="arr-accent" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
        f'<path d="M0 0 L8 4 L0 8 Z" fill="{palette["accent"]}"/></marker>'
        "</defs>",
        bg_rect,
    ]
    pad_x, pad_y = 135, 66
    span_x, span_y = width - 2 * pad_x, height - 2 * pad_y

    def coords(node):
        return pad_x + (node["x"] / 100.0) * span_x, pad_y + (node["y"] / 100.0) * (span_y - 24)

    for edge in edges:
        a = by_id.get(edge["from"])
        b = by_id.get(edge["to"])
        if not a or not b:
            continue
        ax, ay = coords(a)
        bx, by = coords(b)
        mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
        dx, dy = bx - ax, by - ay
        bend = 22 if edge["style"] in ("return", "tension") else 10
        norm = max(1.0, (dx * dx + dy * dy) ** 0.5)
        cx, cy = mx - (dy / norm) * bend, my + (dx / norm) * bend
        style = edge["style"]
        stroke = palette["accent"] if style == "tension" else palette["counter"] if style == "contrast" else palette["inkMuted"]
        dash = ' stroke-dasharray="6 4"' if style in ("tension", "silent") else ' stroke-dasharray="2 4"' if style == "return" else ""
        opacity = "0.55" if style == "silent" else "0.9"
        marker = ' marker-end="url(#arr-accent)"' if style == "tension" else ' marker-end="url(#arr-solid)"' if style in ("sequence", "return") else ""
        parts.append(
            f'<path d="M {ax:.1f} {ay:.1f} Q {cx:.1f} {cy:.1f} {bx:.1f} {by:.1f}" '
            f'fill="none" stroke="{stroke}" stroke-width="2" opacity="{opacity}"{dash}{marker}/>'
        )
        if edge.get("label"):
            lx, ly = (ax + 2 * cx + bx) / 4.0, (ay + 2 * cy + by) / 4.0
            edge_txt = _wrap_svg_lines(edge["label"], width=12, max_lines=1)[0]
            parts.append(
                f'<text x="{lx:.1f}" y="{ly - 4:.1f}" text-anchor="middle" font-size="10.5" fill="{stroke}" class="svg-halo">{escape(edge_txt)}</text>'
            )

    for node in nodes:
        nx, ny = coords(node)
        radius = 10 + node["weight"] * 4
        color = _tone_color(node["tone"], palette)
        fill = palette["paper"] if node["tone"] == "boundary" else color
        text_color = palette["ink"] if node["tone"] == "boundary" else palette["paper"]
        stroke_dash = ' stroke-dasharray="4 3"' if node["tone"] == "boundary" else ""
        parts.append(
            f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{radius}" fill="{fill}" stroke="{color}" stroke-width="2.5"{stroke_dash}/>'
        )
        parts.append(
            f'<text x="{nx:.1f}" y="{ny + 4:.1f}" text-anchor="middle" font-size="12" font-weight="700" fill="{text_color}">P{node["targetPart"]}</text>'
        )
        parts.append(
            f'<text x="{nx:.1f}" y="{ny + radius + 17:.1f}" text-anchor="middle" font-size="13.5" font-weight="600" fill="{palette["ink"]}" class="svg-halo">{escape(node["label"])}</text>'
        )
        sub_lines = _wrap_svg_lines(node.get("sublabel", ""), width=16, max_lines=2)
        if sub_lines:
            tspans = "".join(
                f'<tspan x="{nx:.1f}" dy="{"0" if idx == 0 else "14"}">{escape(line)}</tspan>'
                for idx, line in enumerate(sub_lines)
            )
            parts.append(
                f'<text x="{nx:.1f}" y="{ny + radius + 33:.1f}" text-anchor="middle" font-size="11" fill="{palette["inkMuted"]}" class="svg-halo">{tspans}</text>'
            )
    parts.append("</svg>")
    return "\n".join(parts)


def _render_landscape_body(landscape, palette, figures_data_uris, state_index):
    if not landscape or landscape.get("topology") == "none":
        return '<div class="void-legend-card">本篇不设全景导览图，直接由正文展开。</div>'
    topo = landscape["topology"]
    if topo == "custom_sandbox" and landscape.get("sandbox"):
        return _render_sandbox_host(landscape["sandbox"], palette, figures_data_uris, state_index)

    if topo == "dual_axis" and landscape.get("tracks"):
        lanes = []
        for track in landscape["tracks"]:
            color = _tone_color(track.get("tone", "primary"), palette)
            events = track.get("events", track.get("items", []))
            dots = []
            for ev in events:
                pos = max(4, min(96, float(ev.get("pos", 50))))
                dots.append(
                    f'<div class="axis-event" style="left:{pos:.1f}%;border-color:{color}">'
                    f'<div class="axis-dot" style="background:{color}"></div>'
                    f'<div class="axis-ev-label">{escape(ev.get("label", ""))}</div>'
                    f'<div class="axis-ev-detail">{escape(ev.get("detail", ""))}</div>'
                    f"</div>"
                )
            lanes.append(
                f'<div class="axis-lane"><div class="axis-head" style="color:{color}">{escape(track["label"])}</div>'
                f'<div class="axis-rail"><div class="axis-line"></div>{"".join(dots)}</div></div>'
            )
        return f'<div class="dual-axis-stage">{"".join(lanes)}</div>'

    if topo == "strata" and landscape.get("strata"):
        bands = []
        for idx, layer in enumerate(landscape["strata"]):
            active = " active" if idx == (state_index % len(landscape["strata"])) else ""
            bands.append(
                f'<div class="stratum-band{active}">'
                f'<div class="stratum-depth">{escape(layer.get("depthLabel", f"L{idx + 1}"))}'
                f'<span class="ep-tag">{escape(layer.get("epistemicKind", "editor"))}</span></div>'
                f'<div class="stratum-main"><h4>{escape(layer.get("title", ""))}</h4>'
                f'<p>{escape(layer.get("summary", ""))}</p></div>'
                f'<div class="stratum-silence">{escape(layer.get("silence", ""))}</div>'
                f"</div>"
            )
        return f'<div class="strata-stage">{"".join(bands)}</div>'

    if topo == "void_stage":
        spans = []
        legend_cards = []
        for span in landscape.get("voidSpans", []):
            x, y, w, h = (span.get(k, 20) for k in ("x", "y", "w", "h"))
            spans.append(
                f'<div class="void-zone" style="left:{x}%;top:{y}%;width:{max(12, w)}%;height:{max(14, h)}%">'
                f'<div class="void-title">{escape(span.get("label", ""))}</div>'
                f"</div>"
            )
            legend_cards.append(
                f'<div class="void-legend-card"><div class="void-title">{escape(span.get("label", ""))}</div>'
                f'<div class="void-gap">{escape(span.get("gapText", ""))}</div>'
                f'<div class="void-bound">{escape(span.get("boundaryNote", ""))}</div></div>'
            )
        svg = _render_constellation_svg(
            landscape.get("nodes", []), landscape.get("edges", []), palette, transparent_bg=True
        )
        legend_html = f'<div class="void-legend-grid">{"".join(legend_cards)}</div>' if legend_cards else ""
        return f'<div class="void-stage-wrap">{"".join(spans)}{svg}</div>{legend_html}'

    return _render_constellation_svg(landscape.get("nodes", []), landscape.get("edges", []), palette)


def _render_aligned_timelines(data, palette, _figures, state_index):
    tracks = data["tracks"]
    lanes = []
    for t_idx, track in enumerate(tracks):
        color = _tone_color(track["tone"], palette)
        pins = []
        for ev in track["events"]:
            pos = max(4, min(96, float(ev["pos"])))
            pins.append(
                f'<div class="axis-event" style="left:{pos:.1f}%;border-color:{color}">'
                f'<div class="axis-dot" style="background:{color}"></div>'
                f'<div class="axis-ev-label">{escape(ev["label"])}</div>'
                f'<div class="axis-ev-detail">{escape(ev.get("detail", ""))} · {escape(ev["epistemicKind"])}</div>'
                f"</div>"
            )
        active = " active" if t_idx == (state_index % len(tracks)) else ""
        lanes.append(
            f'<div class="axis-lane{active}"><div class="axis-head" style="color:{color}">{escape(track["label"])}</div>'
            f'<div class="axis-rail"><div class="axis-line"></div>{"".join(pins)}</div></div>'
        )
    align_rows = "".join(
        f'<div class="align-chip"><strong>{escape(al["relation"])}</strong>：{escape(al["fromEvent"])} ↔ {escape(al["toEvent"])} · {escape(al["note"])}</div>'
        for al in data.get("alignments", [])
    )
    return f'<div class="dual-axis-stage">{"".join(lanes)}<div class="align-list">{align_rows}</div></div>'


def _render_gap_inline(gap, revealed):
    if gap["id"] in revealed:
        note = f" · {gap['note']}" if gap.get("note") else ""
        return (
            f'<span class="gap-revealed"><strong>{escape(gap["reveal"])}</strong>'
            f'<small>{escape(gap["epistemicKind"])}{escape(note)}</small></span>'
        )
    return f'<span class="gap-blank">[ {escape(gap["placeholder"])} ]</span>'


def _render_negative_space_line(line, revealed):
    text = line["text"]
    gaps = line["gaps"]
    by_id = {g["id"]: g for g in gaps if g.get("id")}
    by_ph = {}
    patterns = []
    for g in gaps:
        gid = g["id"]
        for pat in (
            r"\{\{\s*" + re.escape(gid) + r"\s*\}\}",
            r"【\s*" + re.escape(gid) + r"\s*】",
            r"\[\s*" + re.escape(gid) + r"\s*\]",
        ):
            patterns.append(pat)
        ph = (g.get("placeholder") or "").strip()
        if ph:
            by_ph.setdefault(ph, g)
            for pat in (
                r"\{\{\s*" + re.escape(ph) + r"\s*\}\}",
                r"【\s*" + re.escape(ph) + r"\s*】",
                r"\[\s*" + re.escape(ph) + r"\s*\]",
            ):
                patterns.append(pat)
            if len(ph) >= 2:
                patterns.append(re.escape(ph))

    placed_ids = set()
    if patterns:
        patterns.sort(key=len, reverse=True)
        token_re = re.compile("|".join(patterns))
        chunks = []
        cursor = 0
        for match in token_re.finditer(text):
            if match.start() > cursor:
                chunks.append(escape(text[cursor : match.start()]))
            raw_tok = match.group(0)
            inner = raw_tok.strip()
            for left, right in (("{{", "}}"), ("【", "】"), ("[", "]")):
                if inner.startswith(left) and inner.endswith(right):
                    inner = inner[len(left) : -len(right)].strip()
                    break
            gap = by_id.get(inner) or by_ph.get(inner) or by_ph.get(raw_tok.strip())
            if gap:
                chunks.append(_render_gap_inline(gap, revealed))
                placed_ids.add(gap["id"])
            else:
                chunks.append(escape(raw_tok))
            cursor = match.end()
        if cursor < len(text):
            chunks.append(escape(text[cursor:]))
        inline_html = "".join(chunks)
    else:
        inline_html = escape(text)

    unplaced = [_render_gap_inline(gap, revealed) for gap in gaps if gap["id"] not in placed_ids]
    tail_html = f'<div class="ns-gaps">{"".join(unplaced)}</div>' if unplaced else ""
    return f'<div class="ns-line"><p>{inline_html}</p>{tail_html}</div>'


def _render_negative_space_plate(data, _palette, _figures, state_index):
    states = data["states"]
    idx = max(0, min(int(state_index), len(states) - 1))
    active = states[idx]
    revealed = set(active["revealedGapIds"])
    pills = "".join(
        f'<span class="state-pill {"active" if i == idx else ""}">{escape(st["label"])}</span>'
        for i, st in enumerate(states)
    )
    line_html = [_render_negative_space_line(line, revealed) for line in data["lines"]]
    return (
        f'<div class="state-strip">{pills}<span class="state-caption">{escape(active["caption"])}</span></div>'
        f'<div class="ns-plate">{"".join(line_html)}</div>'
    )


def _render_assemblage_swap(data, _palette, figures_data_uris, state_index):
    contexts = data["contexts"]
    idx = max(0, min(int(state_index), len(contexts) - 1))
    ctx = contexts[idx]
    anchor = data["anchor"]
    pills = "".join(
        f'<span class="state-pill {"active" if i == idx else ""}">{escape(c["label"])}</span>'
        for i, c in enumerate(contexts)
    )
    anchor_fig = _render_figure_box(anchor["figure"], figures_data_uris, height_px=130) if anchor.get("figure") else ""
    neighbors = "".join(
        f'<div class="nb-card"><div class="nb-role">{escape(nb["role"])}'
        f'<span class="ep-tag">{escape(nb["epistemicKind"])}</span></div>'
        f'<div class="nb-title">{escape(nb["label"])}</div></div>'
        for nb in ctx["neighbors"]
    )
    return (
        f'<div class="state-strip">{pills}<span class="state-caption">{escape(ctx["caption"])}</span></div>'
        f'<div class="swap-grid">'
        f'<div class="anchor-card"><div class="eyebrow">锚定对象</div><h4>{escape(anchor["label"])}</h4>'
        f'<p>{escape(anchor.get("detail", ""))}</p>{anchor_fig}</div>'
        f'<div class="neighbors-col">{neighbors}</div>'
        f"</div>"
        f'<div class="shift-banner"><strong>推论变化：</strong>{escape(ctx["claimShift"])}'
        f'<div class="shift-boundary">边界：{escape(ctx.get("boundary", ""))}</div></div>'
    )


def _render_counterfactual_stage(data, palette, _figures, state_index):
    scenarios = data["scenarios"]
    idx = max(0, min(int(state_index), len(scenarios) - 1))
    sc = scenarios[idx]
    mark_meta = {m["id"]: m for m in data["marks"]}
    pts = {m["id"]: m for m in sc["marks"]}
    pills = "".join(
        f'<span class="state-pill {"active" if i == idx else ""}">{escape(s["label"])}</span>'
        for i, s in enumerate(scenarios)
    )
    w, h = 760, 410
    svg = [
        f'<svg viewBox="0 0 {w} {h}" class="stage-svg">',
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="{palette["paperAlt"]}" stroke="{palette["voidTone"]}"/>',
    ]
    for lnk in sc["links"]:
        a, b = pts.get(lnk["from"]), pts.get(lnk["to"])
        if not a or not b:
            continue
        ax, ay = 60 + a["x"] * 6.4, 50 + a["y"] * 3.1
        bx, by = 60 + b["x"] * 6.4, 50 + b["y"] * 3.1
        svg.append(
            f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" '
            f'stroke="{palette["accent"]}" stroke-width="2" stroke-dasharray="5 4"/>'
        )
        svg.append(
            f'<text x="{(ax + bx) / 2:.1f}" y="{(ay + by) / 2 - 6:.1f}" text-anchor="middle" font-size="12" fill="{palette["accent"]}">{escape(lnk.get("label", ""))}</text>'
        )
    for m in sc["marks"]:
        meta = mark_meta[m["id"]]
        color = _tone_color(meta["tone"], palette)
        mx, my = 60 + m["x"] * 6.4, 50 + m["y"] * 3.1
        svg.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="18" fill="{color}"/>')
        svg.append(
            f'<text x="{mx:.1f}" y="{my + 32:.1f}" text-anchor="middle" font-size="13" font-weight="600" fill="{palette["ink"]}">{escape(meta["label"])}</text>'
        )
    svg.append("</svg>")
    return (
        f'<div class="state-strip">{pills}<span class="state-caption">{escape(sc["caption"])}</span></div>'
        f'<div class="cf-layout">{"".join(svg)}'
        f'<aside class="cf-card"><div class="ep-tag">{escape(sc["epistemicKind"])}</div>'
        f'<h4>{escape(sc["label"])}</h4><p>{escape(sc["caption"])}</p>'
        f'<div class="test-box"><strong>分辨检验：</strong>{escape(sc["testNeeded"])}</div></aside></div>'
    )


def _render_plate_dissection(data, _palette, figures_data_uris, state_index):
    spots = data["hotspots"]
    idx = max(0, min(int(state_index), len(spots) - 1)) if spots else 0
    boxes = []
    for i, sp in enumerate(spots):
        active = " active" if i == idx else ""
        boxes.append(
            f'<div class="hotspot-box{active}" style="left:{sp["x"] * 100:.2f}%;top:{sp["y"] * 100:.2f}%;'
            f'width:{sp["w"] * 100:.2f}%;height:{sp["h"] * 100:.2f}%">'
            f'<span class="hotspot-num">{i + 1}</span></div>'
        )
    plate_html = _render_figure_box(data["figure"], figures_data_uris, overlay_html="".join(boxes), height_px=390)
    active_spot = spots[idx]
    cards = "".join(
        f'<div class="spot-item {"active" if i == idx else ""}">'
        f'<strong>{i + 1}. {escape(sp["label"])}</strong> '
        f'<span class="ep-tag">{escape(sp["epistemicKind"])}</span>'
        f'<p>{escape(sp["observation"])}</p>'
        f'{"<div class=spot-tension>" + escape(sp["tension"]) + "</div>" if sp.get("tension") else ""}'
        f"</div>"
        for i, sp in enumerate(spots)
    )
    return (
        f'<div class="plate-grid"><div>{plate_html}<p class="plate-caption">{escape(data["caption"])}</p></div>'
        f'<div class="spot-list"><div class="eyebrow">当前焦区：{escape(active_spot["label"])}</div>{cards}</div></div>'
    )


def _render_stratigraphy_layers(data, _palette, _figures, state_index):
    layers = data["layers"]
    idx = max(0, min(int(state_index), len(layers) - 1))
    rows = []
    for i, layer in enumerate(layers):
        active = " active" if i == idx else ""
        items = "".join(
            f'<span class="layer-chip"><strong>{escape(it["label"])}</strong> · {escape(it["detail"])}</span>'
            for it in layer["items"]
        )
        rows.append(
            f'<div class="stratum-band{active}">'
            f'<div class="stratum-depth">{escape(layer["depthLabel"])}'
            f'<span class="ep-tag">{escape(layer["epistemicKind"])}</span></div>'
            f'<div class="stratum-main"><h4>{escape(layer["title"])}</h4>'
            f'<p>{escape(layer["summary"])}</p><div class="layer-items">{items}</div></div>'
            f'<div class="stratum-silence">{escape(layer.get("silence", ""))}</div>'
            f"</div>"
        )
    return f'<div class="strata-stage">{"".join(rows)}</div>'


def _render_spatial_constellation(data, _palette, _figures, state_index):
    views = data["views"]
    idx = max(0, min(int(state_index), len(views) - 1))
    view = views[idx]
    items_by_id = {it["id"]: it for it in data["items"]}
    pills = "".join(
        f'<span class="state-pill {"active" if i == idx else ""}">{escape(v["label"])}</span>'
        for i, v in enumerate(views)
    )
    cols = []
    for grp in view["groups"]:
        entries = "".join(
            f'<div class="sc-entry"><strong>{escape(items_by_id[e["item"]]["label"])}</strong>'
            f'<div>{escape(e["reading"])}</div></div>'
            for e in grp["entries"]
        )
        cols.append(f'<div class="sc-group"><div class="sc-ghead">{escape(grp["label"])}</div>{entries}</div>')
    links = "".join(
        f'<span class="align-chip">{escape(items_by_id[l["from"]]["label"])} → {escape(items_by_id[l["to"]]["label"])}（{escape(l["label"])}）</span>'
        for l in view["links"]
    )
    return (
        f'<div class="state-strip">{pills}<span class="state-caption">{escape(view["result"])}</span></div>'
        f'<div class="sc-grid">{"".join(cols)}</div>'
        f'<div class="align-list">{links}</div>'
    )


def _render_concept_drift(data, _palette, _figures, state_index):
    stops = data["stops"]
    idx = max(0, min(int(state_index), len(stops) - 1))
    cards = []
    for i, stop in enumerate(stops):
        active = " active" if i == idx else ""
        cards.append(
            f'<div class="drift-stop{active}">'
            f'<div class="drift-op">{escape(stop["operation"])}<span class="ep-tag">{escape(stop["epistemicKind"])}</span></div>'
            f'<h4>{escape(stop["workTitle"])}</h4>'
            f'<p>{escape(stop["meaning"])}</p>'
            f'{"<blockquote>" + escape(stop["excerpt"]) + "</blockquote>" if stop.get("excerpt") else ""}'
            f'{"<div class=spot-tension>" + escape(stop["tension"]) + "</div>" if stop.get("tension") else ""}'
            f"</div>"
        )
    return f'<div class="drift-concept">概念演进：{escape(data["concept"])}</div><div class="drift-ribbon">{"".join(cards)}</div>'


def _render_quote_pair(data, _palette, _figures, state_index):
    pairs = data["pairs"]
    idx = max(0, min(int(state_index), len(pairs) - 1)) if pairs else 0
    pills = "".join(
        f'<span class="state-pill {"active" if i == idx else ""}">{escape(p.get("focusWord") or f"对照 {i + 1}")}</span>'
        for i, p in enumerate(pairs)
    )
    pair = pairs[idx]
    focus = pair.get("focusWord", "")
    left, right = pair["left"], pair["right"]
    return (
        (f'<div class="state-strip">{pills}<span class="state-caption">{escape(pair["contrast"])}</span></div>' if len(pairs) > 1 else f'<div class="shift-banner"><strong>关键分叉：</strong>{escape(pair["contrast"])}</div>')
        + '<div class="quote-pair-grid">'
        + f'<article class="quote-side"><div class="eyebrow">{escape(left["label"])}<span class="ep-tag">{escape(left["epistemicKind"])}</span></div>'
        + f'<blockquote>{escape(left["excerpt"])}</blockquote></article>'
        + f'<article class="quote-side"><div class="eyebrow">{escape(right["label"])}<span class="ep-tag">{escape(right["epistemicKind"])}</span></div>'
        + f'<blockquote>{escape(right["excerpt"])}</blockquote></article>'
        + "</div>"
        + (f'<div class="focus-word-row">聚焦语词：<strong>{escape(focus)}</strong></div>' if focus else "")
    )


def _render_plate_focus(data, _palette, figures_data_uris, state_index):
    callouts = data["callouts"]
    idx = max(0, min(int(state_index), len(callouts) - 1)) if callouts else 0
    boxes = []
    for i, co in enumerate(callouts):
        box = co.get("box")
        if isinstance(box, list) and len(box) == 4:
            active = " active" if i == idx else ""
            boxes.append(
                f'<div class="hotspot-box{active}" style="left:{box[0] * 100:.2f}%;top:{box[1] * 100:.2f}%;'
                f'width:{box[2] * 100:.2f}%;height:{box[3] * 100:.2f}%">'
                f'<span class="hotspot-num">{i + 1}</span></div>'
            )
    plate_html = _render_figure_box(data["figure"], figures_data_uris, overlay_html="".join(boxes), height_px=360)
    cards = "".join(
        f'<div class="spot-item {"active" if i == idx else ""}">'
        f'<strong>{i + 1}. {escape(co["label"])}</strong> '
        f'<span class="ep-tag">{escape(co["epistemicKind"])}</span>'
        f'<p>{escape(co["detail"])}</p></div>'
        for i, co in enumerate(callouts)
    )
    return (
        f'<div class="plate-grid"><div>{plate_html}<p class="plate-caption">{escape(data["caption"])}</p></div>'
        f'<div class="spot-list">{cards}</div></div>'
    )


_EXHIBIT_RENDERERS = {
    "aligned_timelines": _render_aligned_timelines,
    "negative_space_plate": _render_negative_space_plate,
    "assemblage_swap": _render_assemblage_swap,
    "counterfactual_stage": _render_counterfactual_stage,
    "plate_dissection": _render_plate_dissection,
    "stratigraphy_layers": _render_stratigraphy_layers,
    "spatial_constellation": _render_spatial_constellation,
    "concept_drift": _render_concept_drift,
    "quote_pair": _render_quote_pair,
    "plate_focus": _render_plate_focus,
}


def render_preview_html(item, *, palette, figures_data_uris=None, kind="landscape", title="", state_index=0) -> str:
    """Compile self-contained static HTML rendering a MacroLandscape or an Exhibit at state_index."""
    pal = _merge_palette(palette)
    if item is None:
        heading = title or "纯正文节"
        subtitle = ""
        footer_note = "本节未配置交互图台，以正文展开。"
        body = '<div class="void-legend-card">纯正文节（无图台）</div>'
        badge = "Prose · none"
    else:
        is_landscape = kind == "landscape" or (kind not in EXHIBIT_KINDS and kind != "exhibit" and "topology" in item)
        if is_landscape:
            landscape = _normalize_landscape(item) if "topologySpecJson" in item else item
            heading = title or landscape.get("title", "宏观拓扑")
            subtitle = landscape.get("subtitle", "")
            footer_note = f"核心张力：{landscape.get('centralTension', '')} · （结构导览图，非一手史料替代品）"
            body = _render_landscape_body(landscape, pal, figures_data_uris, state_index)
            badge = f"MacroLandscape · {landscape.get('topology', '')}"
        else:
            exhibit_kind = item["kind"]
            heading = title or item.get("title", exhibit_kind)
            subtitle = item.get("prompt") or item.get("instruction", "")
            footer_note = item.get("epistemicNote", "")
            badge = f"Exhibit · {exhibit_kind}"
            if exhibit_kind == "custom_sandbox":
                body = _render_sandbox_host(item["sandbox"], pal, figures_data_uris, state_index)
            else:
                data = item["data"] if "data" in item else json.loads(item["payloadJson"])
                body = _EXHIBIT_RENDERERS[exhibit_kind](data, pal, figures_data_uris, state_index)

    css = f"""
:root{{
  --paper:{pal['paper']};--paper-alt:{pal['paperAlt']};--ink:{pal['ink']};
  --ink-muted:{pal['inkMuted']};--accent:{pal['accent']};--counter:{pal['counter']};--void:{pal['voidTone']};
}}
*{{box-sizing:border-box;}}
body{{margin:0;padding:18px 30px;background:var(--paper);color:var(--ink);font-family:"PingFang SC","Noto Sans SC",system-ui,sans-serif;line-height:1.5;}}
.shell{{max-width:1360px;margin:0 auto;}}
.head{{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:1px solid var(--void);padding-bottom:10px;margin-bottom:14px;gap:16px;}}
.eyebrow{{font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--ink-muted);margin-bottom:3px;}}
h1{{margin:0;font-size:24px;font-family:"Songti SC","Noto Serif SC",Georgia,serif;font-weight:700;}}
.sub{{margin:4px 0 0;color:var(--ink-muted);font-size:13.5px;}}
.badge{{font-size:12px;padding:4px 10px;border:1px solid var(--void);border-radius:999px;background:var(--paper-alt);color:var(--ink-muted);white-space:nowrap;}}
.stage-svg{{width:100%;height:auto;display:block;position:relative;z-index:2;}}
.svg-halo{{paint-order:stroke;stroke:var(--paper-alt);stroke-width:5px;stroke-linejoin:round;}}
.state-strip{{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:12px;padding:8px 12px;background:var(--paper-alt);border-radius:10px;}}
.state-pill{{font-size:12px;padding:3px 10px;border-radius:999px;border:1px solid var(--void);color:var(--ink-muted);}}
.state-pill.active{{background:var(--accent);color:var(--paper);border-color:var(--accent);font-weight:600;}}
.state-caption{{font-size:12.5px;color:var(--ink);margin-left:6px;}}
.sandbox-frame{{width:100%;min-height:480px;border:1px solid var(--void);border-radius:12px;background:var(--paper);}}
.dual-axis-stage,.strata-stage{{display:flex;flex-direction:column;gap:12px;}}
.axis-lane{{background:var(--paper-alt);padding:12px 16px;border-radius:10px;border:1px solid var(--void);}}
.axis-lane.active,.stratum-band.active,.drift-stop.active,.spot-item.active{{outline:2px solid var(--accent);background:var(--paper);}}
.axis-head{{font-weight:700;margin-bottom:10px;font-size:14px;}}
.axis-rail{{position:relative;min-height:88px;}}
.axis-line{{position:absolute;left:2%;right:2%;top:12px;height:2px;background:var(--void);}}
.axis-event{{position:absolute;top:0;transform:translateX(-50%);width:150px;text-align:center;}}
.axis-dot{{width:12px;height:12px;border-radius:50%;margin:6px auto;}}
.axis-ev-label{{font-size:12.5px;font-weight:600;}}
.axis-ev-detail{{font-size:11px;color:var(--ink-muted);}}
.align-list{{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px;}}
.align-chip,.layer-chip{{font-size:12px;padding:6px 10px;border-radius:8px;background:var(--paper-alt);border:1px solid var(--void);}}
.stratum-band{{display:grid;grid-template-columns:160px 1fr 220px;gap:14px;padding:12px 16px;background:var(--paper-alt);border:1px solid var(--void);border-radius:10px;align-items:start;}}
.stratum-depth{{font-weight:700;font-size:13px;display:flex;flex-direction:column;gap:6px;}}
.stratum-main h4{{margin:0 0 4px;font-size:15px;}}.stratum-main p{{margin:0 0 8px;font-size:13px;color:var(--ink-muted);}}
.stratum-silence{{font-size:12px;color:var(--ink-muted);border-left:2px dashed var(--void);padding-left:10px;}}
.ep-tag{{display:inline-block;font-size:11px;padding:2px 7px;border-radius:6px;background:var(--void);color:var(--ink);width:fit-content;margin-left:6px;}}
.void-stage-wrap{{position:relative;min-height:450px;background:var(--paper-alt);border:1px solid var(--void);border-radius:12px;overflow:hidden;}}
.void-zone{{position:absolute;border:1.5px dashed color-mix(in srgb,var(--ink-muted) 65%,transparent);background:color-mix(in srgb,var(--void) 22%,transparent);border-radius:12px;padding:8px 10px;z-index:1;pointer-events:none;display:flex;flex-direction:column;align-items:flex-start;justify-content:flex-start;overflow:hidden;}}
.void-title{{font-weight:700;font-size:12px;color:var(--ink-muted);}}.void-gap{{font-size:11.5px;margin-top:3px;line-height:1.4;}}.void-bound{{font-size:11px;color:var(--ink-muted);margin-top:3px;line-height:1.35;}}
.void-legend-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin-top:10px;}}
.void-legend-card{{background:var(--paper-alt);border:1px dashed var(--void);border-radius:10px;padding:10px 12px;}}
.ns-plate{{background:var(--paper-alt);padding:14px 18px;border-radius:12px;border:1px solid var(--void);display:flex;flex-direction:column;gap:10px;}}
.ns-line p{{margin:0;font-size:14.5px;line-height:1.65;font-family:"Songti SC","Noto Serif SC",Georgia,serif;}}
.ns-gaps{{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px;}}
.gap-blank{{display:inline-block;padding:1px 8px;border:1.5px dashed var(--ink-muted);background:var(--void);border-radius:6px;color:var(--ink-muted);margin:0 3px;font-size:12.5px;font-family:"PingFang SC","Noto Sans SC",system-ui,sans-serif;}}
.gap-revealed{{display:inline-flex;flex-wrap:wrap;gap:5px;align-items:baseline;padding:2px 8px;border:1px solid var(--accent);background:var(--paper);border-radius:6px;margin:0 3px;font-size:12.5px;font-family:"PingFang SC","Noto Sans SC",system-ui,sans-serif;}}
.gap-revealed small{{color:var(--ink-muted);font-size:11px;}}
.swap-grid,.cf-layout,.plate-grid{{display:grid;grid-template-columns:1fr 1.25fr;gap:16px;align-items:start;}}
.anchor-card,.cf-card,.sc-group,.drift-stop,.nb-card,.spot-item{{background:var(--paper-alt);border:1px solid var(--void);border-radius:10px;padding:12px;}}
.neighbors-col,.spot-list{{display:flex;flex-direction:column;gap:8px;}}
.shift-banner,.test-box{{margin-top:12px;padding:10px 14px;border-left:3px solid var(--accent);background:var(--paper-alt);border-radius:6px;font-size:12.5px;}}
.plate-frame{{position:relative;overflow:hidden;border-radius:10px;border:1px solid var(--void);background:var(--paper-alt);}}
.plate-crop{{position:relative;width:100%;height:100%;overflow:hidden;}}
.plate-placeholder{{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:20px;text-align:center;color:var(--ink-muted);}}
.hotspot-box{{position:absolute;border:2px solid var(--counter);background:rgba(255,255,255,0.12);}}
.hotspot-box.active{{border-color:var(--accent);background:rgba(154,63,45,0.16);}}
.hotspot-num{{position:absolute;top:-10px;left:-10px;width:22px;height:22px;border-radius:50%;background:var(--accent);color:var(--paper);font-size:11px;display:flex;align-items:center;justify-content:center;font-weight:700;}}
.sc-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;}}
.sc-ghead{{font-weight:700;margin-bottom:8px;padding-bottom:6px;border-bottom:1px solid var(--void);}}
.sc-entry{{padding:6px 0;border-bottom:1px dashed var(--void);font-size:12.5px;}}
.drift-concept{{font-weight:700;margin-bottom:8px;font-size:14.5px;}}
.drift-ribbon{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;}}
.drift-op{{font-size:12px;font-weight:700;color:var(--accent);margin-bottom:4px;}}
.drift-stop blockquote{{margin:6px 0;padding:5px 8px;border-left:2px solid var(--void);color:var(--ink-muted);font-size:12px;}}
.spot-tension{{margin-top:5px;font-size:12px;color:var(--accent);}}
.quote-pair-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:10px;}}
.quote-side{{padding:12px 14px;border-top:2px solid var(--void);background:var(--paper-alt);border-radius:8px;}}
.quote-side blockquote{{margin:8px 0 0;padding-left:10px;border-left:2px solid var(--accent);font-family:"Songti SC","Noto Serif SC",Georgia,serif;font-size:15px;line-height:1.7;}}
.focus-word-row{{margin-top:10px;font-size:12.5px;color:var(--ink-muted);}}
.foot{{margin-top:12px;padding-top:10px;border-top:1px solid var(--void);font-size:12px;line-height:1.45;color:var(--ink-muted);}}
@media (max-width:640px){{
  body{{padding:12px 14px;}}
  .head{{flex-direction:column;align-items:flex-start;}}
  .state-strip{{flex-wrap:nowrap;overflow-x:auto;white-space:nowrap;}}
  .swap-grid,.cf-layout,.plate-grid,.quote-pair-grid,.stratum-band{{grid-template-columns:1fr;}}
}}
"""
    return (
        f"<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
        f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{escape(heading)}</title><style>{css}</style></head>"
        f"<body><div class='shell'>"
        f"<header class='head'><div><div class='eyebrow'>{escape(badge)}</div>"
        f"<h1>{escape(heading)}</h1>"
        f"{'<p class=sub>' + escape(subtitle) + '</p>' if subtitle else ''}</div>"
        f"<span class='badge'>State {int(state_index)}</span></header>"
        f"<main>{body}</main>"
        f"<footer class='foot'><strong>材料与推演边界：</strong>{escape(footer_note)}</footer>"
        f"</div></body></html>"
    )


def _detect_chrome(chrome_path=""):
    if chrome_path is None:
        return ""
    if chrome_path:
        return str(chrome_path) if Path(chrome_path).is_file() else ""
    try:
        rt = config.runtime_config()
        detected = rt.get("chrome", "") if isinstance(rt, dict) else ""
        if detected and Path(detected).is_file():
            return str(detected)
    except Exception:
        pass
    for candidate in (
        config.env("LOCUS_CHROME"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ):
        try:
            if candidate and Path(candidate).is_file():
                return str(candidate)
        except OSError:
            continue
    return ""


def capture_screenshots(render_specs, out_dir, *, chrome_path="", window_size="1280,820") -> list[dict]:
    """Write preview HTML files and capture headless Chrome PNG screenshots, falling back cleanly."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    resolved_chrome = _detect_chrome(chrome_path)
    results = []

    for idx, spec in enumerate(render_specs):
        raw_id = str(spec.get("id") or f"shot-{idx + 1}")
        stem = SAFE_FILE_RE.sub("-", raw_id).strip("-") or f"shot-{idx + 1}"
        html_path = (dest / f"{stem}.html").resolve()
        png_path = (dest / f"{stem}.png").resolve()
        html_text = spec["html"]
        html_path.write_text(html_text, encoding="utf-8")

        ok = False
        error = ""
        if resolved_chrome:
            eff_window = spec.get("windowSize") or window_size
            cmd = [
                resolved_chrome,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--window-size={eff_window}",
                "--virtual-time-budget=2500",
                f"--screenshot={png_path}",
                html_path.as_uri(),
            ]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                if proc.returncode == 0 and png_path.is_file() and png_path.stat().st_size > 0:
                    ok = True
                else:
                    error = (proc.stderr or proc.stdout or f"chrome exit {proc.returncode}").strip()[:240]
            except (OSError, subprocess.SubprocessError) as exc:
                error = str(exc)[:240]
        else:
            error = "Chrome executable not available"

        results.append(
            {
                "id": raw_id,
                "label": spec.get("label", raw_id),
                "kind": spec.get("kind", "landscape"),
                "stateIndex": int(spec.get("stateIndex", 0)),
                "htmlPath": str(html_path),
                "pngPath": str(png_path) if ok else "",
                "file": png_path.name if ok else "",
                "method": "chrome" if ok else "geometry",
                "ok": ok,
                "error": error,
            }
        )
    return results


def _exhibit_state_count(exhibit):
    if exhibit is None:
        return 0
    kind = exhibit["kind"]
    if kind == "custom_sandbox":
        return len(exhibit["sandbox"].get("states", []))
    data = exhibit["data"]
    return {
        "aligned_timelines": len(data.get("tracks", [])),
        "negative_space_plate": len(data.get("states", [])),
        "assemblage_swap": len(data.get("contexts", [])),
        "counterfactual_stage": len(data.get("scenarios", [])),
        "plate_dissection": len(data.get("hotspots", [])),
        "stratigraphy_layers": len(data.get("layers", [])),
        "spatial_constellation": len(data.get("views", [])),
        "concept_drift": len(data.get("stops", [])),
        "quote_pair": len(data.get("pairs", [])),
        "plate_focus": len(data.get("callouts", [])),
    }.get(kind, 1)


def _select_render_specs(conception, exhibits, figures_data_uris, *, include_narrow=False):
    palette = conception["palette"]
    landscape = conception.get("landscape")
    specs = []
    if landscape is not None and landscape.get("topology") != "none":
        specs.append(
            {
                "id": "landscape-s0",
                "label": "宏观拓扑（默认）",
                "kind": "landscape",
                "stateIndex": 0,
                "html": render_preview_html(
                    landscape, palette=palette, figures_data_uris=figures_data_uris, kind="landscape", state_index=0
                ),
            }
        )
        if landscape["topology"] == "custom_sandbox" and len((landscape.get("sandbox") or {}).get("states", [])) >= 2:
            specs.append(
                {
                    "id": "landscape-s1",
                    "label": "宏观拓扑（切换状态）",
                    "kind": "landscape",
                    "stateIndex": 1,
                    "html": render_preview_html(
                        landscape, palette=palette, figures_data_uris=figures_data_uris, kind="landscape", state_index=1
                    ),
                }
            )

    priority_rank = {
        "custom_sandbox": 0,
        "plate_dissection": 1,
        "plate_focus": 2,
        "counterfactual_stage": 3,
        "assemblage_swap": 4,
        "quote_pair": 5,
        "negative_space_plate": 6,
        "spatial_constellation": 7,
        "concept_drift": 8,
        "aligned_timelines": 9,
        "stratigraphy_layers": 10,
    }
    present = [(idx, ex) for idx, ex in enumerate(exhibits, 1) if ex is not None]
    ordered = sorted(
        present,
        key=lambda pair: (priority_rank.get(pair[1]["kind"], 99), pair[0]),
    )
    key_indices = [idx for idx, _ in ordered[:3]]
    for part_idx, exhibit in present:
        if part_idx not in key_indices and len(specs) >= 7:
            continue
        specs.append(
            {
                "id": f"exhibit-{part_idx}-s0",
                "label": f"第 {part_idx} 幕 {exhibit['kind']}（默认）",
                "kind": exhibit["kind"],
                "stateIndex": 0,
                "html": render_preview_html(
                    exhibit, palette=palette, figures_data_uris=figures_data_uris, kind="exhibit", state_index=0
                ),
            }
        )
        if part_idx in key_indices and _exhibit_state_count(exhibit) >= 2:
            specs.append(
                {
                    "id": f"exhibit-{part_idx}-s1",
                    "label": f"第 {part_idx} 幕 {exhibit['kind']}（切换状态）",
                    "kind": exhibit["kind"],
                    "stateIndex": 1,
                    "html": render_preview_html(
                        exhibit, palette=palette, figures_data_uris=figures_data_uris, kind="exhibit", state_index=1
                    ),
                }
            )
    if include_narrow and specs:
        lead = specs[0]
        specs.append(
            {
                "id": f"{lead['id']}-narrow",
                "label": f"{lead['label']} · 窄屏 390×844",
                "kind": lead["kind"],
                "stateIndex": lead["stateIndex"],
                "windowSize": "390,844",
                "html": lead["html"],
            }
        )
    return specs


def _collect_refs_and_figures(conception, exhibits):
    refs, figs = set(), set()

    def walk(obj):
        if obj is None:
            return
        if isinstance(obj, list):
            for x in obj:
                walk(x)
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if k == "ref" and isinstance(v, str) and v:
                    refs.add(v)
                elif k == "refs" and isinstance(v, list):
                    refs.update(x for x in v if isinstance(x, str) and x)
                elif k == "figure" and isinstance(v, str) and v:
                    figs.add(v)
                elif k == "figures" and isinstance(v, list):
                    figs.update(x for x in v if isinstance(x, str) and x)
                else:
                    walk(v)

    walk(conception.get("landscape"))
    for ex in exhibits or ():
        if ex is not None:
            walk(ex)
    return refs, figs


_SANDBOX_VH_RE = re.compile(r"\b100vh\b|\bh-screen\b|height\s*:\s*100%", re.I)
_SANDBOX_NESTED_SCROLL_RE = re.compile(r"overflow-y\s*:\s*(?:auto|scroll)", re.I)
_TINY_FONT_RE = re.compile(r"font-size\s*[:=]\s*['\"]?(?:[0-9]|1[01])(?:\.\d+)?px", re.I)


def _check_embedded_craft(conception, exhibits):
    """Static geometry & narrow-viewport craft checks (100vh collapse, nested scroll, <12px font, dense controls)."""
    issues = []
    advisories = []

    def inspect_sandbox(sb, label, part_index):
        if not isinstance(sb, dict):
            return
        combined = "\n".join(str(sb.get(k, "")) for k in ("html", "css", "js"))
        if _SANDBOX_VH_RE.search(combined):
            issues.append(f"{label} 使用了 100vh/height:100%，在内嵌 iframe 中容易塌缩")
        if _SANDBOX_NESTED_SCROLL_RE.search(combined):
            advisories.append(
                {
                    "level": "warn",
                    "area": "sandbox",
                    "partIndex": part_index,
                    "message": f"{label} 含内部 overflow-y 滚动盒，易在页面滚动时造成抢滚陷阱。",
                }
            )
        if _TINY_FONT_RE.search(combined):
            advisories.append(
                {
                    "level": "warn",
                    "area": "sandbox",
                    "partIndex": part_index,
                    "message": f"{label} 存在小于 12px 的字号声明，窄屏下可读性偏弱。",
                }
            )
        if len(sb.get("states") or ()) > 6:
            advisories.append(
                {
                    "level": "info",
                    "area": "sandbox",
                    "partIndex": part_index,
                    "message": f"{label} 控制态数量偏多（{len(sb['states'])} 个），窄屏下请确保单行横向可滚。",
                }
            )

    land = conception.get("landscape")
    if isinstance(land, dict) and land.get("sandbox"):
        inspect_sandbox(land["sandbox"], "宏观全景沙盒", None)
    for idx, ex in enumerate(exhibits or (), 1):
        if not isinstance(ex, dict):
            continue
        if ex.get("sandbox"):
            inspect_sandbox(ex["sandbox"], f"第 {idx} 幕沙盒", idx)
        if _exhibit_state_count(ex) > 6:
            advisories.append(
                {
                    "level": "info",
                    "area": "narrow_viewport",
                    "partIndex": idx,
                    "message": f"第 {idx} 幕控制项超过 6 个，窄屏 390×844 下应保持单行横向可滚避免按钮多行堆积。",
                }
            )
    return issues, advisories


def _geometry_audit(conception, exhibits):
    landscape = conception.get("landscape")
    active_exhibits = [ex for ex in (exhibits or ()) if ex is not None]
    has_landscape = isinstance(landscape, dict) and landscape.get("topology") != "none"

    if not has_landscape and not active_exhibits:
        return {
            "verdict": "pass",
            "checks": {
                "focalClarity": "纯正文无全景与图台，焦点完全归于正文文本",
                "overlapClipping": "无可视化组件溢出风险",
                "whitespaceRhythm": "保持单栏留白节奏",
                "stateTransition": "无多态图台（按需省略）",
                "epistemicBoundary": "正文直接承担证据边界说明",
            },
            "note": "本篇未配置全景与交互图台（纯正文版式），已通过几何核查。",
            "advisories": [],
        }

    nodes = landscape.get("nodes", []) if has_landscape else []
    weights = {n["weight"] for n in nodes}
    focal = "节点权重已分化" if len(weights) >= 2 or len(nodes) <= 1 else "各节点权重相同，建议突出核心张力"

    collisions = 0
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            dx = nodes[i]["x"] - nodes[j]["x"]
            dy = nodes[i]["y"] - nodes[j]["y"]
            if dx * dx + dy * dy < 6.0**2:
                collisions += 1

    craft_issues, craft_advisories = _check_embedded_craft(conception, exhibits)
    if collisions == 0 and not craft_issues:
        overlap = "节点坐标与内嵌防呆检查正常（含 390×844 窄屏基线）"
    else:
        parts_msg = []
        if collisions:
            parts_msg.append(f"发现 {collisions} 对节点距离过近")
        parts_msg.extend(craft_issues)
        overlap = "；".join(parts_msg)

    xs = [n["x"] for n in nodes] or [50]
    ys = [n["y"] for n in nodes] or [50]
    span = (max(xs) - min(xs)) + (max(ys) - min(ys))
    whitespace = "画布分布有层次" if len(nodes) <= 1 or span >= 35 else "节点聚集偏紧，留白节奏一般"

    multi_ok = all(
        _exhibit_state_count(ex) >= 2
        for ex in active_exhibits
        if ex["kind"] not in ("plate_dissection", *LIGHTWEIGHT_EXHIBIT_KINDS)
    )
    state_msg = "各展台均具备可比较状态" if multi_ok else "部分展台仅单一状态"

    land_boundary_ok = (not has_landscape) or bool(landscape.get("centralTension", "").strip())
    boundary_ok = land_boundary_ok and all(bool(ex.get("epistemicNote", "").strip()) for ex in active_exhibits)
    boundary_msg = "边界说明齐全" if boundary_ok else "部分展台缺少边界提示"

    soft_advisories = list(craft_advisories)
    soft_advisories.extend(
        editorial_advisories({"landscape": landscape, "parts": [{"exhibit": ex} for ex in (exhibits or ())]})
    )

    return {
        "verdict": "pass" if collisions == 0 and boundary_ok and not craft_issues else "revise",
        "checks": {
            "focalClarity": focal,
            "overlapClipping": overlap,
            "whitespaceRhythm": whitespace,
            "stateTransition": state_msg,
            "epistemicBoundary": boundary_msg,
        },
        "note": "已完成几何坐标、内嵌防呆、窄屏适配与边界字段核查；未生成 Chrome 实渲截图。",
        "advisories": soft_advisories,
    }


def _apply_audit_repairs(conception, exhibits, repairs, eff_refs, eff_figures):
    cand_conception = deepcopy(conception)
    cand_exhibits = deepcopy(exhibits)

    for rep in repairs:
        try:
            patch = json.loads(rep["patchJson"])
        except ValueError as exc:
            raise ValueError(f"repair.patchJson 不是合法 JSON: {exc}") from exc
        require(isinstance(patch, dict) and bool(patch), "repair.patchJson 必须是非空 JSON 对象")

        if rep["target"] == "landscape":
            allowed_patch = {
                "title",
                "subtitle",
                "centralTension",
                "nodes",
                "edges",
                "tracks",
                "strata",
                "voidSpans",
                "sandbox",
                "palette",
                "typography",
                "topologySpecJson",
                "placement",
                "afterPart",
            }
            bad = set(patch.keys()) - allowed_patch
            require(not bad, f"landscape 修复含不允许字段: {sorted(bad)}")
            if "palette" in patch:
                check_palette(patch["palette"])
                cand_conception["palette"] = patch.pop("palette")
                for prop in cand_conception["proposals"]:
                    if prop["selected"]:
                        prop["palette"] = deepcopy(cand_conception["palette"])
            if "typography" in patch:
                check_typography(patch["typography"])
                cand_conception["typography"] = patch.pop("typography")
                for prop in cand_conception["proposals"]:
                    if prop["selected"]:
                        prop["typography"] = cand_conception["typography"]
            if patch:
                require(isinstance(cand_conception.get("landscape"), dict), "landscape 为 None 时无法应用局部补丁")
                merged = {**cand_conception["landscape"], **patch}
                if "topologySpecJson" in patch:
                    merged = _normalize_landscape(merged)
                cand_conception["landscape"] = merged
        else:
            idx = rep["partIndex"]
            require(1 <= idx <= len(cand_exhibits), f"exhibit 修复 partIndex 越界: {idx}")
            ex = cand_exhibits[idx - 1]
            require(ex is not None, f"第 {idx} 幕无展台（纯正文节），不能应用 exhibit 修复")
            allowed_patch = {"title", "instruction", "prompt", "epistemicNote", "data", "payloadJson", "sandbox"}
            bad = set(patch.keys()) - allowed_patch
            require(not bad, f"exhibit 修复含不允许字段: {sorted(bad)}")
            if "payloadJson" in patch:
                parsed = json.loads(patch.pop("payloadJson"))
                require(isinstance(parsed, dict), "payloadJson 须解析为对象")
                ex["data"] = {**ex["data"], **parsed}
            if "data" in patch:
                require(isinstance(patch["data"], dict), "repair data 需为对象")
                ex["data"] = {**ex["data"], **patch.pop("data")}
            if "sandbox" in patch:
                require(isinstance(patch["sandbox"], dict), "repair sandbox 需为对象")
                base_sb = ex["sandbox"] if isinstance(ex.get("sandbox"), dict) else {}
                ex["sandbox"] = {**base_sb, **patch.pop("sandbox")}
            ex.update(patch)

    if {"centralRelation", "proposals", "exhibitBlueprints"} <= cand_conception.keys():
        check_conception(cand_conception, len(cand_exhibits), eff_refs, eff_figures)
    else:
        check_palette(cand_conception["palette"])
        check_typography(cand_conception["typography"])
        from .visual_conception import check_landscape

        check_landscape(cand_conception.get("landscape"), len(cand_exhibits), eff_refs, eff_figures)
    for ex in cand_exhibits:
        if ex is not None:
            check_exhibit(ex, eff_refs, eff_figures)
    return cand_conception, cand_exhibits


def _build_figures_uri_map(figures_map, archive_root, used_figures=None):
    out = {}
    if isinstance(figures_map, dict):
        for fid, val in figures_map.items():
            out[fid] = val
    if archive_root is not None:
        root = Path(archive_root)
        if root.is_dir():
            page_cache = {}
            archive_obj = None
            for fid, val in list(out.items()):
                if used_figures is not None and fid not in used_figures:
                    continue
                if not isinstance(val, dict) or val.get("dataUri"):
                    continue
                if val.get("path"):
                    p = Path(val["path"])
                    if not p.is_absolute():
                        p = root / p
                    if p.is_file():
                        out[fid] = {**val, "dataUri": _file_to_data_uri(p)}
                        continue
                page = val.get("page")
                if type(page) is int and page > 0:
                    if page not in page_cache:
                        uri = ""
                        try:
                            from .catalog import Archive
                            from . import work_reader

                            if archive_obj is None:
                                archive_obj = Archive(root)
                            img_path = work_reader.page_file(archive_obj, page)
                            uri = _file_to_data_uri(img_path)
                        except Exception:
                            uri = ""
                        page_cache[page] = uri
                    if page_cache[page]:
                        out[fid] = {**val, "dataUri": page_cache[page]}
    return out


def audit_visuals(
    run,
    conception,
    exhibits,
    *,
    figures_map=None,
    out_dir=None,
    archive_root=None,
    max_rounds=2,
    chrome_path="",
    allowed_refs=None,
    allowed_figures=None,
) -> tuple[dict, list, dict]:
    """Render default and switched-state HTML/PNG previews and run multimodal Chrome or geometry self-audit."""
    cur_conception = deepcopy(conception)
    cur_exhibits = deepcopy(exhibits)

    land_obj = cur_conception.get("landscape")
    has_landscape = isinstance(land_obj, dict) and land_obj.get("topology") != "none"
    has_any_exhibit = any(ex is not None for ex in cur_exhibits)
    if not has_landscape and not has_any_exhibit:
        return (
            cur_conception,
            cur_exhibits,
            {
                "method": "skipped",
                "screenshots": [],
                "rounds": [],
                "verdict": "pass",
                "note": "本篇未配置全景与交互图台（纯正文版式），已跳过渲染视觉自检。",
                "advisories": [],
            },
        )

    inferred_refs, inferred_figs = _collect_refs_and_figures(cur_conception, cur_exhibits)
    if allowed_refs is not None:
        eff_refs = _allowed_set(allowed_refs)
    elif getattr(run, "book", None) and isinstance(getattr(run.book, "f", None), dict):
        eff_refs = set(run.book.f.get("references", {}).keys())
    else:
        eff_refs = inferred_refs

    if allowed_figures is not None:
        eff_figures = _allowed_set(allowed_figures)
    elif getattr(run, "book", None) and isinstance(getattr(run.book, "f", None), dict):
        eff_figures = set(run.book.f.get("figures", {}).keys())
    else:
        eff_figures = inferred_figs

    if out_dir is not None:
        base_dir = Path(out_dir)
    elif getattr(run, "cache", None) is not None:
        base_dir = Path(run.cache) / "visual-audit"
    else:
        base_dir = Path(tempfile.mkdtemp(prefix="locus-visual-audit-"))
    base_dir.mkdir(parents=True, exist_ok=True)

    figures_uris = _build_figures_uri_map(figures_map, archive_root, used_figures=inferred_figs)
    rounds = []
    final_shots = []
    final_verdict = "pass"
    final_note = ""
    final_advisories = []

    total_rounds = max(1, int(max_rounds))
    for round_idx in range(1, total_rounds + 1):
        round_dir = base_dir / f"round-{round_idx}"
        specs = _select_render_specs(cur_conception, cur_exhibits, figures_uris, include_narrow=True)
        shots = capture_screenshots(specs, round_dir, chrome_path=chrome_path, window_size="1440,1040")
        final_shots = shots
        png_paths = [s["pngPath"] for s in shots if s["ok"] and s["pngPath"]]

        if not png_paths:
            geom = _geometry_audit(cur_conception, cur_exhibits)
            rounds.append({"round": round_idx, "method": "geometry", **geom})
            return (
                cur_conception,
                cur_exhibits,
                {
                    "method": "geometry",
                    "screenshots": shots,
                    "rounds": rounds,
                    "verdict": geom["verdict"],
                    "note": geom["note"],
                    "advisories": geom.get("advisories", []),
                },
            )

        _DATA_SHAPES = {
            "aligned_timelines": "tracks:[{id,label,tone,events:[{id,pos,label,detail,ref,figure,epistemicKind}]}], alignments:[{fromTrack,fromEvent,toTrack,toEvent,relation,note}]",
            "negative_space_plate": "lines:[{id,text,gaps:[{id,placeholder,reveal,epistemicKind,ref,note}]}], states:[{id,label,revealedGapIds,caption}]",
            "assemblage_swap": "anchor:{id,label,detail,ref,figure}, contexts:[{id,label,caption,claimShift,neighbors:[{label,role,epistemicKind,ref,figure}],boundary}]",
            "counterfactual_stage": "marks:[{id,label,tone}], scenarios:[{id,label,caption,epistemicKind,marks:[{id,x,y}],links:[{from,to,label,kind}],testNeeded}]",
            "plate_dissection": "figure:str, caption:str, hotspots:[{id,label,x,y,w,h,observation,tension,ref,epistemicKind}]",
            "stratigraphy_layers": "layers:[{id,depthLabel,title,epistemicKind,summary,items:[{label,detail,ref}],silence}]",
            "spatial_constellation": "items:[{id,label,detail,ref,figure}], views:[{label,result,groups:[{label,entries:[{item,reading}]}],links:[{from,to,label}]}]",
            "concept_drift": "concept:str, stops:[{id,workId,workTitle,operation,meaning,excerpt,ref,tension,epistemicKind}]",
            "quote_pair": "pairs:[{id,focusWord,contrast,left:{label,excerpt,ref,epistemicKind},right:{label,excerpt,ref,epistemicKind}}]",
            "plate_focus": "figure:str, caption:str, callouts:[{id,label,detail,ref,epistemicKind,box?}]",
            "custom_sandbox": "states:[{id,label,caption}]",
        }
        cur_land = cur_conception.get("landscape")
        land_summary = (
            {
                "topology": cur_land["topology"],
                "title": cur_land["title"],
                "centralTension": cur_land["centralTension"],
                "placement": cur_land.get("placement"),
                "nodes": cur_land["nodes"],
                "edges": cur_land["edges"],
                "tracksCount": len(cur_land.get("tracks", [])),
                "strataCount": len(cur_land.get("strata", [])),
                "voidSpansCount": len(cur_land.get("voidSpans", [])),
            }
            if isinstance(cur_land, dict) and cur_land.get("topology") != "none"
            else None
        )
        _, craft_advisories = _check_embedded_craft(cur_conception, cur_exhibits)
        final_advisories = list(craft_advisories) + editorial_advisories(
            {"landscape": cur_land, "parts": [{"exhibit": ex} for ex in cur_exhibits]}
        )
        packet = _encode(
            {
                "round": round_idx,
                "palette": cur_conception["palette"],
                "typography": cur_conception["typography"],
                "centralRelation": cur_conception["centralRelation"],
                "landscape": land_summary,
                "exhibits": [
                    {
                        "partIndex": i,
                        "kind": ex["kind"],
                        "title": ex["title"],
                        "prompt": ex.get("prompt", ""),
                        "instruction": ex["instruction"],
                        "epistemicNote": ex["epistemicNote"],
                        "dataKeys": sorted(ex["data"].keys()) if isinstance(ex.get("data"), dict) else [],
                        "dataShape": _DATA_SHAPES.get(ex["kind"], ""),
                    }
                    for i, ex in enumerate(cur_exhibits, 1)
                    if ex is not None
                ],
                "advisories": final_advisories,
                "screenshots": [
                    {"label": s["label"], "file": s["file"], "kind": s["kind"], "stateIndex": s["stateIndex"]}
                    for s in shots
                    if s["ok"]
                ],
            }
        )

        def validate_audit(answer):
            check_shape(answer, AUDIT_SCHEMA)
            require(bool(answer["note"].strip()), "audit.note 不能为空")
            for k, v in answer["checks"].items():
                require(bool(v.strip()), f"audit.checks.{k} 不能为空")
            if answer["verdict"] == "pass":
                require(len(answer["repairs"]) == 0, "verdict=pass 时 repairs 须为空数组")
            else:
                require(len(answer["repairs"]) >= 1, "verdict=revise 时至少须给出 1 项 repair")
                _apply_audit_repairs(cur_conception, cur_exhibits, answer["repairs"], eff_refs, eff_figures)

        audit_reply = _call_run(
            run,
            f"实渲视觉自检 · 第 {round_idx} 轮",
            AUDIT_GUIDE,
            packet,
            AUDIT_SCHEMA,
            validate_audit,
            salt=f"visual-audit-r{round_idx}",
            plates=png_paths,
            tier="deep",
        )
        rounds.append(
            {
                "round": round_idx,
                "method": "chrome",
                "verdict": audit_reply["verdict"],
                "note": audit_reply["note"],
                "checks": audit_reply["checks"],
                "repairsCount": len(audit_reply["repairs"]),
            }
        )
        final_verdict = audit_reply["verdict"]
        final_note = audit_reply["note"]

        if audit_reply["verdict"] == "pass":
            break

        cur_conception, cur_exhibits = _apply_audit_repairs(
            cur_conception, cur_exhibits, audit_reply["repairs"], eff_refs, eff_figures
        )
        if round_idx == total_rounds:
            final_specs = _select_render_specs(cur_conception, cur_exhibits, figures_uris, include_narrow=True)
            final_shots = capture_screenshots(
                final_specs, base_dir / "final", chrome_path=chrome_path, window_size="1440,1040"
            )

    return (
        cur_conception,
        cur_exhibits,
        {
            "method": "chrome",
            "screenshots": final_shots,
            "rounds": rounds,
            "verdict": final_verdict,
            "note": final_note,
            "advisories": final_advisories,
        },
    )
