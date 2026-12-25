"""Autonomous Locus v2 single-work editorial engine, adversarial vetting, rival readings, and local probes."""

from copy import deepcopy
from pathlib import Path
import secrets
import shutil

from . import composition as c, config, folio, lenses, research, runner, visual_audit, visual_conception, wiki
from .catalog import HOME, digest, read_json, safe_id
from .generation import _array as arr, _object as obj, _STRING as S, _STRINGS as many


_INT = {"type": "integer"}
_BOOL = {"type": "boolean"}

ENTRY_KINDS = (
    "lexical_drift",
    "image_tension",
    "delayed_opening",
    "distant_juxtaposition",
    "epistemic_boundary",
)

CANDIDATE_SCHEMA = obj(
    id=S,
    entryKind=c.enum(*ENTRY_KINDS),
    question=S,
    appeal=S,
    verification=S,
    counterEvidence=S,
    status=c.enum("primary", "rival", "rejected"),
    refs=many,
)
REJECTED_SCHEMA = obj(id=S, title=S, reason=S, refs=many)
DOSSIER_LLM = obj(
    candidates=arr(CANDIDATE_SCHEMA),
    rejected=arr(REJECTED_SCHEMA),
    decision=c.enum("single", "rival_pair"),
    selectionReason=S,
)

WITHHELD_SCHEMA = obj(partIndex=_INT, detail=S, whyDelayed=S)
PACING_SCHEMA = obj(withheldReveals=arr(WITHHELD_SCHEMA))
BOUNDARY_SCHEMA = obj(label=S, gap=S, neededEvidence=S, refs=many)
ARCHITECT_LLM = obj(
    title=S,
    question=S,
    opening=S,
    throughline=S,
    returnTo=S,
    reopenRef=S,
    pacing=PACING_SCHEMA,
    boundaries=arr(BOUNDARY_SCHEMA),
    steps=arr(c.STEP),
)

V2_PARAGRAPH = obj(text=S, refs=many, voice=c.enum("source", "note", "author", "editor", "hypothesis"))
V2_BOUNDARY_NOTE = obj(title=S, text=S, refs=many)
V2_SCENE = obj(
    paragraphs=arr(V2_PARAGRAPH),
    quotation=obj(ref=S, excerpt=S, translation=S),
    boundaryNote=V2_BOUNDARY_NOTE,
    visual=c.VISUAL,
    graph=c.GRAPH,
    challenge=c.CHALLENGE,
)

RIVAL_DIVERGENCE_LLM = obj(
    divergences=arr(S),
    rivalSummary=S,
)

REVISION_CHANGE_LLM = obj(area=S, before=S, after=S, why=S)
REVISION_DIFF_LLM = obj(
    summary=S,
    before=S,
    after=S,
    changes=arr(REVISION_CHANGE_LLM),
    stillHolds=many,
)

PROBE_FAST_SCHEMA = obj(
    answer=S,
    boundary=S,
    refs=many,
    needsDeep=_BOOL,
    searchHints=many,
)
PROBE_DEEP_SCHEMA = obj(
    answer=S,
    boundary=S,
    refs=many,
)

DISCOVERY_GUIDE = """你是整部作品的自主策展与编辑。请先利用只读工具（read/grep/find/ls）核查挂载的作品档案（checkpoint.json、source.md、sections/、chapters/、synthesis.md、argument-map.md、contradictions.md 等）。
任务：
1. 发现 3 至 5 个真正互异且值得人细读的编辑切入候选（candidates），覆盖至少 2 种不同的切入类型（entryKind），着力发掘**作者未明说的深层联系、表面相似实则不同的决定性区分、隔章回看才显露的思想转折**：
   - lexical_drift：同一关键用语或概念在全篇前后语境中的语义偏移或限定变化；
   - image_tension：图版、器物空间布局或版式细节与正文叙事之间的张力；
   - delayed_opening：直到后文才显现其意义的前置细节或延迟照亮；
   - distant_juxtaposition：相隔遥远的两节放在一起才会浮现的对照或反转；
   - epistemic_boundary：材料止步之处、沉默或缺失证据决定解释上限的边界。
   注意：**只有当一处材料差异实质改变了我们对作品内容的理解时，才适合作为正文主线或关键转折；纯粹的校勘误差、引文页码或表图数字出入留在后台审校记录，不要把案头勘误误当成全篇主题。**
2. 对每个候选主动在 source.md、精读笔记和图版记录中做证伪核查（verification 与 counterEvidence），列出支持它的 R 依据编号。
3. 淘汰薄弱、表面化或纯属案头校勘的切入角（status="rejected" 并写入 rejected 列表说明淘汰理由）。
4. 若某一个候选明显胜出，设 decision="single"（恰好 1 个 status="primary"）；仅当两条线索在现有材料上真正势均力敌且能导出不同整篇解释时，设 decision="rival_pair"（1 个 "primary" 和 1 个 "rival"）。"""

ARCHITECT_GUIDE = """根据已经核查的选题档案与全篇材料，构思整篇视觉研读的叙事脊梁（narrative spine），始终把**给人读**放在第一位。
要求：
- title 鲜明具体（避免泛泛而谈的概览标题）；question 直指核心张力；opening 从一个具体可见的细节或场景直接入题（让读者第一眼进入作品本身，而非先被结构说明挡住）；throughline 用一两段凝练实在的中文讲清全篇变化与结构主线；returnTo 说明收束时如何回到开篇并给出可带走的思路；reopenRef 选出结尾重读回看的具体 R 编号。
- 自主把握全篇开场方式、全景是否需要及出现时机，以及每节的阅读节奏（哪些节适合安静单栏一路读下去，哪些节需要横向展开并置原图/两处原句/竞争读法；凡一段好文字本身已说清的节，不在后台强加花哨图台）。
- pacing.withheldReveals 指出哪几步故意暂留了哪些细节及为何延迟揭晓（partIndex 从 1 起）。
- boundaries 列出材料止步之处（label, gap, neededEvidence, refs）。
- steps 规划具体步骤：自主研读通常 3–7 步（不超过 8 步；局部续读 whole=false 时 1–2 步）。每一步严格遵守以下数量上限与格式：
  * title, pivot, lead, form（comparison / network / regroup / timeline 之一）, design（在后台写清读者通过这一步的呈现形式能看见或想明白什么，若适合纯正文请注明）；
  * sections：1–8 个已列目录 id（严格不超过 8 个！）；
  * pages：0–16 个已列 PDF 物理页码（非分页档案填 []；严格不超过 16 个！）；
  * refs：1–12 个已列 R 编号（严格不超过 12 个！精选最关键的代表片段，不要堆砌）；
  * figures：0–6 个已列 F 编号（无合适图版填 []；严格不超过 6 个！）。
- 若提供 request（读者的提问与已选依据/条件），必须正面回应读者的话与所选材料，不预设读者或旧版一定正确。"""

V2_AUTHOR_GUIDE = c.AUTHOR + """
额外 v2 要求：
- 面向读者写作：**严禁在正文、引句说明或读者可见字段中泄露任何 R/F 内部编号（如 F1、F2、R12 或哈希串），严禁出现“以某某为固定底图”“第三状态的侧栏并置”“可切换展台”等后台施工语言**；所有可见文字都要像一位好编辑在纸面旁娓娓道来。
- quotation.ref：只要本步所给材料中存在标注为「原文」（kind=="source"）的 R 编号，quotation.ref 必须选用「原文」编号并逐字摘录，严禁把「精读」（note）填作 quotation.ref；仅当本步没有任何「原文」行时才可选用精读笔记。
- paragraphs 每段须标注 voice（严格五选一）：
  * source：直接陈述原文或原图所见（只有 R 行标明 kind=="source" 的编号才满足 source 要求；若本步仅有 note/synthesis/contradictions/map/atlas，禁止标为 voice="source"！）；
  * note：基于精读笔记/译注的转述；
  * author：归属于原作者的主张或解释；
  * editor：本次研读组织的跨节联系与推论；
  * hypothesis：启发性的猜想或反事实假设（不得伪装成既成史实）。
- boundaryNote：给出本步材料边界提示（title, text, refs），坦诚写明现存文本或图像无法断定之处。"""

FINAL_AUDIT_GUIDE = """你是独立的新会话终审者（严格不调用工具）。对照所附原书原文、笔记与图注，对整篇成稿做六项核查：
1. 逐字引文核查：每段 quotation.excerpt 是否逐字见于对应 R 原文，未篡改或强行补字；
2. 图文一致核查：所引图版、画幅描述是否与图注及页码范围相符；
3. 认识论层级完整性：voice=="source" 的段落是否确有 source 原文支撑，原句与精读笔记绝不混标，hypothesis 与示意展台是否严守非实证边界；
4. 材料边界诚实性：boundaryNote 与 boundaries 是否如实交代缺失或未明之处；
5. 前台洁净度：读者可见文案（含标题、正文与展台文案）是否完全清除了内部占位符（如 R12、F2、原始 hash、`{{...}}`）与后台施工语言（如“固定底图”“第三状态侧栏”）；
6. 编辑克制与主题判断：是否把纯粹的案头校错（如表图数字出入）误作正文主角，而非聚焦真正改变理解的内容分歧。
无实质问题给 verdict="pass", edits=[]；可用文字局部修正给 verdict="correct" 并填合法 JSON Pointer 路径（仅改文本字段，如 /parts/0/paragraphs/0/text、/opening、/throughline、/returnTo）；存在结构性越界才给 verdict="rewrite"。"""


def _runtime_overrides(runtime):
    if not isinstance(runtime, dict):
        return {}
    keys = ("backend", "model", "fast_model", "effort", "fast_effort")
    return {k: runtime[k] for k in keys if runtime.get(k) is not None}


def _active_model_label(rt):
    if rt["backend"] == "codex":
        return rt["deep"]["model"]
    return f"{rt['deep']['provider']}/{rt['deep']['model']}"


def _resolve_aliases(node, ref_map, fig_map):
    """Recursively convert R/F prompt aliases back to canonical folio IDs."""
    if isinstance(node, list):
        return [_resolve_aliases(item, ref_map, fig_map) for item in node]
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k == "ref" and isinstance(v, str):
                out[k] = ref_map.get(v, v) if v else ""
            elif k == "refs" and isinstance(v, list):
                out[k] = [ref_map.get(r, r) for r in v]
            elif k == "figure" and isinstance(v, str):
                out[k] = fig_map.get(v, v) if v else ""
            elif k == "figures" and isinstance(v, list):
                out[k] = [fig_map.get(fid, fid) for fid in v]
            elif k in ("reopenRef", "left", "right") and isinstance(v, str):
                out[k] = ref_map.get(v, v) if v else ""
            else:
                out[k] = _resolve_aliases(v, ref_map, fig_map)
        return out
    return node


def _archive_read_mounts(work):
    try:
        archive = folio.archive_for(work)
    except ValueError:
        return None, {}
    root = archive.root
    mounts = {}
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
        target = root / name
        if target.exists():
            mounts[name] = target
    return root, mounts


def _balanced_sample_lines(b, limit=42000):
    """Collect representative lines spanning early/middle/late sections and synthesis; keep contradictions secondary."""
    keys = list(b.refs.keys())
    selected = []
    seen = set()

    def take(r):
        if r not in seen:
            seen.add(r)
            selected.append(r)

    # First: synthesis, argument map, curated atlas — the work's positive conceptual architecture.
    for r in keys:
        if b.refs[r]["kind"] in ("synthesis", "map", "atlas"):
            take(r)
    # Second: balanced spread of body notes and primary source passages across early/middle/late sections.
    sec_notes = [r for r in keys if b.refs[r]["kind"] in ("note", "source") and not b.refs[r].get("headingOnly")]
    if sec_notes:
        step = max(1, len(sec_notes) // 24)
        for r in sec_notes[::step]:
            take(r)
        for r in sec_notes[:4] + sec_notes[-4:]:
            take(r)
    # Last: contradictions as a capped verification reference so desk errata never dominate topic discovery.
    contradictions = [r for r in keys if b.refs[r]["kind"] == "contradictions"]

    buf = []
    total = 0
    for r in selected:
        line = b.line(r)
        if total + len(line) > limit and buf:
            break
        buf.append(line)
        total += len(line)

    contra_cap = min(limit - total, max(4000, limit // 6))
    contra_used = 0
    for r in contradictions:
        line = b.line(r)
        if contra_used + len(line) > contra_cap or total + len(line) > limit:
            break
        take(r)
        buf.append(line)
        total += len(line)
        contra_used += len(line)
    return "".join(buf), seen


def scout_work(run, request=None, reuse=False):
    """Stage 1 (fast tier): scan folio batches across early, middle, and late sections."""
    return run.survey(reuse=reuse and not request)


def discover_and_vet(run, points, direct, request=None, *, salt=""):
    """Stage 2 (deep tier via explore_readonly): discover 3-5 candidates and actively falsify."""
    b = run.book
    _, mounts = _archive_read_mounts(run.work)
    chapters = "目录\n" + "\n".join(
        f"{k} {s['title']} ({s['locator']}, {s['status']})" for k, s in b.sid.items()
    )
    if len(chapters) > 20000:
        chapters = "目录（缩略）\n" + "\n".join(
            f"{k} {s['heading'][:18]} {s['locator'][:16]}" for k, s in b.sid.items()
        )
    parts = [chapters, "\n"]
    if request:
        parts.append("读者问题与材料约束\n" + c.encode(request) + "\n")
    if points:
        parts.append("Stage 1 线索\n")
        for pt in points[:40]:
            parts.append(f"- {pt['thought']} [{', '.join(pt['refs'])}]\n")
    if direct:
        parts.append("全文材料\n" + "".join(b.line(r) for r in direct))
        known = set(direct)
    else:
        sample_text, known = _balanced_sample_lines(b)
        parts.append("代表性跨节档案（其余可借助只读工具检索）\n" + sample_text)
        known.update(r for pt in points for r in pt["refs"])
    if request:
        known.update(request.get("anchors", []))
    # Allow referencing any valid R alias found in b.refs since explore_readonly can inspect the full archive.
    all_refs = set(b.refs.keys())

    images = list(b.images.items())
    if len(images) > 120:
        images = images[:: (len(images) + 119) // 120]
    if images:
        parts.append("\n可用图版列表\n")
        for alias, key in images:
            f_row = b.f["figures"][key]
            parts.append(f"{alias} {f_row['locator']} {f_row['text'][:90]}\n")

    material = "".join(parts)

    def validate(ans):
        cands = ans["candidates"]
        c.require(3 <= len(cands) <= 5, "candidates 须为 3 至 5 个")
        c.require(len({x["entryKind"] for x in cands}) >= 2, "candidates 须覆盖至少 2 种不同的切入类型")
        primaries = 0
        rivals = 0
        for cand in cands:
            for k in ("id", "question", "appeal", "verification", "counterEvidence"):
                c.require(bool(cand[k].strip()), f"候选.{k} 不能为空")
            c.require(bool(cand["refs"]) and set(cand["refs"]) <= all_refs, "候选.refs 包含无效依据")
            if cand["status"] == "primary":
                primaries += 1
            elif cand["status"] == "rival":
                rivals += 1
        c.require(primaries == 1, "candidates 必须恰好有 1 个 primary")
        if ans["decision"] == "rival_pair":
            c.require(rivals >= 1, "decision 为 rival_pair 时须有至少 1 个 rival 候选")
        for rej in ans["rejected"]:
            c.require(bool(rej["id"].strip() and rej["title"].strip() and rej["reason"].strip()), "rejected 字段不能为空")
            c.require(set(rej["refs"]) <= all_refs, "rejected.refs 包含无效依据")
        c.require(bool(ans["selectionReason"].strip()), "selectionReason 不能为空")

    if mounts:
        raw, stats = run.explore(
            "自主选题与证伪核查",
            DISCOVERY_GUIDE,
            material,
            DOSSIER_LLM,
            validate,
            read_mounts=mounts,
            tier="deep",
            max_tool_calls=24,
            salt=salt,
        )
        trace = list(stats.get("toolTrace") or [])
    else:
        raw = run.ask(
            "自主选题与证伪核查",
            DISCOVERY_GUIDE,
            material,
            DOSSIER_LLM,
            validate,
            salt=salt,
            tier="deep",
        )
        trace = []

    canonical = _resolve_aliases(raw, b.keys, b.images)
    canonical["toolTrace"] = trace
    return canonical, raw


def _request_dossier(run, request):
    """Construct a compact editorialDossier for a targeted local reader continuation (whole=False)."""
    b = run.book
    anchors = list(request.get("anchors") or [])
    if not anchors:
        anchors = list(b.refs.keys())[:1]
    canon_refs = [b.keys[r] for r in anchors]
    raw_cand = {
        "id": "reader-focus",
        "entryKind": "epistemic_boundary",
        "question": request["question"],
        "appeal": "承接读者指出的具体材料与条件限制展开核读。",
        "verification": request.get("conditions") or "直接对照所选依据与相邻上下文核对。",
        "counterEvidence": "注意区分文本已有陈述与补充假设，检视可能相反的解释。",
        "status": "primary",
        "refs": anchors,
    }
    raw = {
        "candidates": [raw_cand],
        "rejected": [],
        "decision": "single",
        "selectionReason": "由读者在阅读过程中就地指定的局部条件与问题直接触发。",
    }
    canon = {
        "candidates": [{**raw_cand, "entryKind": "reader_question", "refs": canon_refs}],
        "rejected": [],
        "decision": "single",
        "selectionReason": raw["selectionReason"],
        "toolTrace": [],
    }
    return canon, raw


def architect_reading(run, points, direct, dossier_raw, request=None, prior=None, salt="", mode="primary"):
    """Stage 3 (deep tier): design narrative spine, pacing, and epistemic boundaries."""
    b = run.book
    chapters = "目录\n" + "\n".join(
        f"{k} {s['title']} ({s['locator']}, {s['status']})" for k, s in b.sid.items()
    )
    if len(chapters) > 22000:
        chapters = "目录（缩略）\n" + "\n".join(
            f"{k} {s['heading'][:18]} {s['locator'][:16]}" for k, s in b.sid.items()
        )
    parts = [chapters, "\n", "选题档案\n", c.encode(dossier_raw), "\n"]
    if prior:
        parts.append("已有对比读法（不得当作证据，须另辟结构）\n" + c.encode(prior) + "\n")
    known = set(direct)
    selected = points
    if selected:
        while len(selected) > 7 and sum(len(pt["thought"]) for pt in selected) > 40000:
            selected = c.compress_points(run, selected, request)
        for pt in selected:
            known.update(pt["refs"])
            evidence = [f"{r} {','.join(b.refs[r]['sectionIds'][:2])} {b.refs[r]['locator']}" for r in pt["refs"]]
            parts.append(pt["thought"] + " " + " / ".join(evidence) + "\n")
    for cand in dossier_raw.get("candidates", []):
        known.update(cand.get("refs", []))
    images = list(b.images.items())
    if len(images) > 200:
        images = images[:: (len(images) + 199) // 200]
    for alias, key in images:
        f_row = b.f["figures"][key]
        parts.append(f"{alias} {f_row['locator']} {f_row['text'][:71]}\n")
    if request:
        parts.append("request\n" + c.encode(request) + "\n")
        known.update(request.get("anchors", []))
    if direct:
        parts.append("".join(b.line(r) for r in direct))
    else:
        cur_len = sum(len(x) for x in parts)
        for kind in ("map", "synthesis", "atlas", "contradictions"):
            for r, row in b.refs.items():
                if row["kind"] == kind:
                    line = b.line(r)
                    if cur_len + len(line) < 88000:
                        parts.append(line)
                        cur_len += len(line)
                        known.add(r)
    if not known:
        known.update(b.refs.keys())
    pages = {v.get("page") for v in b.refs.values() if v["kind"] == "source"}
    material = "".join(parts)

    def validate(ans):
        errors = []
        for k in ("title", "question", "opening", "throughline", "returnTo"):
            if not ans[k].strip():
                errors.append(f"{k} 不能为空")
        if ans["reopenRef"] not in b.refs:
            errors.append(f"reopenRef ({ans['reopenRef']}) 须使用有效 R 编号")
        max_steps = 2 if (request and not request.get("whole")) else 8
        if not (1 <= len(ans["steps"]) <= max_steps):
            errors.append(f"steps 数量须在 1–{max_steps} 之间（当前 {len(ans['steps'])} 个）")
        for idx, step in enumerate(ans["steps"], 1):
            secs = step["sections"]
            if not (0 < len(secs) <= 8):
                errors.append(f"第 {idx} 步 sections 须为 1–8 个（当前 {len(secs)} 个）")
            bad_secs = set(secs) - b.sid.keys()
            if bad_secs:
                errors.append(f"第 {idx} 步 sections 含未知目录 id: {sorted(bad_secs)}")

            pgs = step["pages"]
            if len(pgs) > 16:
                errors.append(f"第 {idx} 步 pages 须为 0–16 个（当前 {len(pgs)} 个）")
            bad_pgs = set(pgs) - pages
            if bad_pgs:
                errors.append(f"第 {idx} 步 pages 含不在档案的页码: {sorted(bad_pgs)}")

            refs = step["refs"]
            if not (0 < len(refs) <= 12):
                errors.append(f"第 {idx} 步 refs 须为 1–12 个（当前 {len(refs)} 个）")
            bad_refs = set(refs) - b.refs.keys()
            if bad_refs:
                errors.append(f"第 {idx} 步 refs 含未知 R 编号: {sorted(bad_refs)}")

            figs = step["figures"]
            if len(figs) > 6:
                errors.append(f"第 {idx} 步 figures 须为 0–6 个（当前 {len(figs)} 个）")
            bad_figs = set(figs) - b.images.keys()
            if bad_figs:
                errors.append(f"第 {idx} 步 figures 含未知 F 编号: {sorted(bad_figs)}")

        for item in ans["pacing"]["withheldReveals"]:
            if not (1 <= item["partIndex"] <= len(ans["steps"]) and item["detail"].strip() and item["whyDelayed"].strip()):
                errors.append("pacing.withheldReveals 条目 partIndex 越界或文字为空")
        for bd in ans["boundaries"]:
            if not (bd["label"].strip() and bd["gap"].strip() and bd["neededEvidence"].strip()):
                errors.append("boundaries 字段不能为空")
            bad_bd = set(bd["refs"]) - b.refs.keys()
            if bad_bd:
                errors.append(f"boundaries.refs 含未知 R 编号: {sorted(bad_bd)}")
        c.require(not errors, "；".join(errors))

    role_note = (
        "\n本次构建竞争性第二种读法（rival），请围绕 status=='rival' 候选构思与前一条路径显著分叉的叙事脊梁。"
        if mode == "rival"
        else ""
    )
    extra = "本次 whole=true，解除 1–2 步限制，按全篇要求编写。" if (request and request.get("whole")) else ""
    label = "构建第二种竞争性叙事脊梁" if mode == "rival" else ("带着问题规划阅读结构" if request else "规划全篇叙事脊梁")
    spine = run.ask(
        label,
        ARCHITECT_GUIDE + c.transfer_guide(request) + extra + role_note,
        material,
        ARCHITECT_LLM,
        validate,
        salt=f"{salt}:{mode}",
        tier="deep",
    )
    if request and request.get("anchors"):
        first = spine["steps"][0]
        first["refs"] = list(dict.fromkeys([*request["anchors"], *first["refs"]]))
    if request and request.get("figure"):
        first = spine["steps"][0]
        first["figures"] = list(dict.fromkeys([request["figure"], *first["figures"]]))
    return spine


def _check_v2_scene(scene, refs, figures):
    c.check_scene(scene, refs, figures)
    for para in scene["paragraphs"]:
        voice = para["voice"]
        if voice == "source":
            c.require(
                any(refs[r]["kind"] == "source" for r in para["refs"]),
                "标注为 source 的段落必须至少附带一条 source 原文依据",
            )
    bn = scene["boundaryNote"]
    c.require(bool(bn["title"].strip() and bn["text"].strip()), "boundaryNote 标题和正文不能为空")
    c.require(set(bn["refs"]) <= refs.keys(), "boundaryNote.refs 超出本步依据范围")


def _compose_v2_step(run, spine, i, blueprint, request=None, corrections=None, salt=""):
    b = run.book
    step = spine["steps"][i]
    refs, figures, material = c.evidence_pack(b, step)
    if corrections:
        material += corrections(refs)
    allowed = {r: b.refs[r] for r in refs}
    outline = {k: spine[k] for k in ("question", "throughline", "returnTo")}
    outline["steps"] = [s["title"] + " · " + s["lead"] for s in spine["steps"]]
    brief = c.encode(dict(plan=outline, step=step, request=request))
    checks = lambda a: _check_v2_scene(a, allowed, figures)
    hint = ""
    pages = list(dict.fromkeys(b.f["figures"][b.images[k]]["page"] for k in step["figures"]))
    for attempt in range(3):
        written = run.ask(
            "编创 · " + step["title"],
            V2_AUTHOR_GUIDE + c.transfer_guide(request),
            brief + hint + "\n" + material,
            V2_SCENE,
            checks,
            salt=f"{salt}:s{i}:a{attempt}",
            pages=pages,
            tier="deep",
        )
        pictured = [b.f["figures"][b.images[k["figure"]]]["page"] for k in written["visual"]["items"] if k["figure"]]
        checked_pages = list(dict.fromkeys(pages + pictured))

        def validate_review(review):
            checks(c.apply_edits(written, review)[0])

        context = c.encode(request) if request else ""
        result = run.ask(
            "对读 · " + step["title"],
            c.REVIEW_GUIDE + c.transfer_guide(request),
            context + "候选\n" + c.encode(written) + "\n依据\n" + material,
            c.REVIEW,
            validate_review,
            salt=f"{salt}:r{i}:a{attempt}",
            pages=checked_pages,
            tier="fast",
        )
        if result["verdict"] != "rewrite":
            break
        hint = "\n前稿需重写。反馈：" + result["note"] + "\n前稿：" + c.encode(written)
    else:
        raise ValueError("对读后仍需重写 " + step["title"] + " · " + result["note"])

    scene, review = c.apply_edits(written, result)
    # Build interactive exhibit only when the blueprint requests one; skip completely for pure-prose sections.
    if blueprint is None or blueprint.get("kind") == "none":
        exhibit = None
    else:
        step_ctx = {
            "partIndex": i + 1,
            "title": step["title"],
            "pivot": step["pivot"],
            "lead": step["lead"],
            "quotation": scene["quotation"],
            "paragraphs": scene["paragraphs"],
            "boundaryNote": scene["boundaryNote"],
        }
        page_images = []
        if checked_pages:
            try:
                arch = folio.archive_for(run.work)
                from . import work_reader
                page_images = [work_reader.page_file(arch, p) for p in checked_pages[:4]]
            except Exception:
                page_images = []
        exhibit_raw = visual_conception.build_exhibit(
            run,
            step_ctx,
            blueprint,
            refs,
            figures,
            tier="deep",
            images=page_images,
        )
        exhibit = _resolve_aliases(exhibit_raw, b.keys, b.images) if exhibit_raw is not None else None

    # Convert R/F aliases in scene prose, quotation, visual, graph, boundaryNote to canonical IDs.
    scene["quotation"]["ref"] = b.keys[scene["quotation"]["ref"]]
    for row in scene["paragraphs"]:
        row["refs"] = [b.keys[r] for r in row["refs"]]
        row["epistemicKind"] = row["voice"]
    for row in scene["graph"]["sources"]:
        row["refs"] = [b.keys[r] for r in row["refs"]]
    for item in scene["visual"]["items"]:
        item["ref"] = b.keys[item["ref"]]
        item["figure"] = b.images.get(item["figure"], "")
    scene["boundaryNote"]["refs"] = [b.keys[r] for r in scene["boundaryNote"]["refs"]]

    part_out = dict(
        scene,
        exhibit=exhibit,
        review=review,
        imagePages=checked_pages,
        readRefs=[b.keys[r] for r in refs],
        readFigures=[b.images[k] for k in figures],
    )
    layout = (blueprint or {}).get("layout") or step.get("layout")
    if layout in visual_conception.PART_LAYOUTS:
        part_out["layout"] = layout
    elif exhibit is None:
        part_out["layout"] = "quiet_prose"
    return part_out


def _normalize_screenshots(shots, visuals_dir):
    visuals_dir.mkdir(parents=True, exist_ok=True)
    normalized = []
    for idx, s in enumerate(shots or (), 1):
        sid = str(s.get("id") or f"shot-{idx}")
        label = str(s.get("label") or sid)
        png_path = s.get("pngPath") or ""
        html_path = s.get("htmlPath") or ""
        if png_path and Path(png_path).is_file():
            asset_name = f"{sid}.png"
            dest = visuals_dir / asset_name
            try:
                if Path(png_path).resolve() != dest.resolve():
                    shutil.copy2(png_path, dest)
                final_path = str(dest)
            except OSError:
                asset_name = Path(png_path).name
                final_path = str(png_path)
        else:
            asset_name = Path(html_path).name if html_path else f"{sid}.html"
            final_path = str(html_path)
        normalized.append(
            {
                "id": sid,
                "label": label,
                "assetName": asset_name,
                "path": final_path,
            }
        )
    return normalized


def _collect_packet_assets(run, ref_map):
    collected = []
    seen = set()
    for stats in list(run.log.values()) + ([run.last_stats] if run.last_stats else []):
        for item in (stats or {}).get("assets", []) or ():
            row = _resolve_aliases(deepcopy(item), ref_map, {})
            aid = row.get("id")
            if aid and aid not in seen:
                seen.add(aid)
                collected.append(row)
    return collected


def _build_single_reading(run, spine, dossier_canon, request=None, corrections=None, salt="", visuals_subdir="visuals"):
    b = run.book
    # Collect union of allowed R/F aliases across spine steps + boundaries + reopenRef.
    allowed_r = set()
    allowed_f = set()
    for step in spine["steps"]:
        step_refs, step_figs, _ = c.evidence_pack(b, step)
        allowed_r.update(step_refs)
        allowed_f.update(step_figs)
    if spine.get("reopenRef"):
        allowed_r.add(spine["reopenRef"])
    for bd in spine.get("boundaries", []):
        allowed_r.update(bd.get("refs", []))
    allowed_r_list = sorted(allowed_r)
    allowed_f_list = sorted(allowed_f)

    parts_outline = [
        {
            "partIndex": idx,
            "title": st["title"],
            "pivot": st["pivot"],
            "lead": st["lead"],
            "refs": st["refs"],
            "figures": st["figures"],
        }
        for idx, st in enumerate(spine["steps"], 1)
    ]
    brief = {
        "title": spine["title"],
        "question": spine["question"],
        "opening": spine["opening"],
        "throughline": spine["throughline"],
        "selectionReason": dossier_canon["selectionReason"],
        "boundaries": _resolve_aliases(spine["boundaries"], b.keys, b.images),
    }

    conception_raw = visual_conception.conceive_visual_system(
        run,
        brief,
        parts_outline,
        allowed_r_list,
        allowed_f_list,
        tier="deep",
    )
    conception = _resolve_aliases(conception_raw, b.keys, b.images)
    bp_by_part = {bp["partIndex"]: bp for bp in conception_raw["exhibitBlueprints"]}

    run.preview(
        fingerprint=b.f["fingerprint"],
        question=spine["question"],
        steps=[dict(title=s["title"], refs=[b.keys[k] for k in s["refs"]]) for s in spine["steps"]],
    )

    def unfold(i):
        result = _compose_v2_step(run, spine, i, bp_by_part.get(i + 1), request, corrections, salt=salt)
        run.preview(**{str(i): dict(visual=result["visual"], paragraphs=result["paragraphs"])})
        return result

    scenes = run.steps(unfold, range(len(spine["steps"])))
    finale = c.join(run, spine, scenes, request)
    parts = [
        dict(scene, **{k: step[k] for k in ("title", "pivot", "sections", "design")})
        for step, scene in zip(spine["steps"], scenes)
    ]

    exhibits = [p["exhibit"] for p in parts]
    visuals_dir = c.CACHE / run.work / visuals_subdir
    archive_root, _ = _archive_read_mounts(run.work)
    audited_conception, audited_exhibits, audit_info = visual_audit.audit_visuals(
        run,
        conception,
        exhibits,
        figures_map=b.f["figures"],
        out_dir=visuals_dir,
        archive_root=archive_root,
        max_rounds=2,
        allowed_refs=b.f["references"].keys(),
        allowed_figures=b.f["figures"].keys(),
    )
    for part, ex in zip(parts, audited_exhibits):
        part["exhibit"] = ex

    audit_record = {
        "method": audit_info.get("method", "geometry"),
        "verdict": audit_info.get("verdict", "pass"),
        "note": audit_info.get("note", ""),
        "rounds": audit_info.get("rounds", []),
        "screenshots": _normalize_screenshots(audit_info.get("screenshots", []), visuals_dir),
    }

    return {
        "title": spine["title"],
        "question": spine["question"],
        "opening": finale["opening"],
        "throughline": finale["throughline"],
        "returnTo": finale["returnTo"],
        "reopenRef": b.keys.get(spine["reopenRef"], spine["reopenRef"]),
        "pacing": spine["pacing"],
        "boundaries": _resolve_aliases(spine["boundaries"], b.keys, b.images),
        "palette": audited_conception["palette"],
        "typography": audited_conception["typography"],
        "landscape": audited_conception["landscape"],
        "parts": parts,
        "links": finale["links"],
        "experiment": finale["experiment"],
        "review": finale["review"],
        "visualConception": {
            "centralRelation": audited_conception["centralRelation"],
            "proposals": audited_conception["proposals"],
            "exhibitBlueprints": audited_conception["exhibitBlueprints"],
        },
        "visualAudit": audit_record,
    }


def _final_cross_session_audit(run, content, salt=""):
    """Stage 6 (deep tier, strictly --no-tools): independent final verification."""
    b = run.book
    used_canon = set()
    for part in content["parts"]:
        used_canon.update(c.scene_refs(part))
    for rival in content.get("rivalReadings", []):
        for part in rival.get("parts", []):
            used_canon.update(c.scene_refs(part))
    for bd in content.get("boundaries", []):
        used_canon.update(bd.get("refs", []))
    used_canon.add(content["reopenRef"])

    canon_to_r = {v: k for k, v in b.keys.items()}
    evidence_lines = []
    total = 0
    for cid in sorted(used_canon):
        rk = canon_to_r.get(cid)
        if not rk:
            continue
        row = b.refs[rk]
        block = f"{cid} [{row['kind']}] {row['locator']}\n{row['text']}\n"
        if total + len(block) > 60000:
            break
        evidence_lines.append(block)
        total += len(block)

    used_figs = {
        fid
        for part in content["parts"]
        for fid in part.get("readFigures", [])
    } | {
        fid
        for rival in content.get("rivalReadings", [])
        for part in rival.get("parts", [])
        for fid in part.get("readFigures", [])
    }
    fig_lines = [
        f"{fid} {v['locator']} {v['text'][:240]}"
        for fid, v in b.f["figures"].items()
        if fid in used_figs
    ]

    def _summarize_parts(parts_list):
        return [
            {
                "title": p["title"],
                "quotation": p["quotation"],
                "paragraphs": p["paragraphs"],
                "boundaryNote": p["boundaryNote"],
                "exhibitMeta": (
                    {
                        "kind": p["exhibit"]["kind"],
                        "title": p["exhibit"]["title"],
                        "epistemicNote": p["exhibit"]["epistemicNote"],
                    }
                    if p.get("exhibit") is not None
                    else None
                ),
            }
            for p in parts_list
        ]

    draft_summary = {
        "title": content["title"],
        "question": content["question"],
        "opening": content["opening"],
        "throughline": content["throughline"],
        "returnTo": content["returnTo"],
        "boundaries": content["boundaries"],
        "parts": _summarize_parts(content["parts"]),
    }
    if content.get("rivalReadings"):
        draft_summary["rivalDivergence"] = content.get("rivalDivergence", [])
        draft_summary["rivalReadings"] = [
            {
                "title": r["title"],
                "question": r["question"],
                "parts": _summarize_parts(r["parts"]),
            }
            for r in content["rivalReadings"]
        ]

    payload = (
        "成稿摘要\n"
        + c.encode(draft_summary)
        + "\n相关原文与笔记\n"
        + "".join(evidence_lines)
        + ("\n相关图版说明\n" + "\n".join(fig_lines) if fig_lines else "")
    )

    def validate(audit):
        c.check_shape(audit, c.REVIEW)
        c.require(bool(audit["note"].strip()), "终审说明不能为空")
        if audit["verdict"] == "rewrite":
            return
        edited, _ = c.apply_edits(content, audit)
        c.check_edition(edited, b.f)

    result = run.ask(
        "独立跨会话终审",
        FINAL_AUDIT_GUIDE,
        payload,
        c.REVIEW,
        validate,
        salt=f"{salt}:final-audit",
        tier="deep",
    )
    if result["verdict"] == "rewrite":
        raise ValueError("终审未通过，需重新编创 · " + result["note"])
    edited, applied = c.apply_edits(content, result)
    # Keep paragraphs[*].epistemicKind synced if text changed (voice didn't change)
    prev_note = edited["review"].get("note", "")
    merged_note = (prev_note + "\n[终审] " + applied["note"]).strip() if prev_note else applied["note"]
    edited["review"] = {
        "verdict": applied["verdict"],
        "note": merged_note,
        "edits": [*edited["review"].get("edits", []), *applied.get("edits", [])],
    }
    return edited


def _compute_revision_diff(run, against_row, new_content, question):
    """Build structured revisionDiff comparing against_row (v1 or v2) vs new_content."""
    old_c = against_row["content"]
    payload = {
        "question": question,
        "before": {
            "edition": against_row["id"],
            "schemaVersion": old_c.get("schemaVersion", 1),
            "title": old_c.get("title", ""),
            "question": old_c.get("question", ""),
            "opening": old_c.get("opening", ""),
            "throughline": old_c.get("throughline", ""),
            "returnTo": old_c.get("returnTo", ""),
            "parts": [
                {
                    "title": p.get("title", ""),
                    "pivot": p.get("pivot", ""),
                    "quotation": (p.get("quotation") or {}).get("excerpt", ""),
                }
                for p in old_c.get("parts", [])
            ],
        },
        "after": {
            "title": new_content.get("title", ""),
            "question": new_content.get("question", ""),
            "opening": new_content.get("opening", ""),
            "throughline": new_content.get("throughline", ""),
            "returnTo": new_content.get("returnTo", ""),
            "parts": [
                {
                    "title": p.get("title", ""),
                    "pivot": p.get("pivot", ""),
                    "quotation": (p.get("quotation") or {}).get("excerpt", ""),
                }
                for p in new_content.get("parts", [])
            ],
        },
    }

    def validate(ans):
        c.require(bool(ans["summary"].strip()), "revisionDiff.summary 不能为空")
        for ch in ans["changes"]:
            for k in ("area", "before", "after", "why"):
                c.require(bool(ch[k].strip()), f"revisionDiff.change.{k} 不能为空")
        c.require(all(isinstance(s, str) and s.strip() for s in ans["stillHolds"]), "stillHolds 不能包含空项")

    diff = run.ask(
        "对照旧版生成修订说明",
        "比较同一作品前后两版研读（无论旧版为 v1 或 v2），客观指出改动之处、原因及依然成立的基础。不编造新证据。",
        c.encode(payload),
        REVISION_DIFF_LLM,
        validate,
        salt=against_row["id"],
        tier="fast",
    )
    return {
        "againstEdition": against_row["id"],
        "againstTitle": old_c.get("title", ""),
        "question": question or new_content.get("question", ""),
        "summary": diff["summary"],
        "before": diff["before"],
        "after": diff["after"],
        "changes": diff["changes"],
        "stillHolds": diff["stillHolds"],
    }


def produce_v2(
    work,
    *,
    question="",
    token="",
    scene=None,
    ref="",
    conditions="",
    related=(),
    transfer=None,
    whole=False,
    against="",
    entry="",
    figure="",
    lens=None,
    off=None,
    fresh="",
    expected="",
    job=None,
    verbose=False,
    packets=False,
    runtime=None,
) -> dict:
    """Autonomous 6-stage Locus v2 editorial composition for a single work."""
    rt_overrides = _runtime_overrides(runtime)
    rt = config.runtime_config(rt_overrides)
    run = c.Run(
        work,
        job,
        verbose,
        packets,
        backend=rt_overrides.get("backend"),
        model=rt_overrides.get("model"),
        fast_model=rt_overrides.get("fast_model"),
        effort=rt_overrides.get("effort"),
        fast_effort=rt_overrides.get("fast_effort"),
    )
    b = run.book
    c.require(not expected or b.f["fingerprint"] == expected, "档案已变化，请刷新")
    request = c.request_context(run, question, token, scene, ref, conditions, related)
    c.require(
        isinstance(whole, bool) and (request or not (whole or entry or figure or off or lens is not None)),
        "请填写重读问题",
    )
    c.require(not against or (whole and against != token), "比较需要全篇重读和同书另一版本")

    active_model = _active_model_label(rt)
    active_effort = rt["deep"]["effort"]
    if not fresh and not request and not transfer:
        existing = c.open_edition(work)
        if existing and (packets or (existing.get("model"), existing.get("effort")) == (active_model, active_effort)):
            old = existing["content"]
            if old.get("schemaVersion") == 2 and old.get("fingerprint") == b.f["fingerprint"]:
                c.check_edition(old, b.f)
                run.event("复用已完成的 v2 全篇版本")
                return existing

    if transfer:
        c.require(request and work != transfer["work"], "迁移需要问题和另一部作品")
        request["methodFrom"] = c.borrowed_method(transfer)

    prior = c.prior_edition(run, fresh) if fresh and not request else None
    base = c.open_edition(work, token or (prior or {}).get("id", ""))
    if base and base["content"]["fingerprint"] != b.f["fingerprint"]:
        base = None
    if request and base and not token:
        token = base["id"]
        request.update(previousQuestion=base["content"]["question"], previousConclusion=base["content"]["returnTo"])
    comparison = c.open_edition(work, against) if against else None

    desk = research.Desk(run, base, comparison)
    if request:
        desk.focus(request, base, whole, off, figure, lens, entry)

    full = not request or whole
    # Stage 1: fast-tier full-archive scout
    points, direct = scout_work(run, request=request, reuse=bool(request or prior))

    # Stage 2: deep-tier controlled exploration & falsification
    if full:
        dossier_canon, dossier_raw = discover_and_vet(run, points, direct, request=request, salt=fresh)
    else:
        dossier_canon, dossier_raw = _request_dossier(run, request)

    # Stage 3: primary narrative spine (+ rival spine if rival_pair)
    primary_spine = architect_reading(run, points, direct, dossier_raw, request=request, prior=prior, salt=fresh, mode="primary")

    # Stage 4 & 5: visual conception + authored movements + exhibits + join + visual audit
    primary_reading = _build_single_reading(
        run,
        primary_spine,
        dossier_canon,
        request=request,
        corrections=desk.corrections,
        salt=fresh,
        visuals_subdir="visuals",
    )

    survey_canon = [dict(thought=x["thought"], refs=[b.keys[k] for k in x["refs"]]) for x in points]
    assets = _collect_packet_assets(run, b.keys)

    content = {
        "schemaVersion": 2,
        "work": work,
        "fingerprint": b.f["fingerprint"],
        "sourceStatus": b.f["sourceStatus"],
        "survey": survey_canon,
        "editorialDossier": dossier_canon,
        "assets": assets,
        **primary_reading,
    }

    if dossier_canon["decision"] == "rival_pair":
        rival_prior = {
            "title": primary_reading["title"],
            "question": primary_reading["question"],
            "throughline": primary_reading["throughline"],
            "returnTo": primary_reading["returnTo"],
        }
        rival_spine = architect_reading(
            run, points, direct, dossier_raw, request=request, prior=rival_prior, salt=fresh, mode="rival"
        )
        rival_reading = _build_single_reading(
            run,
            rival_spine,
            dossier_canon,
            request=request,
            corrections=desk.corrections,
            salt=f"{fresh}:rival",
            visuals_subdir="visuals-rival",
        )
        div = run.ask(
            "对照两种势均力敌的读法",
            "简要指出第一条主读法与第二种竞争读法在材料、推论与结论上的核心分歧所在，以及各自成立的条件。",
            c.encode(
                {
                    "primary": {k: primary_reading[k] for k in ("title", "question", "throughline", "returnTo")},
                    "rival": {k: rival_reading[k] for k in ("title", "question", "throughline", "returnTo")},
                }
            ),
            RIVAL_DIVERGENCE_LLM,
            lambda a: c.require(bool(a["divergences"]) and bool(a["rivalSummary"].strip()), "须给出分歧点"),
            salt=f"{fresh}:div",
            tier="fast",
        )
        rival_reading["rivalDivergence"] = div["rivalSummary"]
        content["rivalReadings"] = [rival_reading]
        content["rivalDivergence"] = div["divergences"]

    if request:
        content["from"] = {
            "question": question,
            "edition": token,
            "whole": whole,
            "against": against,
            "entry": entry,
            "figure": figure,
            "lens": lens,
            "off": off or {},
            "scene": scene,
            "ref": ref,
            "conditions": conditions,
            "refs": [b.keys[k] for k in request.get("anchors", [])],
        }
        if request.get("methodFrom"):
            content["from"]["method"] = request["methodFrom"]

    against_row = comparison or (base if (request and whole) else None)
    if against_row:
        content["previous"] = {"id": against_row["id"], "title": against_row["content"].get("title", "")}
        content["revisionDiff"] = _compute_revision_diff(run, against_row, content, question)

    # Stage 6: independent cross-session final audit (--no-tools)
    content = _final_cross_session_audit(run, content, salt=fresh)
    final_assets = _collect_packet_assets(run, b.keys)
    if len(final_assets) > len(content.get("assets", [])):
        content["assets"] = final_assets

    c.check_edition(content, folio.build(work))
    c.require(not job or not job.get("stopping"), "编创已暂停。已完成的步骤仍可复用。")
    key = digest(content)
    ident = key[:40] if not request else secrets.token_hex(20)
    supplied = any(item.get("origin") == "packet" for item in run.log.values())
    result = {
        "id": ident,
        "digest": key,
        "content": content,
        "createdAt": c.now(),
        "model": "编创包" if supplied else active_model,
        "effort": "" if supplied else active_effort,
        "calls": run.log,
        "surveyFrom": run.survey_from,
        "notesCount": len(b.notes()),
    }
    home = c.branch_store(work) if request else c.destination(work)
    if (home / (ident + ".json")).is_file():
        result = c.open_edition(work, ident)
    else:
        c.save(home / (ident + ".json"), result)
    if not request:
        c.save(home / "current.json", {"id": ident})
    run.event("编创完成")
    return result


def _probes_path(scope, ident):
    ident = safe_id(ident)
    if scope == "work":
        return wiki.PALACE_ROOT / "personal" / ident / "probes.json"
    if scope == "concept":
        return wiki.PALACE_ROOT / "personal" / "concepts" / ident / "probes.json"
    raise ValueError(f"不支持的追查范围: {scope!r}")


def list_probes(scope, ident) -> list:
    """List persisted local reader probes for a work or concept."""
    path = _probes_path(scope, ident)
    if not path.is_file():
        return []
    try:
        data = read_json(path)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def probe_local(scope, ident, *, question, edition="", part=None, ref="", excerpt="", runtime=None) -> dict:
    """Two-speed (fast -> optional deep explore) local check for '就地追查这一处'."""
    q_text = str(question or "").strip()
    c.require(bool(q_text), "请写下要追查的问题")
    ident = safe_id(ident)
    rt_overrides = _runtime_overrides(runtime)

    if scope == "work":
        row = c.open_edition(ident, edition) if edition else c.open_edition(ident)
        book = c.book_for(ident, row)
        refs_dict = book.get("references", {})
        seed_refs = []
        if ref and ref in refs_dict:
            seed_refs.append(ref)
        if row and part is not None and isinstance(part, int) and 1 <= part <= len(row["content"].get("parts", [])):
            for r in c.scene_refs(row["content"]["parts"][part - 1]):
                if r in refs_dict and r not in seed_refs:
                    seed_refs.append(r)
        if not seed_refs:
            seed_refs = list(refs_dict.keys())[:4]
        # Gather paired/adjacent refs on same page or section
        target_secs = {sid for r in seed_refs[:2] for sid in refs_dict[r].get("sectionIds", [])}
        target_pages = {refs_dict[r].get("page") for r in seed_refs[:2] if refs_dict[r].get("page")}
        for r, meta in refs_dict.items():
            if len(seed_refs) >= 8:
                break
            if r not in seed_refs and (
                (meta.get("page") and meta["page"] in target_pages)
                or target_secs.intersection(meta.get("sectionIds", []))
            ):
                seed_refs.append(r)
        alias_to_id = {f"R{i + 1}": r for i, r in enumerate(seed_refs)}
        id_to_alias = {v: k for k, v in alias_to_id.items()}
        passages = "\n".join(
            f"{id_to_alias[r]} [{refs_dict[r]['kind']}] {refs_dict[r]['locator']}\n{refs_dict[r]['text']}\n"
            for r in seed_refs
        )
        _, mounts = _archive_read_mounts(ident)
        cache_dir = c.CACHE / ident / "probes"
    elif scope == "concept":
        from . import concepts

        loaded = concepts.load_concept(ident, edition)
        books = loaded.get("books", {})
        all_refs = {}
        for wid, bk in books.items():
            for rid, rmeta in bk.get("references", {}).items():
                all_refs[f"{wid}:{rid}"] = rmeta
        seed_refs = []
        if ref and ref in all_refs:
            seed_refs.append(ref)
        ed = loaded.get("edition") or loaded.get("concept")
        shifts = (ed or {}).get("content", {}).get("shifts", [])
        if part is not None and isinstance(part, int) and 1 <= part <= len(shifts):
            for r in shifts[part - 1].get("refs", []):
                if r in all_refs and r not in seed_refs:
                    seed_refs.append(r)
        if not seed_refs:
            seed_refs = list(all_refs.keys())[:6]
        alias_to_id = {f"R{i + 1}": r for i, r in enumerate(seed_refs[:8])}
        id_to_alias = {v: k for k, v in alias_to_id.items()}
        passages = "\n".join(
            f"{id_to_alias[r]} [{all_refs[r]['kind']}] {all_refs[r]['locator']}\n{all_refs[r]['text']}\n"
            for r in seed_refs[:8]
        )
        mounts = {}
        for wid in books:
            _, w_mounts = _archive_read_mounts(wid)
            for name, target in w_mounts.items():
                mounts[f"works/{wid}/{name}"] = target
        cache_dir = concepts._concept_cache() / ident / "probes"
    else:
        raise ValueError(f"不支持的追查范围: {scope!r}")

    prompt = (
        "你是学术作品的就地核查助手。读者在阅读中对某一处提出即时追问。"
        "严格依据所附段落回答（不可编造未给出的内容），用 boundary 说明这处局部材料的限度。"
        "仅当现有局部摘录确实不足以核实且必须翻检同书更广章节或 source.md 原文时，将 needsDeep 设为 true 并在 searchHints 给出检索词。\n\n"
        f"读者问题：{q_text}\n"
        + (f"选定片段：{excerpt}\n" if excerpt else "")
        + f"\n可用依据：\n{passages}"
    )

    def validate_fast(ans):
        c.require(bool(ans["answer"].strip() and ans["boundary"].strip()), "answer 与 boundary 不能为空")
        c.require(set(ans["refs"]) <= alias_to_id.keys(), "refs 须取自所列 R 编号")

    fast_ans, _ = runner.ask_json(
        prompt,
        PROBE_FAST_SCHEMA,
        tier="fast",
        cache_dir=cache_dir,
        validate=validate_fast,
        salt=digest([scope, ident, edition, part, ref, excerpt, q_text]),
        name="就地追查 · 快速核对",
        backend=rt_overrides.get("backend"),
        model=rt_overrides.get("fast_model"),
        effort=rt_overrides.get("fast_effort"),
    )

    tier_used = "fast"
    final_answer = fast_ans["answer"]
    final_boundary = fast_ans["boundary"]
    final_refs = [alias_to_id[r] for r in fast_ans["refs"]] or ([ref] if ref else [])

    if fast_ans["needsDeep"] and mounts:
        deep_prompt = (
            "局部摘录不足以定论。请使用只读工具检索挂载档案中的 source.md 与相关章节笔记，给出严谨核查。\n"
            f"读者问题：{q_text}\n"
            + (f"选定片段：{excerpt}\n" if excerpt else "")
            + f"检索提示：{', '.join(fast_ans['searchHints'])}\n"
            + f"初步依据：\n{passages}"
        )

        def validate_deep(ans):
            c.require(bool(ans["answer"].strip() and ans["boundary"].strip()), "answer 与 boundary 不能为空")
            c.require(set(ans["refs"]) <= alias_to_id.keys(), "refs 须取自所列 R 编号")

        deep_ans, _ = runner.explore_readonly(
            deep_prompt,
            PROBE_DEEP_SCHEMA,
            read_mounts=mounts,
            tier="deep",
            max_tool_calls=8,
            cache_dir=cache_dir,
            validate=validate_deep,
            salt=digest([scope, ident, edition, part, ref, excerpt, q_text, "deep"]),
            name="就地追查 · 深读核证",
            backend=rt_overrides.get("backend"),
            model=rt_overrides.get("model"),
            effort=rt_overrides.get("effort"),
        )
        tier_used = "deep"
        final_answer = deep_ans["answer"]
        final_boundary = deep_ans["boundary"]
        final_refs = [alias_to_id[r] for r in deep_ans["refs"]] or final_refs

    record = {
        "id": "pr-" + secrets.token_hex(8),
        "scope": scope,
        "ident": ident,
        "edition": edition,
        "part": part,
        "ref": ref,
        "excerpt": excerpt,
        "question": q_text,
        "answer": final_answer,
        "boundary": final_boundary,
        "refs": list(dict.fromkeys(r for r in final_refs if r)),
        "epistemicKind": "reader",
        "tierUsed": tier_used,
        "at": c.now(),
    }
    path = _probes_path(scope, ident)
    existing = list_probes(scope, ident)
    c.save(path, [record, *existing][:100])
    return record
