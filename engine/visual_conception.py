"""Work-specific visual conception, multi-proposal comparison, and exhibit validation."""

from copy import deepcopy
import inspect
import json
import math
import re

from .catalog import digest
from .generation import _array as arr, _object as obj, _STRING as S, _STRINGS as many


def _enum(*values):
    return {"type": "string", "enum": list(values)}


_INT = {"type": "integer"}
_NUM = {"type": "number"}
_BOOL = {"type": "boolean"}

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}\Z")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")

PALETTE_KEYS = ("paper", "paperAlt", "ink", "inkMuted", "accent", "counter", "voidTone")
DEFAULT_PALETTE = {
    "paper": "#faf7f0",
    "paperAlt": "#f0ebe0",
    "ink": "#1f2a29",
    "inkMuted": "#5f6b67",
    "accent": "#9a3f2d",
    "counter": "#1b5e57",
    "voidTone": "#e4dfd3",
}

PALETTE = obj(**{k: S for k in PALETTE_KEYS})

TYPOGRAPHY_MODES = ("editorial-serif", "poetic-spacious", "archival-plate")
TYPOGRAPHY = _enum(*TYPOGRAPHY_MODES)

LANDSCAPE_TOPOLOGIES = ("constellation", "dual_axis", "strata", "void_stage", "custom_sandbox", "none")
LANDSCAPE_PLACEMENTS = ("curtain", "after_opening", "on_divergence", "collapsible", "none")
PART_LAYOUTS = ("quiet_prose", "marginal_detail", "split_compare", "wide_spread", "stacked_pair")
NODE_TONES = ("primary", "counter", "tension", "boundary", "origin")
EDGE_STYLES = ("tension", "sequence", "contrast", "return", "silent")
EPISTEMIC_KINDS = ("source", "note", "author", "editor", "hypothesis")
ALL_EPISTEMIC_KINDS = ("source", "note", "author", "editor", "reader", "hypothesis")

DECLARATIVE_EXHIBIT_KINDS = (
    "aligned_timelines",
    "negative_space_plate",
    "assemblage_swap",
    "counterfactual_stage",
    "plate_dissection",
    "stratigraphy_layers",
    "spatial_constellation",
    "concept_drift",
)
LIGHTWEIGHT_EXHIBIT_KINDS = ("quote_pair", "plate_focus")
ALL_DECLARATIVE_EXHIBIT_KINDS = (*DECLARATIVE_EXHIBIT_KINDS, *LIGHTWEIGHT_EXHIBIT_KINDS)
EXHIBIT_KINDS = (*ALL_DECLARATIVE_EXHIBIT_KINDS, "custom_sandbox")
BLUEPRINT_EXHIBIT_KINDS = (*EXHIBIT_KINDS, "none")
DRIFT_OPERATIONS = ("anchor", "split", "narrow", "reframe", "collide", "boundary", "return_reread")

SANDBOX_LIMITS = {"html": 24000, "css": 12000, "js": 16000}
UNSAFE_SANDBOX_PATTERNS = (
    ("fetch", re.compile(r"\bfetch\b", re.I)),
    ("XMLHttpRequest", re.compile(r"\bXMLHttpRequest\b", re.I)),
    ("WebSocket", re.compile(r"\bWebSocket\b", re.I)),
    ("EventSource", re.compile(r"\bEventSource\b", re.I)),
    ("sendBeacon", re.compile(r"\bsendBeacon\b", re.I)),
    ("window.open", re.compile(r"\bwindow\s*\.\s*open\b", re.I)),
    ("window.top", re.compile(r"\bwindow\s*\.\s*top\b", re.I)),
    ("window.parent", re.compile(r"\bwindow\s*\.\s*parent\b", re.I)),
    ("parent.", re.compile(r"\bparent\.", re.I)),
    ("top.", re.compile(r"\btop\.", re.I)),
    ("document.cookie", re.compile(r"\bdocument\s*\.\s*cookie\b", re.I)),
    ("localStorage", re.compile(r"\blocalStorage\b", re.I)),
    ("sessionStorage", re.compile(r"\bsessionStorage\b", re.I)),
    ("indexedDB", re.compile(r"\bindexedDB\b", re.I)),
    ("eval(", re.compile(r"\beval\s*\(", re.I)),
    ("new Function", re.compile(r"\bnew\s+Function\b", re.I)),
    ("import(", re.compile(r"\bimport\s*\(", re.I)),
    ("http(s) URL", re.compile(r"https?://", re.I)),
    ("protocol-relative //", re.compile(r"""(?:^|[\s"'(=])//""", re.M)),
    ("<script src>", re.compile(r"<script[^>]+src", re.I)),
    ("<iframe>", re.compile(r"<iframe\b", re.I)),
    ("<object>", re.compile(r"<object\b", re.I)),
    ("<embed>", re.compile(r"<embed\b", re.I)),
    ("<link href>", re.compile(r"<link[^>]+href", re.I)),
)

LANDSCAPE_NODE = obj(
    id=S,
    label=S,
    sublabel=S,
    x=_NUM,
    y=_NUM,
    weight=_INT,
    tone=_enum(*NODE_TONES),
    targetPart=_INT,
    refs=many,
    figure=S,
    epistemicKind=_enum(*EPISTEMIC_KINDS),
)
LANDSCAPE_EDGE = obj(
    **{
        "from": S,
        "to": S,
        "label": S,
        "style": _enum(*EDGE_STYLES),
    }
)
LANDSCAPE_LLM = {
    "type": "object",
    "properties": {
        "topology": _enum(*LANDSCAPE_TOPOLOGIES),
        "title": S,
        "subtitle": S,
        "centralTension": S,
        "nodes": arr(LANDSCAPE_NODE),
        "edges": arr(LANDSCAPE_EDGE),
        "topologySpecJson": S,
        "placement": _enum(*LANDSCAPE_PLACEMENTS),
        "afterPart": {"type": ["integer", "null"]},
    },
    "required": ["topology", "title", "subtitle", "centralTension", "nodes", "edges", "topologySpecJson"],
    "additionalProperties": True,
}
NULLABLE_LANDSCAPE_LLM = {**LANDSCAPE_LLM, "type": ["object", "null"]}
SANDBOX_STATE = obj(id=S, label=S, caption=S)
SANDBOX = obj(
    html=S,
    css=S,
    js=S,
    bindings=obj(refs=many, figures=many),
    states=arr(SANDBOX_STATE),
)
NULLABLE_SANDBOX = {**SANDBOX, "type": ["object", "null"]}

LANDSCAPE = {
    "type": "object",
    "properties": {
        "topology": _enum(*LANDSCAPE_TOPOLOGIES),
        "title": S,
        "subtitle": S,
        "centralTension": S,
        "nodes": arr(LANDSCAPE_NODE),
        "edges": arr(LANDSCAPE_EDGE),
        "tracks": arr(obj(id=S, label=S, tone=_enum(*NODE_TONES), events=arr(obj(id=S, pos=_NUM, label=S, detail=S, targetPart=_INT, ref=S, figure=S, epistemicKind=_enum(*EPISTEMIC_KINDS))))),
        "strata": arr(obj(id=S, depthLabel=S, title=S, summary=S, epistemicKind=_enum(*EPISTEMIC_KINDS), targetPart=_INT, refs=many, figure=S, silence=S)),
        "voidSpans": arr(obj(id=S, label=S, gapText=S, boundaryNote=S, x=_NUM, y=_NUM, w=_NUM, h=_NUM, targetPart=_INT, refs=many, epistemicKind=_enum(*EPISTEMIC_KINDS))),
        "sandbox": NULLABLE_SANDBOX,
        "placement": _enum(*LANDSCAPE_PLACEMENTS),
        "afterPart": {"type": ["integer", "null"]},
    },
    "required": ["topology", "title", "subtitle", "centralTension", "nodes", "edges", "tracks", "strata", "voidSpans", "sandbox"],
    "additionalProperties": True,
}

PROPOSAL = obj(
    id=S,
    title=S,
    metaphor=S,
    topology=_enum(*LANDSCAPE_TOPOLOGIES),
    palette=PALETTE,
    typography=TYPOGRAPHY,
    exhibitKinds=arr(_enum(*BLUEPRINT_EXHIBIT_KINDS)),
    strength=S,
    whyChosenOrRejected=S,
    selected=_BOOL,
)
BLUEPRINT = {
    "type": "object",
    "properties": {
        "partIndex": _INT,
        "kind": _enum(*BLUEPRINT_EXHIBIT_KINDS),
        "focus": S,
        "designPrompt": S,
        "layout": _enum(*PART_LAYOUTS),
        "exhibitJustification": S,
    },
    "required": ["partIndex", "kind", "focus", "designPrompt"],
    "additionalProperties": True,
}
CONCEPTION_LLM = obj(
    centralRelation=S,
    proposals=arr(PROPOSAL),
    palette=PALETTE,
    typography=TYPOGRAPHY,
    landscape=NULLABLE_LANDSCAPE_LLM,
    exhibitBlueprints=arr(BLUEPRINT),
)

EXHIBIT_DECLARATIVE_LLM = obj(
    kind=_enum(*ALL_DECLARATIVE_EXHIBIT_KINDS),
    title=S,
    instruction=S,
    epistemicNote=S,
    payloadJson=S,
)
EXHIBIT_SANDBOX_LLM = obj(
    kind=_enum("custom_sandbox"),
    title=S,
    instruction=S,
    epistemicNote=S,
    sandbox=SANDBOX,
)
EXHIBIT = {
    "type": "object",
    "properties": {
        "kind": _enum(*EXHIBIT_KINDS),
        "title": S,
        "instruction": S,
        "epistemicNote": S,
        "prompt": S,
        "data": {"type": "object", "properties": {}, "required": [], "additionalProperties": True},
        "sandbox": NULLABLE_SANDBOX,
    },
    "required": ["kind", "title", "instruction", "epistemicNote", "data", "sandbox"],
    "additionalProperties": True,
}

ASSET = obj(
    id=S,
    assetName=S,
    caption=S,
    provenance=_enum("generated-illustration"),
    notPrimaryEvidence=_BOOL,
    promptSummary=S,
    refs=many,
)
ASSETS = arr(ASSET)


def require(ok, message):
    """Raise ValueError with a concise message when a contract fails."""
    if not ok:
        raise ValueError(message)


def _matches_type(value, kind):
    if kind == "integer":
        return type(value) is int
    if kind == "number":
        return type(value) in (int, float) and math.isfinite(value)
    if kind == "boolean":
        return type(value) is bool
    if kind == "string":
        return type(value) is str
    if kind == "object":
        return type(value) is dict
    if kind == "array":
        return type(value) is list
    if kind == "null":
        return value is None
    raise ValueError(f"未知 schema 类型 {kind!r}")


def check_shape(value, schema):
    """Validate value against a strict JSON schema subset without external dependencies."""
    kind = schema["type"]
    if isinstance(kind, (list, tuple)):
        require(any(_matches_type(value, k) for k in kind), f"需要 {'/'.join(kind)}")
    else:
        require(_matches_type(value, kind), f"需要 {kind}")
    if "enum" in schema:
        require(value in schema["enum"], "未知枚举值 " + str(value))
    if type(value) is dict and "properties" in schema:
        props = schema["properties"]
        if schema.get("additionalProperties", False) is False:
            require(value.keys() == props.keys(), "字段缺失或多余 " + str(value.keys() ^ props.keys()))
        else:
            missing = sorted(set(schema.get("required", ())) - set(value.keys()))
            require(not missing, "缺少必填字段 " + str(missing))
        for key, spec in props.items():
            if key in value:
                check_shape(value[key], spec)
    elif type(value) is list and "items" in schema:
        for member in value:
            check_shape(member, schema["items"])


def _encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _nonempty(value, label):
    require(isinstance(value, str) and bool(value.strip()), f"{label}不能为空")


def _in_unit_range(value, label, *, allow_zero=True):
    require(type(value) in (int, float) and math.isfinite(value), f"{label}需为有限数字")
    if allow_zero:
        require(0 <= value <= 1, f"{label}需在 0..1 之间")
    else:
        require(0 < value <= 1, f"{label}需在 (0, 1] 之间")


def _in_percent_range(value, label):
    require(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100, f"{label}需在 0..100 之间")


def _allowed_set(items):
    if items is None:
        return set()
    if isinstance(items, dict):
        return set(items.keys())
    return set(items)


def _call_run(run, name, instruction, data, schema, validate, *, salt="", pages=(), plates=(), tier="deep"):
    """Invoke either a Run-like object (.ask) or engine.runner.ask_json cleanly across mock signatures."""
    if run is not None and hasattr(run, "ask"):
        ask_fn = run.ask
        kwargs = {}
        try:
            sig = inspect.signature(ask_fn)
            params = sig.parameters
            accepts_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
            for k, v, always_if_present in (
                ("salt", salt, False),
                ("pages", pages, False),
                ("plates", plates, bool(plates)),
                ("tier", tier, False),
            ):
                if (k in params or accepts_var_kw) and (always_if_present or v or k == "tier"):
                    kwargs[k] = v
        except (ValueError, TypeError):
            if salt:
                kwargs["salt"] = salt
            if pages:
                kwargs["pages"] = pages
            if plates:
                kwargs["plates"] = plates
        try:
            return ask_fn(name, instruction, data, schema, validate, **kwargs)
        except TypeError:
            if "tier" in kwargs:
                kwargs.pop("tier", None)
                return ask_fn(name, instruction, data, schema, validate, **kwargs)
            raise

    from . import runner

    prompt = instruction.strip() + "\n" + (data if isinstance(data, str) else _encode(data))
    cache_dir = getattr(run, "cache", None) if run is not None else None
    packets = bool(getattr(run, "packets", False)) if run is not None else False
    job = getattr(run, "job", None) if run is not None else None
    answer, _stats = runner.ask_json(
        prompt,
        schema,
        tier=tier,
        images=tuple(plates),
        cache_dir=cache_dir,
        validate=validate,
        salt=salt,
        name=name,
        packets=packets,
        job=job,
    )
    return answer


def check_palette(palette):
    """Validate 7-key palette dict with strict #rrggbb hex values."""
    check_shape(palette, PALETTE)
    for key in PALETTE_KEYS:
        require(bool(HEX_COLOR_RE.fullmatch(palette[key])), f"配色 {key} 需为严格 #rrggbb 格式")
    require(palette["paper"].lower() != palette["ink"].lower(), "纸面底色与主墨色不能相同")


def check_typography(typography):
    """Validate typography against allowed editorial families."""
    check_shape(typography, TYPOGRAPHY)


def _check_sandbox_safety_and_limits(sandbox):
    require(isinstance(sandbox, dict), "sandbox 需为对象")
    allowed_keys = {"html", "css", "js", "bindings", "states"}
    extra_keys = set(sandbox.keys()) - allowed_keys - {"epistemicNote"}
    missing_keys = allowed_keys - set(sandbox.keys())
    require(not extra_keys and not missing_keys, f"sandbox 字段不合法: 缺 {missing_keys}, 多 {extra_keys}")

    for field, limit in SANDBOX_LIMITS.items():
        val = sandbox[field]
        require(isinstance(val, str), f"sandbox.{field} 需为字符串")
        require(len(val) <= limit and len(val.encode("utf-8")) <= limit, f"sandbox.{field} 超出 {limit} 字符/字节上限")

    require(bool(sandbox["html"].strip()), "sandbox.html 不能为空")
    combined = "\n".join((sandbox["html"], sandbox["css"], sandbox["js"]))
    for label, pattern in UNSAFE_SANDBOX_PATTERNS:
        require(not pattern.search(combined), f"sandbox 包含禁止的安全模式: {label}")


def validate_sandbox_exhibit(sandbox, allowed_refs, allowed_figures, *, epistemic_note=None):
    """Strictly validate a custom HTML/CSS/JS sandbox exhibit against XSS, network, storage, and ref boundaries."""
    _check_sandbox_safety_and_limits(sandbox)
    refs_set = _allowed_set(allowed_refs)
    figs_set = _allowed_set(allowed_figures)

    bindings = sandbox["bindings"]
    check_shape(bindings, obj(refs=many, figures=many))
    require(set(bindings["refs"]) <= refs_set, f"sandbox.bindings.refs 包含未授权编号: {set(bindings['refs']) - refs_set}")
    require(
        set(bindings["figures"]) <= figs_set,
        f"sandbox.bindings.figures 包含未授权图版: {set(bindings['figures']) - figs_set}",
    )

    states = sandbox["states"]
    require(isinstance(states, list) and len(states) >= 1, "sandbox.states 至少需要 1 个可切换状态")
    seen_ids = set()
    for state in states:
        check_shape(state, SANDBOX_STATE)
        _nonempty(state["id"], "sandbox state.id")
        _nonempty(state["label"], "sandbox state.label")
        _nonempty(state["caption"], "sandbox state.caption")
        require(state["id"] not in seen_ids, f"sandbox state.id 重复: {state['id']}")
        seen_ids.add(state["id"])

    if epistemic_note is not None:
        _nonempty(epistemic_note, "epistemicNote")
    elif "epistemicNote" in sandbox:
        _nonempty(sandbox["epistemicNote"], "sandbox.epistemicNote")


def _verify_nested_provenance(node, refs_set, figs_set, *, parts_count=None, path="root"):
    """Recursively ensure every nested ref/refs/figure/figures/targetPart obeys allowed sets."""
    if isinstance(node, list):
        for idx, item in enumerate(node):
            _verify_nested_provenance(item, refs_set, figs_set, parts_count=parts_count, path=f"{path}[{idx}]")
        return
    if not isinstance(node, dict):
        return
    for key, val in node.items():
        cur = f"{path}.{key}"
        if key == "ref":
            require(isinstance(val, str), f"{cur} 需为字符串")
            if val:
                require(val in refs_set, f"{cur} 引用了未列出的依据 {val}")
        elif key == "refs":
            require(isinstance(val, list) and all(isinstance(r, str) for r in val), f"{cur} 需为字符串数组")
            bad = set(val) - refs_set
            require(not bad, f"{cur} 包含未列出的依据 {sorted(bad)}")
        elif key == "figure":
            require(isinstance(val, str), f"{cur} 需为字符串")
            if val:
                require(val in figs_set, f"{cur} 引用了未列出的图版 {val}")
        elif key == "figures":
            require(isinstance(val, list) and all(isinstance(f, str) for f in val), f"{cur} 需为字符串数组")
            bad = set(val) - figs_set
            require(not bad, f"{cur} 包含未列出的图版 {sorted(bad)}")
        elif key == "targetPart" and parts_count is not None and type(val) is int:
            require(1 <= val <= parts_count, f"{cur} 超出步骤范围 1..{parts_count}")
        if isinstance(val, (dict, list)):
            _verify_nested_provenance(val, refs_set, figs_set, parts_count=parts_count, path=cur)


def _layer_claims(node, path=""):
    if isinstance(node, dict):
        claimed = node.get("epistemicKind") or node.get("voice")
        if isinstance(claimed, str):
            refs = [node["ref"]] if isinstance(node.get("ref"), str) and node["ref"] else []
            refs += [r for r in node.get("refs", []) if isinstance(r, str)]
            yield path, claimed, refs
        for key, value in node.items():
            yield from _layer_claims(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _layer_claims(value, f"{path}[{i}]")


def check_layer_claims(node, references, field="content"):
    """Generated items may not raise their own standing above what they cite.

    "source" needs at least one cited source passage. "note" or "author" cannot rest only on
    passages from the reader's own analysis. Items without resolvable refs are left to the
    schema checks that already require refs where needed.
    """
    for path, claimed, refs in _layer_claims(node, field):
        rows = [references[r] for r in refs if r in references]
        if not rows:
            continue
        if claimed == "source":
            require(any(r.get("kind") == "source" for r in rows), f"{path} 标为原文，但所引依据中没有原文")
        if claimed in ("note", "author"):
            require(not all(r.get("layer") == "reader" for r in rows), f"{path} 标为{claimed}，但依据只有读者自己的分析")


def _require_ref_unless_hypothesis(ref_val, epistemic_kind, refs_set, field):
    require(isinstance(ref_val, str), f"{field} 需为字符串")
    if ref_val:
        require(ref_val in refs_set, f"{field} 包含未列出依据 {ref_val}")
    else:
        require(epistemic_kind == "hypothesis", f"{field} 在非 hypothesis 层级下不能为空")


def _normalize_landscape(raw):
    """Parse topologySpecJson if present into canonical LANDSCAPE dict (or None when omitted)."""
    if raw is None:
        return None
    out = deepcopy(raw)
    spec_raw = out.pop("topologySpecJson", None)
    spec = {}
    if spec_raw is not None:
        require(isinstance(spec_raw, str), "topologySpecJson 需为 JSON 字符串")
        if spec_raw.strip():
            try:
                spec = json.loads(spec_raw)
            except ValueError as exc:
                raise ValueError(f"topologySpecJson 不是合法 JSON: {exc}") from exc
            require(isinstance(spec, dict), "topologySpecJson 解析结果需为对象")
    out.setdefault("tracks", spec.get("tracks", []))
    out.setdefault("strata", spec.get("strata", []))
    out.setdefault("voidSpans", spec.get("voidSpans", []))
    if "sandbox" not in out:
        out["sandbox"] = spec.get("sandbox", None)
    if "placement" not in out and "placement" in spec:
        out["placement"] = spec["placement"]
    if "afterPart" not in out and "afterPart" in spec:
        out["afterPart"] = spec["afterPart"]
    return out


def _check_landscape_tracks(tracks, refs_set, figs_set, parts_count):
    require(isinstance(tracks, list), "landscape.tracks 需为列表")
    seen_tracks = set()
    for tr in tracks:
        require(isinstance(tr, dict), "track 需为对象")
        _nonempty(tr.get("id"), "track.id")
        require(tr["id"] not in seen_tracks, f"track.id 重复: {tr['id']}")
        seen_tracks.add(tr["id"])
        _nonempty(tr.get("label"), "track.label")
        if "tone" in tr:
            require(tr["tone"] in NODE_TONES, f"track.tone 无效: {tr['tone']}")
        events = tr.get("events", tr.get("items", []))
        require(isinstance(events, list), "track.events 需为列表")
        for ev in events:
            require(isinstance(ev, dict), "track event 需为对象")
            _nonempty(ev.get("label"), "track event.label")
            if "pos" in ev:
                _in_percent_range(ev["pos"], "track event.pos")
            if "epistemicKind" in ev:
                require(ev["epistemicKind"] in ALL_EPISTEMIC_KINDS, "track event.epistemicKind 无效")
            if "ref" in ev:
                _require_ref_unless_hypothesis(
                    ev["ref"], ev.get("epistemicKind", "source"), refs_set, "track event.ref"
                )
            if "figure" in ev and ev["figure"]:
                require(ev["figure"] in figs_set, f"track event.figure 无效: {ev['figure']}")
            if "targetPart" in ev and parts_count is not None:
                require(type(ev["targetPart"]) is int and 1 <= ev["targetPart"] <= parts_count, "track event.targetPart 越界")


def _check_landscape_strata(strata, parts_count):
    require(isinstance(strata, list), "landscape.strata 需为列表")
    seen = set()
    for layer in strata:
        require(isinstance(layer, dict), "stratum 需为对象")
        _nonempty(layer.get("id"), "stratum.id")
        require(layer["id"] not in seen, f"stratum.id 重复: {layer['id']}")
        seen.add(layer["id"])
        _nonempty(layer.get("title"), "stratum.title")
        if "epistemicKind" in layer:
            require(layer["epistemicKind"] in ALL_EPISTEMIC_KINDS, "stratum.epistemicKind 无效")
        if "targetPart" in layer and parts_count is not None:
            require(type(layer["targetPart"]) is int and 1 <= layer["targetPart"] <= parts_count, "stratum.targetPart 越界")


def _check_landscape_void_spans(void_spans, parts_count):
    require(isinstance(void_spans, list), "landscape.voidSpans 需为列表")
    seen = set()
    for span in void_spans:
        require(isinstance(span, dict), "voidSpan 需为对象")
        _nonempty(span.get("id"), "voidSpan.id")
        require(span["id"] not in seen, f"voidSpan.id 重复: {span['id']}")
        seen.add(span["id"])
        _nonempty(span.get("label"), "voidSpan.label")
        for coord in ("x", "y", "w", "h"):
            if coord in span:
                _in_percent_range(span[coord], f"voidSpan.{coord}")
        if "epistemicKind" in span:
            require(span["epistemicKind"] in ALL_EPISTEMIC_KINDS, "voidSpan.epistemicKind 无效")
        if "targetPart" in span and parts_count is not None:
            require(type(span["targetPart"]) is int and 1 <= span["targetPart"] <= parts_count, "voidSpan.targetPart 越界")


def check_landscape(landscape, parts_count, allowed_refs, allowed_figures):
    """Validate a MacroLandscape object (or None), its topology specifics, optional placement, and provenance."""
    if landscape is None:
        return
    require(isinstance(landscape, dict), "landscape 需为对象或 None")
    if "topologySpecJson" in landscape and not ({"tracks", "strata", "voidSpans", "sandbox"} <= landscape.keys()):
        landscape = _normalize_landscape(landscape)
    required_keys = {"topology", "title", "subtitle", "centralTension", "nodes", "edges", "tracks", "strata", "voidSpans", "sandbox"}
    optional_keys = {"placement", "afterPart"}
    missing = required_keys - landscape.keys()
    extra = landscape.keys() - (required_keys | optional_keys)
    require(not missing and not extra, f"landscape 字段缺失或多余: 缺 {sorted(missing)}, 多 {sorted(extra)}")
    require(landscape["topology"] in LANDSCAPE_TOPOLOGIES, f"未知 landscape topology: {landscape['topology']}")
    if "placement" in landscape and landscape["placement"] is not None:
        require(landscape["placement"] in LANDSCAPE_PLACEMENTS, f"未知 landscape.placement: {landscape['placement']}")
    if "afterPart" in landscape and landscape["afterPart"] is not None:
        ap = landscape["afterPart"]
        require(type(ap) is int, "landscape.afterPart 需为整数")
        if parts_count is not None:
            require(1 <= ap <= parts_count, f"landscape.afterPart 需在 1..{parts_count}")
        else:
            require(ap >= 1, "landscape.afterPart 需 >= 1")
    if landscape["topology"] == "none":
        require(isinstance(landscape["title"], str), "landscape.title 需为字符串")
        require(isinstance(landscape["subtitle"], str), "landscape.subtitle 需为字符串")
        require(isinstance(landscape["centralTension"], str), "landscape.centralTension 需为字符串")
    else:
        _nonempty(landscape["title"], "landscape.title")
        require(isinstance(landscape["subtitle"], str), "landscape.subtitle 需为字符串")
        _nonempty(landscape["centralTension"], "landscape.centralTension")

    refs_set = _allowed_set(allowed_refs)
    figs_set = _allowed_set(allowed_figures)
    require(isinstance(landscape["nodes"], list), "landscape.nodes 需为数组")
    require(isinstance(landscape["edges"], list), "landscape.edges 需为数组")
    if landscape["topology"] not in ("custom_sandbox", "none"):
        require(len(landscape["nodes"]) >= 1, "landscape 至少需要 1 个节点")

    node_ids = set()
    for node in landscape["nodes"]:
        check_shape(node, LANDSCAPE_NODE)
        _nonempty(node["id"], "node.id")
        require(node["id"] not in node_ids, f"node.id 重复: {node['id']}")
        node_ids.add(node["id"])
        _nonempty(node["label"], "node.label")
        _in_percent_range(node["x"], f"node {node['id']}.x")
        _in_percent_range(node["y"], f"node {node['id']}.y")
        require(1 <= node["weight"] <= 5, f"node {node['id']}.weight 需在 1..5")
        if parts_count is not None:
            require(1 <= node["targetPart"] <= parts_count, f"node {node['id']}.targetPart 越界")
        else:
            require(node["targetPart"] >= 1, f"node {node['id']}.targetPart 需 >= 1")
        require(set(node["refs"]) <= refs_set, f"node {node['id']}.refs 含未授权依据: {set(node['refs']) - refs_set}")
        require(not node["figure"] or node["figure"] in figs_set, f"node {node['id']}.figure 未列出: {node['figure']}")

    for edge in landscape["edges"]:
        check_shape(edge, LANDSCAPE_EDGE)
        require(edge["from"] in node_ids and edge["to"] in node_ids, "edge 端点必须存在")
        require(edge["from"] != edge["to"], "edge 不能自环")

    _check_landscape_tracks(landscape["tracks"], refs_set, figs_set, parts_count)
    _check_landscape_strata(landscape["strata"], parts_count)
    _check_landscape_void_spans(landscape["voidSpans"], parts_count)

    if landscape["topology"] == "custom_sandbox":
        require(isinstance(landscape["sandbox"], dict), "custom_sandbox 拓扑必须提供 sandbox")
        validate_sandbox_exhibit(
            landscape["sandbox"], refs_set, figs_set, epistemic_note=landscape["centralTension"]
        )
    else:
        require(landscape["sandbox"] is None, "非 custom_sandbox 拓扑的 sandbox 应为 None")

    _verify_nested_provenance(landscape, refs_set, figs_set, parts_count=parts_count, path="landscape")


def _check_aligned_timelines(data, refs_set, figs_set):
    check_shape(
        data,
        obj(
            tracks=arr(
                obj(
                    id=S,
                    label=S,
                    tone=_enum(*NODE_TONES),
                    events=arr(
                        obj(
                            id=S,
                            pos=_NUM,
                            label=S,
                            detail=S,
                            ref=S,
                            figure=S,
                            epistemicKind=_enum(*ALL_EPISTEMIC_KINDS),
                        )
                    ),
                )
            ),
            alignments=arr(
                obj(fromTrack=S, fromEvent=S, toTrack=S, toEvent=S, relation=S, note=S)
            ),
        ),
    )
    require(len(data["tracks"]) >= 2, "aligned_timelines 至少需要 2 条轨道")
    track_events = {}
    for track in data["tracks"]:
        _nonempty(track["id"], "track.id")
        _nonempty(track["label"], "track.label")
        require(track["id"] not in track_events, f"track.id 重复: {track['id']}")
        require(len(track["events"]) >= 1, f"轨道 {track['id']} 至少需 1 个事件")
        ev_ids = set()
        for ev in track["events"]:
            _nonempty(ev["id"], "event.id")
            _nonempty(ev["label"], "event.label")
            require(ev["id"] not in ev_ids, f"事件 id 重复: {ev['id']}")
            ev_ids.add(ev["id"])
            _in_percent_range(ev["pos"], f"event {ev['id']}.pos")
            _require_ref_unless_hypothesis(ev["ref"], ev["epistemicKind"], refs_set, f"event {ev['id']}.ref")
            require(not ev["figure"] or ev["figure"] in figs_set, f"event {ev['id']}.figure 无效")
        track_events[track["id"]] = ev_ids
    for al in data["alignments"]:
        require(al["fromTrack"] in track_events and al["toTrack"] in track_events, "alignment 引用不存在的轨道")
        require(
            al["fromEvent"] in track_events[al["fromTrack"]] and al["toEvent"] in track_events[al["toTrack"]],
            "alignment 引用不存在的事件",
        )
        _nonempty(al["relation"], "alignment.relation")


def _check_negative_space_plate(data, refs_set, _figs_set):
    check_shape(
        data,
        obj(
            lines=arr(
                obj(
                    id=S,
                    text=S,
                    gaps=arr(
                        obj(
                            id=S,
                            placeholder=S,
                            reveal=S,
                            epistemicKind=_enum(*ALL_EPISTEMIC_KINDS),
                            ref=S,
                            note=S,
                        )
                    ),
                )
            ),
            states=arr(obj(id=S, label=S, revealedGapIds=many, caption=S)),
        ),
    )
    require(len(data["lines"]) >= 1, "negative_space_plate 至少需要 1 行")
    require(len(data["states"]) >= 1, "negative_space_plate 至少需要 1 个状态")
    line_ids = set()
    gap_ids = set()
    for line in data["lines"]:
        _nonempty(line["id"], "line.id")
        _nonempty(line["text"], "line.text")
        require(line["id"] not in line_ids, f"line.id 重复: {line['id']}")
        line_ids.add(line["id"])
        for gap in line["gaps"]:
            _nonempty(gap["id"], "gap.id")
            _nonempty(gap["placeholder"], "gap.placeholder")
            require(gap["id"] not in gap_ids, f"gap.id 重复: {gap['id']}")
            gap_ids.add(gap["id"])
            _require_ref_unless_hypothesis(gap["ref"], gap["epistemicKind"], refs_set, f"gap {gap['id']}.ref")
    require(len(gap_ids) >= 1, "negative_space_plate 至少需有 1 个留空位")
    state_ids = set()
    for st in data["states"]:
        _nonempty(st["id"], "state.id")
        _nonempty(st["label"], "state.label")
        _nonempty(st["caption"], "state.caption")
        require(st["id"] not in state_ids, f"state.id 重复: {st['id']}")
        state_ids.add(st["id"])
        require(set(st["revealedGapIds"]) <= gap_ids, "revealedGapIds 包含不存在的留空 id")


def _check_assemblage_swap(data, refs_set, figs_set):
    check_shape(
        data,
        obj(
            anchor=obj(id=S, label=S, detail=S, ref=S, figure=S),
            contexts=arr(
                obj(
                    id=S,
                    label=S,
                    caption=S,
                    claimShift=S,
                    neighbors=arr(
                        obj(
                            label=S,
                            role=S,
                            epistemicKind=_enum(*ALL_EPISTEMIC_KINDS),
                            ref=S,
                            figure=S,
                        )
                    ),
                    boundary=S,
                )
            ),
        ),
    )
    anchor = data["anchor"]
    _nonempty(anchor["id"], "anchor.id")
    _nonempty(anchor["label"], "anchor.label")
    require(anchor["ref"] in refs_set, f"anchor.ref 未在允许依据中: {anchor['ref']}")
    require(not anchor["figure"] or anchor["figure"] in figs_set, "anchor.figure 无效")
    require(len(data["contexts"]) >= 2, "assemblage_swap 至少需要 2 个可切换语境")
    ctx_ids = set()
    for ctx in data["contexts"]:
        _nonempty(ctx["id"], "context.id")
        _nonempty(ctx["label"], "context.label")
        _nonempty(ctx["caption"], "context.caption")
        _nonempty(ctx["claimShift"], "context.claimShift")
        require(ctx["id"] not in ctx_ids, f"context.id 重复: {ctx['id']}")
        ctx_ids.add(ctx["id"])
        require(len(ctx["neighbors"]) >= 1, f"语境 {ctx['id']} 至少需要 1 个相邻项")
        for nb in ctx["neighbors"]:
            _nonempty(nb["label"], "neighbor.label")
            _nonempty(nb["role"], "neighbor.role")
            _require_ref_unless_hypothesis(nb["ref"], nb["epistemicKind"], refs_set, "neighbor.ref")
            require(not nb["figure"] or nb["figure"] in figs_set, "neighbor.figure 无效")


def _check_counterfactual_stage(data, _refs_set, _figs_set):
    allowed_mark_tones = (*NODE_TONES, "material", "relation", "unknown")
    check_shape(
        data,
        obj(
            marks=arr(obj(id=S, label=S, tone=_enum(*allowed_mark_tones))),
            scenarios=arr(
                obj(
                    id=S,
                    label=S,
                    caption=S,
                    epistemicKind=_enum(*ALL_EPISTEMIC_KINDS),
                    marks=arr(obj(id=S, x=_NUM, y=_NUM)),
                    links=arr(obj(**{"from": S, "to": S, "label": S, "kind": S})),
                    testNeeded=S,
                )
            ),
        ),
    )
    mark_ids = set()
    for mark in data["marks"]:
        _nonempty(mark["id"], "mark.id")
        _nonempty(mark["label"], "mark.label")
        require(mark["id"] not in mark_ids, f"mark.id 重复: {mark['id']}")
        mark_ids.add(mark["id"])
    require(len(mark_ids) >= 2, "counterfactual_stage 至少需要 2 个对象 mark")
    require(len(data["scenarios"]) >= 2, "counterfactual_stage 至少需要 2 个情景")
    sc_ids = set()
    for sc in data["scenarios"]:
        _nonempty(sc["id"], "scenario.id")
        _nonempty(sc["label"], "scenario.label")
        _nonempty(sc["caption"], "scenario.caption")
        _nonempty(sc["testNeeded"], "scenario.testNeeded")
        require(sc["id"] not in sc_ids, f"scenario.id 重复: {sc['id']}")
        sc_ids.add(sc["id"])
        visible = set()
        for pt in sc["marks"]:
            require(pt["id"] in mark_ids and pt["id"] not in visible, f"scenario mark id 无效或重复: {pt['id']}")
            visible.add(pt["id"])
            _in_percent_range(pt["x"], f"scenario {sc['id']} mark {pt['id']}.x")
            _in_percent_range(pt["y"], f"scenario {sc['id']} mark {pt['id']}.y")
        require(len(visible) >= 1, "scenario 至少需显示 1 个对象")
        for lnk in sc["links"]:
            require(
                lnk["from"] in visible and lnk["to"] in visible and lnk["from"] != lnk["to"],
                "scenario link 端点需为当前可见且不同的对象",
            )
            _nonempty(lnk["kind"], "scenario link.kind")


def _check_plate_dissection(data, refs_set, figs_set):
    check_shape(
        data,
        obj(
            figure=S,
            caption=S,
            hotspots=arr(
                obj(
                    id=S,
                    label=S,
                    x=_NUM,
                    y=_NUM,
                    w=_NUM,
                    h=_NUM,
                    observation=S,
                    tension=S,
                    ref=S,
                    epistemicKind=_enum(*ALL_EPISTEMIC_KINDS),
                )
            ),
        ),
    )
    require(data["figure"] and data["figure"] in figs_set, f"plate_dissection.figure 无效: {data['figure']}")
    _nonempty(data["caption"], "plate_dissection.caption")
    require(len(data["hotspots"]) >= 1, "plate_dissection 至少需要 1 个局部框选 hotspot")
    seen = set()
    for spot in data["hotspots"]:
        _nonempty(spot["id"], "hotspot.id")
        _nonempty(spot["label"], "hotspot.label")
        _nonempty(spot["observation"], "hotspot.observation")
        require(spot["id"] not in seen, f"hotspot.id 重复: {spot['id']}")
        seen.add(spot["id"])
        _in_unit_range(spot["x"], f"hotspot {spot['id']}.x", allow_zero=True)
        _in_unit_range(spot["y"], f"hotspot {spot['id']}.y", allow_zero=True)
        _in_unit_range(spot["w"], f"hotspot {spot['id']}.w", allow_zero=False)
        _in_unit_range(spot["h"], f"hotspot {spot['id']}.h", allow_zero=False)
        require(spot["x"] + spot["w"] <= 1.0, f"hotspot {spot['id']} x+w 超出 1.0")
        require(spot["y"] + spot["h"] <= 1.0, f"hotspot {spot['id']} y+h 超出 1.0")
        _require_ref_unless_hypothesis(spot["ref"], spot["epistemicKind"], refs_set, f"hotspot {spot['id']}.ref")


def _check_stratigraphy_layers(data, refs_set, _figs_set):
    check_shape(
        data,
        obj(
            layers=arr(
                obj(
                    id=S,
                    depthLabel=S,
                    title=S,
                    epistemicKind=_enum(*ALL_EPISTEMIC_KINDS),
                    summary=S,
                    items=arr(obj(label=S, detail=S, ref=S)),
                    silence=S,
                )
            )
        ),
    )
    require(len(data["layers"]) >= 2, "stratigraphy_layers 至少需要 2 层")
    seen = set()
    for layer in data["layers"]:
        _nonempty(layer["id"], "layer.id")
        _nonempty(layer["depthLabel"], "layer.depthLabel")
        _nonempty(layer["title"], "layer.title")
        _nonempty(layer["summary"], "layer.summary")
        require(layer["id"] not in seen, f"layer.id 重复: {layer['id']}")
        seen.add(layer["id"])
        for item in layer["items"]:
            _nonempty(item["label"], "layer item.label")
            _require_ref_unless_hypothesis(item["ref"], layer["epistemicKind"], refs_set, "layer item.ref")


def _check_spatial_constellation(data, refs_set, figs_set):
    check_shape(
        data,
        obj(
            items=arr(obj(id=S, label=S, detail=S, ref=S, figure=S)),
            views=arr(
                obj(
                    label=S,
                    result=S,
                    groups=arr(obj(label=S, entries=arr(obj(item=S, reading=S)))),
                    links=arr(obj(**{"from": S, "to": S, "label": S})),
                )
            ),
        ),
    )
    require(len(data["items"]) >= 2, "spatial_constellation 至少需要 2 个对象")
    require(len(data["views"]) >= 2, "spatial_constellation 至少需要 2 个可切换视图")
    item_ids = set()
    for item in data["items"]:
        _nonempty(item["id"], "item.id")
        _nonempty(item["label"], "item.label")
        require(item["id"] not in item_ids, f"item.id 重复: {item['id']}")
        item_ids.add(item["id"])
        require(item["ref"] in refs_set, f"item {item['id']}.ref 无效: {item['ref']}")
        require(not item["figure"] or item["figure"] in figs_set, f"item {item['id']}.figure 无效")
    signatures = set()
    for view in data["views"]:
        _nonempty(view["label"], "view.label")
        _nonempty(view["result"], "view.result")
        require(len(view["groups"]) >= 1, "view 至少需要 1 个分组")
        visible = []
        for grp in view["groups"]:
            _nonempty(grp["label"], "group.label")
            for entry in grp["entries"]:
                visible.append(entry["item"])
                _nonempty(entry["reading"], "entry.reading")
        visible_set = set(visible)
        require(visible and visible_set <= item_ids and len(visible) == len(visible_set), "view 内对象需有效且不重复")
        for lnk in view["links"]:
            require(
                lnk["from"] in visible_set and lnk["to"] in visible_set and lnk["from"] != lnk["to"],
                "view link 端点需当前可见且不同",
            )
        signatures.add(digest([view["groups"], view["links"]]))
    require(len(signatures) >= 2, "spatial_constellation 视图之间需有实质编排差异")


def _check_concept_drift(data, refs_set, _figs_set):
    check_shape(
        data,
        obj(
            concept=S,
            stops=arr(
                obj(
                    id=S,
                    workId=S,
                    workTitle=S,
                    operation=_enum(*DRIFT_OPERATIONS),
                    meaning=S,
                    excerpt=S,
                    ref=S,
                    tension=S,
                    epistemicKind=_enum(*ALL_EPISTEMIC_KINDS),
                )
            ),
        ),
    )
    _nonempty(data["concept"], "concept_drift.concept")
    require(len(data["stops"]) >= 2, "concept_drift 至少需要 2 个停靠站")
    seen = set()
    for stop in data["stops"]:
        _nonempty(stop["id"], "stop.id")
        _nonempty(stop["workId"], "stop.workId")
        _nonempty(stop["workTitle"], "stop.workTitle")
        _nonempty(stop["meaning"], "stop.meaning")
        require(stop["id"] not in seen, f"stop.id 重复: {stop['id']}")
        seen.add(stop["id"])
        _require_ref_unless_hypothesis(stop["ref"], stop["epistemicKind"], refs_set, f"stop {stop['id']}.ref")


def _check_quote_pair(data, refs_set, _figs_set):
    side_schema = obj(
        label=S,
        excerpt=S,
        ref=S,
        epistemicKind=_enum(*ALL_EPISTEMIC_KINDS),
    )
    check_shape(
        data,
        obj(
            pairs=arr(
                obj(
                    id=S,
                    focusWord=S,
                    contrast=S,
                    left=side_schema,
                    right=side_schema,
                )
            )
        ),
    )
    require(len(data["pairs"]) >= 1, "quote_pair 至少需要 1 组并读原句")
    seen = set()
    for pair in data["pairs"]:
        _nonempty(pair["id"], "pair.id")
        require(pair["id"] not in seen, f"pair.id 重复: {pair['id']}")
        seen.add(pair["id"])
        _nonempty(pair["contrast"], "pair.contrast")
        for side_name in ("left", "right"):
            side = pair[side_name]
            _nonempty(side["label"], f"pair {pair['id']}.{side_name}.label")
            _nonempty(side["excerpt"], f"pair {pair['id']}.{side_name}.excerpt")
            _require_ref_unless_hypothesis(
                side["ref"], side["epistemicKind"], refs_set, f"pair {pair['id']}.{side_name}.ref"
            )


def _check_plate_focus(data, refs_set, figs_set):
    require(isinstance(data, dict), "plate_focus.data 需为对象")
    expected = {"figure", "caption", "callouts"}
    require(data.keys() == expected, f"plate_focus.data 字段缺失或多余: {data.keys() ^ expected}")
    require(isinstance(data["figure"], str) and data["figure"] in figs_set, f"plate_focus.figure 无效: {data.get('figure')}")
    _nonempty(data["caption"], "plate_focus.caption")
    callouts = data["callouts"]
    require(isinstance(callouts, list) and len(callouts) >= 1, "plate_focus 至少需要 1 个局部要点 callout")
    seen = set()
    for co in callouts:
        require(isinstance(co, dict), "callout 需为对象")
        req_keys = {"id", "label", "detail", "ref", "epistemicKind"}
        extra = co.keys() - (req_keys | {"box"})
        missing = req_keys - co.keys()
        require(not missing and not extra, f"plate_focus callout 字段不合法: 缺 {sorted(missing)}, 多 {sorted(extra)}")
        _nonempty(co["id"], "callout.id")
        require(co["id"] not in seen, f"callout.id 重复: {co['id']}")
        seen.add(co["id"])
        _nonempty(co["label"], "callout.label")
        _nonempty(co["detail"], "callout.detail")
        require(co["epistemicKind"] in ALL_EPISTEMIC_KINDS, "callout.epistemicKind 无效")
        _require_ref_unless_hypothesis(co["ref"], co["epistemicKind"], refs_set, f"callout {co['id']}.ref")
        if "box" in co and co["box"] is not None:
            box = co["box"]
            require(isinstance(box, list) and len(box) == 4, f"callout {co['id']}.box 需为 4 元数组")
            bx, by, bw, bh = box
            _in_unit_range(bx, f"callout {co['id']}.box[0]", allow_zero=True)
            _in_unit_range(by, f"callout {co['id']}.box[1]", allow_zero=True)
            _in_unit_range(bw, f"callout {co['id']}.box[2]", allow_zero=False)
            _in_unit_range(bh, f"callout {co['id']}.box[3]", allow_zero=False)
            require(bx + bw <= 1.0, f"callout {co['id']}.box x+w 超出 1.0")
            require(by + bh <= 1.0, f"callout {co['id']}.box y+h 超出 1.0")


_PRIMITIVE_CHECKERS = {
    "aligned_timelines": _check_aligned_timelines,
    "negative_space_plate": _check_negative_space_plate,
    "assemblage_swap": _check_assemblage_swap,
    "counterfactual_stage": _check_counterfactual_stage,
    "plate_dissection": _check_plate_dissection,
    "stratigraphy_layers": _check_stratigraphy_layers,
    "spatial_constellation": _check_spatial_constellation,
    "concept_drift": _check_concept_drift,
    "quote_pair": _check_quote_pair,
    "plate_focus": _check_plate_focus,
}


def check_exhibit(exhibit, allowed_refs, allowed_figures):
    """Validate an exhibit dict (or None) across all declarative/lightweight primitives or custom_sandbox."""
    if exhibit is None:
        return
    require(isinstance(exhibit, dict), "exhibit 需为对象或 None")
    if ("payloadJson" in exhibit or exhibit.get("kind") == "custom_sandbox") and "data" not in exhibit:
        exhibit = _normalize_exhibit(exhibit)
    required_keys = {"kind", "title", "instruction", "epistemicNote", "data", "sandbox"}
    optional_keys = {"prompt"}
    missing = required_keys - exhibit.keys()
    extra = exhibit.keys() - (required_keys | optional_keys)
    require(not missing and not extra, f"exhibit 字段缺失或多余: 缺 {sorted(missing)}, 多 {sorted(extra)}")
    kind = exhibit["kind"]
    require(kind in EXHIBIT_KINDS, f"未知 exhibit.kind: {kind}")
    _nonempty(exhibit["title"], "exhibit.title")
    require(isinstance(exhibit["instruction"], str), "exhibit.instruction 需为字符串")
    if "prompt" in exhibit:
        require(isinstance(exhibit["prompt"], str), "exhibit.prompt 需为字符串")
    has_prompt = isinstance(exhibit.get("prompt"), str) and bool(exhibit["prompt"].strip())
    if kind not in LIGHTWEIGHT_EXHIBIT_KINDS and not has_prompt:
        _nonempty(exhibit["instruction"], "exhibit.instruction")
    _nonempty(exhibit["epistemicNote"], "exhibit.epistemicNote")
    require(isinstance(exhibit["data"], dict), "exhibit.data 需为对象")

    refs_set = _allowed_set(allowed_refs)
    figs_set = _allowed_set(allowed_figures)
    if kind == "custom_sandbox":
        require(isinstance(exhibit["sandbox"], dict), "custom_sandbox 必须提供 sandbox 对象")
        validate_sandbox_exhibit(exhibit["sandbox"], refs_set, figs_set, epistemic_note=exhibit["epistemicNote"])
    else:
        require(exhibit["sandbox"] is None, "声明式 exhibit 的 sandbox 必须为 None")
        _PRIMITIVE_CHECKERS[kind](exhibit["data"], refs_set, figs_set)

    _verify_nested_provenance(exhibit, refs_set, figs_set, path=f"exhibit({kind})")


def check_assets(assets, allowed_refs):
    """Validate optional generated illustration assets with explicit non-primary provenance flags."""
    require(isinstance(assets, list), "assets 需为数组")
    refs_set = _allowed_set(allowed_refs)
    seen = set()
    for asset in assets:
        check_shape(asset, ASSET)
        require(bool(SAFE_ID_RE.fullmatch(asset["id"])) and asset["id"] not in seen, f"asset.id 非法或重复: {asset['id']}")
        seen.add(asset["id"])
        require(bool(SAFE_FILENAME_RE.fullmatch(asset["assetName"])), f"asset.assetName 非法: {asset['assetName']}")
        _nonempty(asset["caption"], "asset.caption")
        _nonempty(asset["promptSummary"], "asset.promptSummary")
        require(asset["provenance"] == "generated-illustration", "asset.provenance 必须为 generated-illustration")
        require(asset["notPrimaryEvidence"] is True, "asset.notPrimaryEvidence 必须严格为 True")
        bad_refs = set(asset["refs"]) - refs_set
        require(not bad_refs, f"asset.refs 含未授权依据: {sorted(bad_refs)}")


def check_conception(conception, parts_count, allowed_refs, allowed_figures):
    """Validate a complete visual conception structure returned by conceive_visual_system."""
    require(isinstance(conception, dict), "conception 需为对象")
    expected = {"centralRelation", "proposals", "palette", "typography", "landscape", "exhibitBlueprints"}
    require(conception.keys() == expected, f"conception 字段缺失或多余: {conception.keys() ^ expected}")
    _nonempty(conception["centralRelation"], "centralRelation")

    proposals = conception["proposals"]
    require(isinstance(proposals, list) and 2 <= len(proposals) <= 3, "proposals 需提供 2–3 个差异方案")
    seen_ids = set()
    selected = []
    rejected = []
    topologies = set()
    for prop in proposals:
        check_shape(prop, PROPOSAL)
        _nonempty(prop["id"], "proposal.id")
        require(prop["id"] not in seen_ids, f"proposal.id 重复: {prop['id']}")
        seen_ids.add(prop["id"])
        for field in ("title", "metaphor", "strength", "whyChosenOrRejected"):
            _nonempty(prop[field], f"proposal.{field}")
        check_palette(prop["palette"])
        require(isinstance(prop["exhibitKinds"], list), "proposal.exhibitKinds 需为数组")
        topologies.add(prop["topology"])
        if prop["selected"]:
            selected.append(prop)
        else:
            rejected.append(prop)

    require(len(selected) == 1, "proposals 必须恰好选中 1 个方案 (selected=True)")
    require(len(rejected) >= 1, "proposals 至少需有 1 个被淘汰方案")
    for prop in rejected:
        require(len(prop["whyChosenOrRejected"].strip()) >= 8, "被淘汰方案的 whyChosenOrRejected 需说明具体取舍原因")
    require(len(topologies) >= 2, "proposals 之间至少需包含 2 种不同的宏观拓扑")

    winner = selected[0]
    check_palette(conception["palette"])
    check_typography(conception["typography"])
    require(conception["palette"] == winner["palette"], "最终 palette 须与选中方案一致")
    require(conception["typography"] == winner["typography"], "最终 typography 须与选中方案一致")

    landscape = conception["landscape"]
    if landscape is None:
        require(winner["topology"] == "none", "landscape 为 None 时选中方案 topology 须为 none")
    else:
        check_landscape(landscape, parts_count, allowed_refs, allowed_figures)
        require(landscape["topology"] == winner["topology"], "landscape.topology 须与选中方案一致")

    blueprints = conception["exhibitBlueprints"]
    require(
        isinstance(blueprints, list) and 0 <= len(blueprints) <= parts_count,
        f"exhibitBlueprints 数量须在 0..{parts_count} 之间",
    )
    figs_set = _allowed_set(allowed_figures)
    allowed_bp_keys = {"partIndex", "kind", "focus", "designPrompt", "layout", "exhibitJustification"}
    seen_parts = set()
    for bp in blueprints:
        check_shape(bp, BLUEPRINT)
        extra_bp = set(bp.keys()) - allowed_bp_keys
        require(not extra_bp, f"blueprint 包含未定义字段: {sorted(extra_bp)}")
        require(1 <= bp["partIndex"] <= parts_count and bp["partIndex"] not in seen_parts, "blueprint.partIndex 越界或重复")
        seen_parts.add(bp["partIndex"])
        if "layout" in bp and bp["layout"] is not None:
            require(bp["layout"] in PART_LAYOUTS, f"blueprint.layout 无效: {bp['layout']}")
        if "exhibitJustification" in bp:
            require(isinstance(bp["exhibitJustification"], str), "blueprint.exhibitJustification 需为字符串")
        if bp["kind"] == "none":
            require(isinstance(bp["focus"], str) and isinstance(bp["designPrompt"], str), "blueprint 字段需为字符串")
        else:
            _nonempty(bp["focus"], "blueprint.focus")
            _nonempty(bp["designPrompt"], "blueprint.designPrompt")
        if not figs_set:
            require(
                bp["kind"] not in ("plate_dissection", "plate_focus"),
                f"无可用图版时不能为步骤规划 {bp['kind']}",
            )


_LEAK_RF_RE = re.compile(r"(?<![A-Za-z0-9_-])(?:[RF]|CF)\d{1,3}(?![A-Za-z0-9_-])")
_LEAK_C_RE = re.compile(r"(?<![A-Za-z0-9_-])C(?!14(?![A-Za-z0-9]))\d{1,3}(?![A-Za-z0-9_-])")
_LEAK_HASH_RE = re.compile(r"(?<![A-Za-z0-9_-])[nsmfca](?=[a-f0-9]*\d)[a-f0-9]{12}(?![A-Za-z0-9_-])")
_LEAK_TEMPLATE_RE = re.compile(r"\{\{[^{}]+\}\}")

_BACKSTAGE_PHRASES = (
    "固定底图",
    "第三状态",
    "侧栏并置",
    "状态切换",
    "可切换状态",
    "本展台",
    "交互展台",
    "本图式",
    "切换状态以观察",
    "切换视角",
)


def find_placeholder_leaks(text, *, include_concept_aliases=False, allowed_template_tokens=()):
    """Return a deduplicated list of internal placeholder tokens leaked into reader-visible text."""
    if not isinstance(text, str) or not text:
        return []
    leaks = []
    for match in _LEAK_RF_RE.finditer(text):
        leaks.append(match.group(0))
    if include_concept_aliases:
        for match in _LEAK_C_RE.finditer(text):
            leaks.append(match.group(0))
    for match in _LEAK_HASH_RE.finditer(text):
        leaks.append(match.group(0))
    allowed_set = {str(t).strip() for t in allowed_template_tokens if t}
    for match in _LEAK_TEMPLATE_RE.finditer(text):
        raw = match.group(0)
        inner = raw[2:-2].strip()
        if inner not in allowed_set:
            leaks.append(raw)
    return list(dict.fromkeys(leaks))


_SKIP_LEAK_KEYS = frozenset(
    {
        "id",
        "ref",
        "refs",
        "figure",
        "figures",
        "workId",
        "slug",
        "fromTrack",
        "fromEvent",
        "toTrack",
        "toEvent",
        "from",
        "to",
        "item",
        "revealedGapIds",
        "readRefs",
        "readFigures",
        "reopenRef",
        "sourceRef",
        "noteRef",
        "sections",
        "design",
        "sandbox",
        "editorialDossier",
        "selectionDossier",
        "visualConception",
        "visualAudit",
        "survey",
        "toolTrace",
        "fingerprint",
        "fingerprints",
        "review",
        "assets",
        "revisionDiff",
        "previous",
        "kind",
        "topology",
        "placement",
        "layout",
        "voice",
        "epistemicKind",
        "operation",
        "tone",
        "style",
        "shiftOutcome",
        "exhibitJustification",
        "designPrompt",
    }
)


def _scan_foreground_node(node, path, findings, *, include_concept_aliases=False, allowed_template_tokens=()):
    if isinstance(node, str):
        leaks = find_placeholder_leaks(
            node,
            include_concept_aliases=include_concept_aliases,
            allowed_template_tokens=allowed_template_tokens,
        )
        if leaks:
            findings.append((path, leaks))
        return
    if isinstance(node, list):
        for idx, item in enumerate(node):
            _scan_foreground_node(
                item,
                f"{path}[{idx}]",
                findings,
                include_concept_aliases=include_concept_aliases,
                allowed_template_tokens=allowed_template_tokens,
            )
        return
    if not isinstance(node, dict):
        return
    if node.get("kind") == "negative_space_plate" and isinstance(node.get("data"), dict):
        ns_tokens = set(allowed_template_tokens)
        for ln in node["data"].get("lines", []):
            if isinstance(ln, dict):
                for g in ln.get("gaps", []):
                    if isinstance(g, dict):
                        if g.get("id"):
                            ns_tokens.add(str(g["id"]).strip())
                        if g.get("placeholder"):
                            ns_tokens.add(str(g["placeholder"]).strip())
        for k, v in node.items():
            if k in _SKIP_LEAK_KEYS:
                continue
            _scan_foreground_node(
                v,
                f"{path}.{k}",
                findings,
                include_concept_aliases=include_concept_aliases,
                allowed_template_tokens=ns_tokens,
            )
        return
    for k, v in node.items():
        if k in _SKIP_LEAK_KEYS:
            continue
        if k in ("left", "right") and isinstance(v, str):
            continue
        _scan_foreground_node(
            v,
            f"{path}.{k}",
            findings,
            include_concept_aliases=include_concept_aliases,
            allowed_template_tokens=allowed_template_tokens,
        )


def check_foreground_placeholders(content, *, include_concept_aliases=False):
    """Hard check: reject internal placeholder leaks (R1/F2/CF1/raw hashes/{{...}}) in reader-visible foreground fields."""
    if not isinstance(content, dict):
        return
    findings = []
    for key in ("title", "question", "opening", "throughline", "returnTo"):
        if key in content:
            _scan_foreground_node(content[key], key, findings, include_concept_aliases=include_concept_aliases)
    if content.get("landscape"):
        _scan_foreground_node(content["landscape"], "landscape", findings, include_concept_aliases=include_concept_aliases)
    for idx, part in enumerate(content.get("parts") or [], 1):
        _scan_foreground_node(part, f"parts[{idx}]", findings, include_concept_aliases=include_concept_aliases)
    for r_idx, rival in enumerate(content.get("rivalReadings") or [], 1):
        _scan_foreground_node(rival, f"rivalReadings[{r_idx}]", findings, include_concept_aliases=include_concept_aliases)
    for idx, sh in enumerate(content.get("shifts") or [], 1):
        _scan_foreground_node(sh, f"shifts[{idx}]", findings, include_concept_aliases=include_concept_aliases)
    if content.get("returnTrip"):
        _scan_foreground_node(content["returnTrip"], "returnTrip", findings, include_concept_aliases=include_concept_aliases)
    if findings:
        summary = "；".join(f"{p}: {', '.join(toks)}" for p, toks in findings[:5])
        raise ValueError(f"读者前台文案泄露内部占位符或编号：{summary}")


def _char_bigrams(text):
    clean = re.sub(r"\s+", "", str(text or ""))
    if len(clean) < 2:
        return set()
    return {clean[i : i + 2] for i in range(len(clean) - 1)}


def _collect_strings(node, out):
    if isinstance(node, str):
        if node.strip():
            out.append(node.strip())
    elif isinstance(node, list):
        for x in node:
            _collect_strings(x, out)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in _SKIP_LEAK_KEYS:
                _collect_strings(v, out)


def editorial_advisories(content) -> list:
    """Non-blocking editorial review hints (verbosity, prose/exhibit repetition, backstage phrasing, placement)."""
    if not isinstance(content, dict):
        return []
    advisories = []

    landscape = content.get("landscape")
    if isinstance(landscape, dict) and landscape.get("topology") != "none":
        if not landscape.get("placement"):
            advisories.append(
                {
                    "level": "info",
                    "area": "landscape",
                    "partIndex": None,
                    "message": "未显式指定全景落点 placement，阅读器将默认先呈正文并在顶部折叠全篇形状。",
                }
            )
        l_texts = []
        _collect_strings(landscape, l_texts)
        joined_l = "\n".join(l_texts)
        hits = [p for p in _BACKSTAGE_PHRASES if p in joined_l]
        if hits:
            advisories.append(
                {
                    "level": "warn",
                    "area": "landscape",
                    "partIndex": None,
                    "message": f"全景文案中出现疑似后台施工措辞（{'、'.join(hits[:3])}），建议改用面向读者的自然表述。",
                }
            )

    items = content.get("parts") or content.get("shifts") or []
    for idx, part in enumerate(items, 1):
        if not isinstance(part, dict):
            continue
        prose = "".join(p.get("text", "") for p in part.get("paragraphs", []) if isinstance(p, dict))
        ex = part.get("exhibit")
        if not isinstance(ex, dict):
            continue
        instr = ex.get("instruction", "")
        ep_note = ex.get("epistemicNote", "")
        if len(instr) > 90:
            advisories.append(
                {
                    "level": "warn",
                    "area": "exhibit",
                    "partIndex": idx,
                    "message": f"第 {idx} 节图台 instruction 偏长（{len(instr)} 字），建议提炼一句简短读者引导放入 prompt，制作细节留给折叠说明。",
                }
            )
        if len(ep_note) > 140:
            advisories.append(
                {
                    "level": "info",
                    "area": "exhibit",
                    "partIndex": idx,
                    "message": f"第 {idx} 节图台 epistemicNote 偏长（{len(ep_note)} 字），可精炼其证据界限要点。",
                }
            )
        ex_texts = [ex.get("title", ""), ex.get("prompt", ""), instr]
        _collect_strings(ex.get("data"), ex_texts)
        joined_ex = "\n".join(t for t in ex_texts if t)
        hits = [p for p in _BACKSTAGE_PHRASES if p in joined_ex]
        if hits:
            advisories.append(
                {
                    "level": "warn",
                    "area": "exhibit",
                    "partIndex": idx,
                    "message": f"第 {idx} 节图台出现疑似施工话术（{'、'.join(hits[:3])}），建议改写为帮读者看清差别的自然引导。",
                }
            )
        if prose and joined_ex:
            prose_bg = _char_bigrams(prose)
            ex_bg = _char_bigrams(joined_ex)
            if len(ex_bg) >= 24 and len(prose_bg) >= 24:
                overlap = len(prose_bg & ex_bg) / max(1, min(len(prose_bg), len(ex_bg)))
                if overlap >= 0.42:
                    advisories.append(
                        {
                            "level": "info",
                            "area": "exhibit",
                            "partIndex": idx,
                            "message": f"第 {idx} 节图台文案与正文复述度较高（约 {int(overlap * 100)}%），可考虑精简图台或改为纯正文。",
                        }
                    )
    return advisories


CONCEPTION_GUIDE = """你是一部作品或跨作品专题的视觉总设计师。核心原则是**给人读**：视觉服务于看清正文单靠线性文字不易看清的关系，绝不为形式而强加外壳，也不把后台施工术语（如“固定底图”“第三状态侧栏”“F2/R12”）泄露给读者。只根据输入的研读简报、各幕大纲、可用 R 依据编号与 F 图版编号构思全篇视觉语言，不得调用外部工具或编造任何未列出的编号。

1. 先写 centralRelation：用一句直白准确的话说清“读者亲眼看到什么关系变化，才算真正看懂这部作品/专题”。
2. 构思 2 至 3 个 genuinely different 的完整视觉方案（proposals）：
   - 方案之间必须在宏观拓扑 topology 上至少出现 2 种不同选择（含 none，即不设全景、直入正文），并在隐喻 metaphor、专属配色 palette（7 个严格 #rrggbb 十六进制色：paper/paperAlt/ink/inkMuted/accent/counter/voidTone，保证纸面与墨色具有清晰阅读对比度）、排版气质 typography（editorial-serif / poetic-spacious / archival-plate）与单幕形式 exhibitKinds（可包含 none 或留空表示纯正文）上真正形成差异。
   - 恰好 1 个方案设 selected=true，其余方案设 selected=false 并在 whyChosenOrRejected 写明其具体短板或为何不如胜出方案贴合材料。
   - 顶层 palette、typography 与 landscape（若非 null 时的 topology；若选中方案 topology=="none"，landscape 可为 null 或 topology="none"）必须与 selected=true 的方案一致。
3. 自主决定是否需要 winning landscape 及其落点（placement）：
   - topology 六选一：constellation（关系张力星图）、dual_axis（双轴/多轨对照）、strata（层位剖面）、void_stage（留白/缺席舞台）、custom_sandbox（定制沙盒）、none（短诗/短文或无需全景的作品直接省略全景，landscape 可置为 null）。
   - 在 topologySpecJson 中一并指定读者最顺畅的全景落点 placement（五选一："curtain" 幕启置顶 / "after_opening" 开篇之后 / "on_divergence" 分歧处展开，可配 afterPart 指定在哪一节后 / "collapsible" 顶部安静折叠按需展开 / "none" 不展示）。除非开场本身就靠全局结构抓住读者，优先先让人读到具体开篇细节再展开全景。
   - nodes 中 x, y 为 0..100 坐标，weight 为 1..5 整数，targetPart 为 1..步骤数，refs 与 figure 只能取自输入允许列表（无图版可用空串 ""），epistemicKind 明确区分 source/note/author/editor/hypothesis。
   - topologySpecJson 填严格 JSON 字符串：
     * dual_axis 时含 {"placement": ..., "tracks": [{"id", "label", "tone", "events": [{"id", "pos", "label", "detail", "targetPart", "ref", "figure", "epistemicKind"}]}]}（至少 2 条轨道）。
     * strata 时含 {"placement": ..., "strata": [{"id", "depthLabel", "title", "summary", "epistemicKind", "targetPart", "refs", "figure", "silence"}]}（至少 2 层）。
     * void_stage 时含 {"placement": ..., "voidSpans": [{"id", "label", "gapText", "boundaryNote", "x", "y", "w", "h", "targetPart", "refs", "epistemicKind"}]}（至少 1 处留白域）。
     * custom_sandbox 时含 {"placement": ..., "sandbox": {"html", "css", "js", "bindings": {"refs": [...], "figures": [...]}, "states": [{"id", "label", "caption"}]}}（禁止 fetch/XMLHttpRequest/WebSocket/eval/new Function/import(/parent./top./localStorage/cookie/http/https/单行 // 注释，注释请用 /* */）。
     * constellation 时填 {"placement": ...} 或 "{}"，同时提供至少 2 个 nodes 与 1 条 edges。
     * none 时可令 landscape 为 null，或填 topology="none" 与 "{}"。
4. 按需规划 exhibitBlueprints（**禁止为每一幕硬造图台**）：
   - 只对确实需要借助并置对比、原图局部或结构变化才能看清关系的那几幕规划图台；一段好文字本身已经说清的节，直接省略该节蓝图或显式写 kind="none"（不生成图台，留出阅读呼吸感）。
   - 可选类型包括轻量形式（quote_pair 两处原句并读、plate_focus 原图与局部要点对读）、8 种声明式装置（aligned_timelines, negative_space_plate, assemblage_swap, counterfactual_stage, plate_dissection, stratigraphy_layers, spatial_constellation, concept_drift）、custom_sandbox 或 none。
   - 可在每条 blueprint 上附加 layout（quiet_prose / marginal_detail / split_compare / wide_spread / stacked_pair）规划版面节奏，并用 exhibitJustification 写清“读者通过这个形式能看见什么正文单独说不清的差别”。
   - 仅当该幕在输入 partsOutline 中对应的 figures 列表非空时，才可为该幕规划 plate_dissection 或 plate_focus；若该幕 figures 为空（[]），严禁选用这两类图版装置。
   - 严禁把示意构图、假想实验说成一手实证；严禁在任何读者可见字段露出 R/F 内部编号或后台施工语言。"""


_EXHIBIT_PAYLOAD_SPECS = {
    "aligned_timelines": (
        '{"tracks": [{"id": str, "label": str, "tone": "primary"|"counter"|"tension"|"boundary"|"origin", '
        '"events": [{"id": str, "pos": 0..100, "label": str, "detail": str, "ref": str, "figure": str, '
        '"epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis"}]}], '
        '"alignments": [{"fromTrack": str, "fromEvent": str, "toTrack": str, "toEvent": str, "relation": str, "note": str}]}'
    ),
    "negative_space_plate": (
        '{"lines": [{"id": str, "text": str, "gaps": [{"id": str, "placeholder": str, "reveal": str, '
        '"epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis", "ref": str, "note": str}]}], '
        '"states": [{"id": str, "label": str, "revealedGapIds": [str], "caption": str}]} (至少 2 个差异状态)'
    ),
    "assemblage_swap": (
        '{"anchor": {"id": str, "label": str, "detail": str, "ref": str, "figure": str}, '
        '"contexts": [{"id": str, "label": str, "caption": str, "claimShift": str, '
        '"neighbors": [{"label": str, "role": str, "epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis", "ref": str, "figure": str}], '
        '"boundary": str}]} (至少 2 个可切换语境)'
    ),
    "counterfactual_stage": (
        '{"marks": [{"id": str, "label": str, "tone": "primary"|"counter"|"tension"|"boundary"|"origin"}], '
        '"scenarios": [{"id": str, "label": str, "caption": str, '
        '"epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis", '
        '"marks": [{"id": str, "x": 0..100, "y": 0..100}], '
        '"links": [{"from": str, "to": str, "label": str, "kind": str}], "testNeeded": str}]} (至少 2 个布局不同的情景)'
    ),
    "plate_dissection": (
        '{"figure": str(必须取自允许图版), "caption": str, '
        '"hotspots": [{"id": str, "label": str, "x": 0..1, "y": 0..1, "w": 0..1, "h": 0..1, '
        '"observation": str, "tension": str, "ref": str, '
        '"epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis"}]} (须满足 w>0, h>0, x+w<=1, y+h<=1)'
    ),
    "stratigraphy_layers": (
        '{"layers": [{"id": str, "depthLabel": str, "title": str, '
        '"epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis", '
        '"summary": str, "items": [{"label": str, "detail": str, "ref": str}], "silence": str}]} (至少 2 层)'
    ),
    "spatial_constellation": (
        '{"items": [{"id": str, "label": str, "detail": str, "ref": str, "figure": str}], '
        '"views": [{"label": str, "result": str, '
        '"groups": [{"label": str, "entries": [{"item": str, "reading": str}]}], '
        '"links": [{"from": str, "to": str, "label": str}]}]} (至少 2 个产生实质结构变化的视角)'
    ),
    "concept_drift": (
        '{"concept": str, "stops": [{"id": str, "workId": str, "workTitle": str, '
        '"operation": "anchor"|"split"|"narrow"|"reframe"|"collide"|"boundary"|"return_reread", '
        '"meaning": str, "excerpt": str, "ref": str, "tension": str, '
        '"epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis"}]} (至少 2 个停靠站)'
    ),
    "quote_pair": (
        '{"pairs": [{"id": str, "focusWord": str, "contrast": str, '
        '"left": {"label": str, "excerpt": str, "ref": str, "epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis"}, '
        '"right": {"label": str, "excerpt": str, "ref": str, "epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis"}}]}'
    ),
    "plate_focus": (
        '{"figure": str(必须取自允许图版), "caption": str, '
        '"callouts": [{"id": str, "label": str, "detail": str, "ref": str, '
        '"epistemicKind": "source"|"note"|"author"|"editor"|"hypothesis", "box": [x,y,w,h](可选，0..1)}]}'
    ),
}

SANDBOX_GUIDE = """为本幕制作安全的自包含 HTML/CSS/JS 交互展台（custom_sandbox），并严格遵守无外框内嵌视觉工艺：
安全与离线硬规（零外链 CSP `default-src 'none'`）：
- html <= 24000 字节、css <= 12000 字节、js <= 16000 字节。
- 严禁引入任何外部 CDN、字体、脚本或图片链接；绝对禁止：fetch, XMLHttpRequest, WebSocket, EventSource, sendBeacon, window.open, window.top, window.parent, parent., top., document.cookie, localStorage, sessionStorage, indexedDB, eval(, new Function, import(, http://, https://, // 协议相对或 JS 单行注释（如需注释只用 /* ... */）, <script src>, <iframe>, <object>, <embed>, <link href>。
- 通过 window.__LOCUS_INIT__ 以及 window.addEventListener("message", ...) 接收 locus:init、locus:stateChange 与 locus:themeChange（含 stateIndex, state, states, palette, figures），并可用 data-ref / data-figure 或 window.locusBridge 响应交互；如使用 <canvas>，监听 locus:themeChange 无损重绘。

内嵌阅读工艺与防呆规范：
- 无外框融入纸面（Flush Inline）：背景透明或使用宿主纸面令牌，不另套厚重卡片外框，不复述周围正文已经说清的话。
- 单目的紧凑尺度：至多保留一行紧凑控制条；严禁顶层容器写 100vh / h-screen / height: 100%（防自撑高 iframe 塌缩），严禁内部定高 overflow-y: auto 滚动盒与页面抢滚。
- 字号与语义化主题令牌：所有正文与 SVG <text> 最小字号 >= 12px；必须使用宿主注入的语义变量（--locus-paper, --locus-paper-alt, --locus-surface, --locus-border, --locus-border-subtle, --locus-ink, --locus-ink-muted, --locus-accent, --locus-counter, --locus-void 及 --locus-ep-source/note/author/editor/reader/hypothesis），禁止硬编码黑/白背景与字色。
- 窄屏响应式（<= 640px）：页签条采用横向可滚（overflow-x: auto; white-space: nowrap），多栏内容折为单/双列或横向可滚容器，绝不把宽图硬缩成蚂蚁字。
- 读者文案禁止泄露 R/F 内部编号或“固定底图/第三状态侧栏”等施工话术；bindings.refs 与 bindings.figures 只能列出输入允许的编号；states 至少 1 个；epistemicNote 写明推演或示意边界。"""


def _normalize_parts_outline(parts_outline):
    rows = []
    for idx, part in enumerate(parts_outline, 1):
        if isinstance(part, dict):
            rows.append(
                {
                    "partIndex": part.get("partIndex", idx),
                    "title": part.get("title", f"Part {idx}"),
                    "focus": part.get("pivot") or part.get("focus") or part.get("lead") or "",
                    "refs": list(part.get("refs", [])),
                    "figures": list(part.get("figures", [])),
                    "_hasFiguresField": "figures" in part,
                }
            )
        else:
            rows.append(
                {
                    "partIndex": idx,
                    "title": str(part),
                    "focus": str(part),
                    "refs": [],
                    "figures": [],
                    "_hasFiguresField": False,
                }
            )
    return rows


def _check_landscape_topology_richness(landscape):
    if landscape is None:
        return
    topo = landscape["topology"]
    if topo == "none":
        return
    if topo == "dual_axis":
        require(len(landscape["tracks"]) >= 2, "dual_axis 拓扑需在 topologySpecJson.tracks 中提供至少 2 条轨道")
    elif topo == "strata":
        require(len(landscape["strata"]) >= 2, "strata 拓扑需在 topologySpecJson.strata 中提供至少 2 个层位")
    elif topo == "void_stage":
        require(len(landscape["voidSpans"]) >= 1, "void_stage 拓扑需在 topologySpecJson.voidSpans 中提供至少 1 处留白域")
    elif topo == "constellation":
        require(len(landscape["nodes"]) >= 2 and len(landscape["edges"]) >= 1, "constellation 拓扑至少需 2 个节点和 1 条张力连线")


def _normalize_conception(raw):
    out = deepcopy(raw)
    out["landscape"] = _normalize_landscape(out.get("landscape"))
    out["exhibitBlueprints"] = sorted(out["exhibitBlueprints"], key=lambda b: b.get("partIndex", 0))
    return out


def conceive_visual_system(run, brief, parts_outline, allowed_refs, allowed_figures, *, tier="deep"):
    """Conceive and compare 2-3 visual systems, returning the winning palette, typography, landscape, and blueprints."""
    outline = _normalize_parts_outline(parts_outline)
    require(len(outline) >= 1, "parts_outline 至少需要 1 个步骤")
    refs_list = sorted(_allowed_set(allowed_refs))
    figs_list = sorted(_allowed_set(allowed_figures))
    figs_global = set(figs_list)
    outline_for_prompt = [{k: v for k, v in row.items() if k != "_hasFiguresField"} for row in outline]
    outline_by_part = {row["partIndex"]: row for row in outline}

    payload = {
        "brief": brief,
        "partsOutline": outline_for_prompt,
        "allowedRefs": refs_list,
        "allowedFigures": figs_list,
    }

    def validate(raw):
        check_shape(raw, CONCEPTION_LLM)
        normalized = _normalize_conception(raw)
        check_conception(normalized, len(outline), refs_list, figs_list)
        _check_landscape_topology_richness(normalized["landscape"])
        for bp in normalized["exhibitBlueprints"]:
            if bp["kind"] in ("plate_dissection", "plate_focus"):
                part_row = outline_by_part.get(bp["partIndex"], {})
                if part_row.get("_hasFiguresField"):
                    part_figs = set(part_row.get("figures", ())) & figs_global
                    require(
                        bool(part_figs),
                        f"第 {bp['partIndex']} 幕的可用图版为空，不能规划 {bp['kind']}（请改用其他装置或省略图台）",
                    )

    raw = _call_run(
        run,
        "构思全篇视觉语言",
        CONCEPTION_GUIDE,
        _encode(payload),
        CONCEPTION_LLM,
        validate,
        tier=tier,
    )
    normalized = _normalize_conception(raw)
    check_conception(normalized, len(outline), refs_list, figs_list)
    return normalized


def _normalize_exhibit(raw):
    if raw is None:
        return None
    out = deepcopy(raw)
    if "payloadJson" in out:
        raw_payload = out.pop("payloadJson")
        require(isinstance(raw_payload, str), "payloadJson 需为 JSON 字符串")
        try:
            data = json.loads(raw_payload)
        except ValueError as exc:
            raise ValueError(f"payloadJson 不是合法 JSON: {exc}") from exc
        require(isinstance(data, dict), "payloadJson 解析结果需为对象")
        out["data"] = data
        out.setdefault("sandbox", None)
    elif out.get("kind") == "custom_sandbox":
        out.setdefault("data", {"states": deepcopy(out["sandbox"]["states"])})
        out.setdefault("sandbox", out.get("sandbox"))
    else:
        out.setdefault("sandbox", None)
    return out


def build_exhibit(run, step_context, blueprint, allowed_refs, allowed_figures, *, tier="deep", images=()):
    """Build and validate a single movement exhibit (declarative/lightweight primitive or custom_sandbox), or None."""
    if blueprint is None or blueprint.get("kind") == "none":
        return None
    kind = blueprint["kind"]
    require(kind in EXHIBIT_KINDS, f"未知 exhibit kind: {kind}")
    refs_list = sorted(_allowed_set(allowed_refs))
    figs_list = sorted(_allowed_set(allowed_figures))
    if kind in ("plate_dissection", "plate_focus"):
        require(bool(figs_list), f"{kind} 需要至少 1 个可用图版编号")

    if kind == "custom_sandbox":
        schema = obj(
            kind=_enum("custom_sandbox"),
            title=S,
            instruction=S,
            epistemicNote=S,
            sandbox=SANDBOX,
        )
        guide = SANDBOX_GUIDE
    else:
        schema = obj(
            kind=_enum(kind),
            title=S,
            instruction=S,
            epistemicNote=S,
            payloadJson=S,
        )
        guide = (
            f"为本幕构建类型为 {kind} 的可交互学术展台。只使用下方提供的依据与图版。\n"
            f"payloadJson 必须为合法 JSON 字符串，严格符合如下结构：\n{_EXHIBIT_PAYLOAD_SPECS[kind]}\n"
            "注意：所有读者可见文案禁止出现 R/F 内部编号（如 F2、R12）与“固定底图/第三状态侧栏”等施工话术；"
            "instruction 写一句简短自然的读者观察引导（不必长篇解释结构）；epistemicNote 清楚交代材料依据边界与非实证假定。"
        )

    payload = {
        "blueprint": blueprint,
        "stepContext": step_context,
        "allowedRefs": refs_list,
        "allowedFigures": figs_list,
    }

    def validate(raw):
        check_shape(raw, schema)
        normalized = _normalize_exhibit(raw)
        check_exhibit(normalized, refs_list, figs_list)

    raw = _call_run(
        run,
        f"制作单幕展台 · {kind}",
        guide,
        _encode(payload),
        schema,
        validate,
        plates=tuple(images),
        tier=tier,
    )
    normalized = _normalize_exhibit(raw)
    check_exhibit(normalized, refs_list, figs_list)
    return normalized
