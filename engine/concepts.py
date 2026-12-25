"""Cross-work Concept Travel engine: screening, multi-work exploration, return-trip verification, and visual theatre."""

from copy import deepcopy
import hashlib
from pathlib import Path
import re
import secrets
import shutil
import threading

from . import composition as c, config, folio, runner, visual_audit, visual_conception, wiki
from .catalog import HOME, digest, read_json, safe_id
from .generation import _array as arr, _object as obj, _STRING as S, _STRINGS as many


_DEFAULT_PALACE_ROOT = wiki.PALACE_ROOT
_DEFAULT_HOME = HOME
CONCEPTS_DIR = _DEFAULT_PALACE_ROOT / "concepts"
PERSONAL_CONCEPTS_DIR = _DEFAULT_PALACE_ROOT / "personal" / "concepts"
CONCEPT_CACHE = _DEFAULT_HOME / ".cache" / "concepts"
JOBS = {}

_INT = {"type": "integer"}
_NULLABLE_INT = {"type": ["integer", "null"]}

SELECTED_WORK_SCHEMA = obj(workId=S, title=S, role=S, reason=S)
EXCLUDED_WORK_SCHEMA = obj(workId=S, title=S, reason=S)
SCREEN_LLM = obj(
    scopeDecision=c.enum("deep-single", "cross-work"),
    selectedWorks=arr(SELECTED_WORK_SCHEMA),
    excludedWorks=arr(EXCLUDED_WORK_SCHEMA),
)

SHIFT_PARAGRAPH = obj(text=S, refs=many, voice=c.enum("source", "note", "author", "editor", "hypothesis"))
SHIFT_BOUNDARY_NOTE = obj(title=S, text=S, refs=many)
SHIFT_LLM = obj(
    id=S,
    workId=S,
    workTitle=S,
    operation=c.enum(*visual_conception.DRIFT_OPERATIONS),
    heading=S,
    detail=S,
    refs=many,
    tension=S,
    quotation=obj(ref=S, excerpt=S, translation=S),
    paragraphs=arr(SHIFT_PARAGRAPH),
    boundaryNote=SHIFT_BOUNDARY_NOTE,
)
SHIFT_OUTCOMES = ("reframed", "narrowed", "dissolved", "no_shift")

RETURN_TRIP_LLM = {
    "type": "object",
    "properties": {
        "workId": S,
        "workTitle": S,
        "ref": S,
        "excerpt": S,
        "beforeReading": S,
        "afterReading": S,
        "whyChanged": S,
        "sourceRef": S,
        "sourceExcerpt": S,
        "noteRef": S,
        "noteExcerpt": S,
        "part": _NULLABLE_INT,
        "triggerDetail": S,
        "shiftOutcome": c.enum(*SHIFT_OUTCOMES),
        "reopenedPremises": many,
    },
    "required": ["workId", "workTitle", "ref", "excerpt", "beforeReading", "afterReading", "whyChanged"],
    "additionalProperties": True,
}
CONCEPT_BOUNDARY_LLM = obj(label=S, gap=S, neededEvidence=S, refs=many)
EXPLORE_CONCEPT_LLM = obj(
    title=S,
    question=S,
    opening=S,
    throughline=S,
    returnTo=S,
    shifts=arr(SHIFT_LLM),
    returnTrip=RETURN_TRIP_LLM,
    boundaries=arr(CONCEPT_BOUNDARY_LLM),
)

EXPLORE_CONCEPT_GUIDE = """你是跨书概念研读（Concept Travel）的主编。使用只读工具查看 works/<workId>/ 下的材料，始终把**给人读**放在第一位。
任务：
1. 追踪「{concept}」在选中作品间的移动：每个停靠幕（shifts，至少 2 幕，id 用简短英文如 s1, s2）须标出 operation（anchor/split/narrow/reframe/collide/boundary/return_reread）、对应作品 workId、heading、detail、tension、quotation、带 voice 的 paragraphs 与 boundaryNote。
   - quotation.excerpt 必须从所引 C 编号正文**逐字连续复制 6–360 个字符**（优先 12–140 字符，不删改、不加省略号、不补字）。
   - 读者可见文案**严禁泄露任何 C/CF/R/F 内部编号（如 C5、C13、CF1、F2）或后台施工语言**。
2. 严格区分六层出处：只有 C 行标明 kind=='source' 的编号才可用于 voice=='source'；纯笔记作品或 note/synthesis/contradictions 片段禁止标为 voice=='source'，更绝不可把精读笔记标作原诗或原文。
3. 构建 returnTrip 回到第一部作品 {first_work}（{first_title}）的一处具体落点：
   - ref 必须属于第一部作品，returnTrip.excerpt 必须从该条 C 编号正文逐字连续复制至少 6 个字符；
   - 若第一部作品存在原诗/原文（kind=='source'），强烈建议同时分离给出 sourceRef（严格指向 kind=='source'）与 sourceExcerpt，以及精读笔记 noteRef 与 noteExcerpt（如有），并填明 part（1 基节号）、triggerDetail（另一部作品里究竟哪个具体细节改变了理解）与 shiftOutcome（"reframed" 重框 / "narrowed" 收窄 / "dissolved" 破除表面类比 / "no_shift" 诚实止步）；
   - **写回门槛**：只有当另一部作品的细节真正深化、收窄或破除了原先的理解时才写回变化；若两书仅是表面同词巧合，允许诚实设 shiftOutcome="no_shift" 并明言到此为止，绝不勉强凑出虚假的“新发现”。
4. 在 boundaries 中坦诚标出跨书推论不能越过的证据边界。"""

CONCEPT_AUDIT_GUIDE = """你是跨作品 Concept 研读的独立终审者（严格不调用工具）。对照所附各部作品的真实原文、精读笔记与图注，核查：
1. 跨书引文与 returnTrip.excerpt（及 sourceExcerpt/noteExcerpt）是否逐字见于所引作品片段，未擅改或拼凑；
2. 原文与精读笔记是否严格分开：voice=="source" 必须确有对应作品的 source 原文支撑，returnTrip.sourceRef 绝不能把精读笔记冒充为原诗/原文；
3. 每次概念操作与 returnTrip.shiftOutcome 是否诚实保留各作品原境——不把一书的限定强加给另一书，也不为凑数把表面同词编造成实质改写；
4. 前台读者文案是否清除了 C5/CF1/R12/F2/哈希串等内部占位符与施工话术；
5. boundaries 是否诚实交代跨书对比不能跨越的材料边界。
无实质问题给 verdict="pass", edits=[]；仅文字局部修正给 verdict="correct" 并附合法 JSON Pointer；存在结构性捏造或越界给 verdict="rewrite"。"""

REVISION_CHANGE_LLM = obj(area=S, before=S, after=S, why=S)
CONCEPT_REVISION_LLM = obj(
    summary=S,
    before=S,
    after=S,
    changes=arr(REVISION_CHANGE_LLM),
    stillHolds=many,
)


def _concepts_dir():
    if CONCEPTS_DIR != _DEFAULT_PALACE_ROOT / "concepts":
        return CONCEPTS_DIR
    return wiki.PALACE_ROOT / "concepts"


def _personal_concepts_dir():
    if PERSONAL_CONCEPTS_DIR != _DEFAULT_PALACE_ROOT / "personal" / "concepts":
        return PERSONAL_CONCEPTS_DIR
    return wiki.PALACE_ROOT / "personal" / "concepts"


def _concept_cache():
    if CONCEPT_CACHE != _DEFAULT_HOME / ".cache" / "concepts":
        return CONCEPT_CACHE
    from . import catalog

    return catalog.HOME / ".cache" / "concepts"


def slugify(concept_text) -> str:
    """Deterministic safe lowercase slug + short hash for non-ASCII/mixed concept names."""
    text = str(concept_text or "").strip()
    if not text:
        raise ValueError("请填写概念名称或核心问题")
    ascii_part = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    short_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    if ascii_part and ascii_part.isascii():
        if any(ord(ch) > 127 for ch in text):
            slug = f"{ascii_part[:48]}-{short_hash}"
        else:
            slug = ascii_part[:64]
    else:
        slug = f"concept-{short_hash}"
    return safe_id(slug)


def _runtime_overrides(runtime):
    if not isinstance(runtime, dict):
        return {}
    keys = ("backend", "model", "fast_model", "effort", "fast_effort")
    return {k: runtime[k] for k in keys if runtime.get(k) is not None}


def _active_model_label(rt):
    if rt["backend"] == "codex":
        return rt["deep"]["model"]
    return f"{rt['deep']['provider']}/{rt['deep']['model']}"


class _ConceptRun:
    """Lightweight Run-compatible adapter for cross-work Concept pipelines."""

    def __init__(self, slug, *, job=None, verbose=False, packets=False, runtime=None):
        self.slug = slug
        self.cache = _concept_cache() / slug
        self.job = job
        self.verbose = verbose
        self.packets = packets
        self.lock = threading.Lock()
        self.log = {}
        self.last_stats = {}
        ov = _runtime_overrides(runtime)
        self.backend = ov.get("backend")
        self.model = ov.get("model")
        self.fast_model = ov.get("fast_model")
        self.effort = ov.get("effort")
        self.fast_effort = ov.get("fast_effort")

    def event(self, message, key=None, stats=None):
        with self.lock:
            if self.verbose:
                print(message, flush=True)
            if key:
                self.log[key] = stats
            if self.job:
                self.job.update(message=message, steps=len(self.log))

    def preview(self, **changes):
        if self.job:
            with self.lock:
                self.job.setdefault("preview", {}).update(changes)

    def ask(
        self,
        name,
        instruction,
        data,
        schema,
        validate,
        salt="",
        pages=(),
        plates=(),
        tier="deep",
        backend=None,
        model=None,
        effort=None,
    ):
        if self.job and self.job.get("stopping"):
            raise ValueError("编创已暂停。重试会复用本次已完成的步骤。")
        prompt = c.RULES + instruction + "\n" + data
        eff_backend = backend or self.backend
        eff_model = model or (self.fast_model if tier == "fast" else self.model)
        eff_effort = effort or (self.fast_effort if tier == "fast" else self.effort)
        self.event(name)
        answer, stats = runner.ask_json(
            prompt,
            schema,
            tier=tier,
            images=tuple(plates),
            timeout=1050,
            cache_dir=self.cache,
            validate=validate,
            salt=salt,
            name=name,
            backend=eff_backend,
            model=eff_model,
            effort=eff_effort,
            packets=self.packets,
            job=self.job,
        )
        stats = dict(stats)
        stats.setdefault("at", c.now())
        with self.lock:
            self.last_stats = stats
        key = stats.get("promptSha256") or digest(["concept", prompt, schema, tier, salt])
        label = " · 复用" if stats.get("cached") else (" · 编创包" if stats.get("origin") == "packet" else " · 完成")
        self.event(name + label, key, stats)
        return answer

    def explore(
        self,
        name,
        instruction,
        data,
        schema,
        validate,
        *,
        read_mounts,
        tier="deep",
        images=(),
        max_tool_calls=24,
        salt="",
        backend=None,
        model=None,
        effort=None,
    ):
        if self.job and self.job.get("stopping"):
            raise ValueError("编创已暂停。重试会复用本次已完成的步骤。")
        explore_rules = c.RULES.replace(
            "绝不调用工具。", "可在只读挂载目录 works/<workId>/ 内使用 read/grep/find/ls 核对各作品原文与笔记，严禁修改文件。"
        )
        prompt = explore_rules + instruction + "\n" + data
        eff_backend = backend or self.backend
        eff_model = model or (self.fast_model if tier == "fast" else self.model)
        eff_effort = effort or (self.fast_effort if tier == "fast" else self.effort)
        self.event(name)
        answer, stats = runner.explore_readonly(
            prompt,
            schema,
            read_mounts=read_mounts,
            tier=tier,
            images=images,
            timeout=720,
            max_tool_calls=max_tool_calls,
            cache_dir=self.cache,
            validate=validate,
            salt=salt,
            name=name,
            backend=eff_backend,
            model=eff_model,
            effort=eff_effort,
            packets=self.packets,
            job=self.job,
        )
        stats = dict(stats)
        stats.setdefault("at", c.now())
        with self.lock:
            self.last_stats = stats
        key = stats.get("promptSha256") or digest(["concept-explore", prompt, schema, tier, salt])
        label = " · 复用" if stats.get("cached") else (" · 编创包" if stats.get("origin") == "packet" else " · 完成")
        self.event(name + label, key, stats)
        return answer, stats


def _resolve_aliases(node, ref_map, fig_map):
    if isinstance(node, list):
        return [_resolve_aliases(item, ref_map, fig_map) for item in node]
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k in ("ref", "sourceRef", "noteRef") and isinstance(v, str):
                out[k] = ref_map.get(v, v) if v else ""
            elif k == "refs" and isinstance(v, list):
                out[k] = [ref_map.get(r, r) for r in v]
            elif k == "figure" and isinstance(v, str):
                out[k] = fig_map.get(v, v) if v else ""
            elif k == "figures" and isinstance(v, list):
                out[k] = [fig_map.get(fid, fid) for fid in v]
            else:
                out[k] = _resolve_aliases(v, ref_map, fig_map)
        return out
    return node


def _split_cross_ref(token, folios_by_id):
    if not isinstance(token, str) or ":" not in token:
        raise ValueError(f"跨书依据须采用 <workId>:<refId> 格式: {token!r}")
    wid, rid = token.split(":", 1)
    if wid not in folios_by_id:
        raise ValueError(f"跨书依据引用了未纳入作品 {wid!r}")
    refs = folios_by_id[wid].get("references", {})
    if rid not in refs:
        raise ValueError(f"作品 {wid} 不存在依据 {rid!r}")
    return wid, rid, refs[rid]


def _allowed_cross_tokens(folios_by_id):
    refs = set()
    figs = set()
    for wid, f in folios_by_id.items():
        for rid in f.get("references", {}):
            refs.add(f"{wid}:{rid}")
        for fid in f.get("figures", {}):
            figs.add(f"{wid}:{fid}")
    return refs, figs


def _detached_concept_book(wid, content):
    """Fallback detached book stub from stored concept content when neither archive nor work edition exists."""
    corpus_entry = {}
    if wiki.CORPUS_PATH.is_file():
        try:
            corpus = read_json(wiki.CORPUS_PATH)
            corpus_entry = next((w for w in corpus.get("works", []) if w.get("id") == wid), {})
        except (OSError, ValueError):
            pass
    references = {}
    figures = {}
    selected_meta = next(
        (w for w in content.get("selectionDossier", {}).get("selectedWorks", []) if w.get("workId") == wid),
        {},
    )

    def ensure_ref(token, text="", locator="", quote="", page=None):
        if not isinstance(token, str) or ":" not in token:
            return
        w, rid = token.split(":", 1)
        if w != wid or not rid:
            return
        row = references.setdefault(
            rid,
            {"kind": "source" if rid.startswith("s") else "note", "text": "", "locator": "", "sectionIds": [], "workUrl": ""},
        )
        if text and not row["text"]:
            row["text"] = text
        if locator and not row["locator"]:
            row["locator"] = locator
        if quote and not row.get("quote"):
            row["quote"] = quote
        if page is not None and "page" not in row:
            row["page"] = page

    def note_fig(token):
        if not isinstance(token, str) or ":" not in token:
            return
        w, fid = token.split(":", 1)
        if w == wid and fid and fid not in figures:
            figures[fid] = {
                "locator": "原版图版（离线示例）",
                "text": "未挂载原始精读档案与 PDF 原件。",
                "sectionIds": [],
                "url": "",
                "workUrl": "",
                "spots": [],
            }

    def walk(node):
        if isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            for k, v in node.items():
                if k == "ref" and isinstance(v, str):
                    ensure_ref(v)
                elif k == "refs" and isinstance(v, list):
                    for r in v:
                        ensure_ref(r)
                elif k == "figure" and isinstance(v, str):
                    note_fig(v)
                elif k == "figures" and isinstance(v, list):
                    for fid in v:
                        note_fig(fid)
                elif isinstance(v, (dict, list)):
                    walk(v)

    for sh in content.get("shifts", []):
        q = sh.get("quotation") or {}
        if q.get("ref"):
            ensure_ref(q["ref"], text=q.get("excerpt", ""), quote=q.get("excerpt", ""), locator="引文出处 · 离线示例")
        walk(sh)
    ret = content.get("returnTrip") or {}
    if ret.get("ref"):
        ensure_ref(
            ret["ref"],
            text=ret.get("excerpt", ""),
            quote=ret.get("excerpt", ""),
            locator=ret.get("locator", "回读锚点 · 离线示例"),
            page=ret.get("page"),
        )
    if ret.get("sourceRef"):
        ensure_ref(
            ret["sourceRef"],
            text=ret.get("sourceExcerpt", ""),
            quote=ret.get("sourceExcerpt", ""),
            locator=ret.get("sourceLocator", "原文锚点 · 离线示例"),
            page=ret.get("page"),
        )
    if ret.get("noteRef"):
        ensure_ref(
            ret["noteRef"],
            text=ret.get("noteExcerpt", ""),
            quote=ret.get("noteExcerpt", ""),
            locator=ret.get("noteLocator", "精读笔记 · 离线示例"),
        )
    walk(content.get("landscape"))
    walk(content.get("boundaries"))
    walk(content.get("assets"))
    for rid, entry in references.items():
        if not entry["locator"]:
            entry["locator"] = "离线依据"
        if not entry["text"]:
            entry["text"] = f"此条依据（{rid}）来自跨书概念研读记录。未挂载原档案时仅展示摘录。"
    return {
        "id": wid,
        "archive": wid,
        "title": selected_meta.get("title") or corpus_entry.get("title") or wid,
        "creator": corpus_entry.get("creator", ""),
        "edition": "离线示例（未挂载精读档案）",
        "sourceId": "",
        "sourceStatus": "detached-exemplar",
        "format": "detached",
        "locatorPolicy": "",
        "questions": [],
        "scope": "跨书概念离线存根",
        "coverage": {"read": 1},
        "sections": [],
        "chapters": [],
        "references": references,
        "figures": figures,
        "fingerprint": content.get("fingerprints", {}).get(wid, ""),
    }


def list_concepts() -> list:
    """List all compiled canonical Concept readings."""
    root = _concepts_dir()
    if not root.is_dir():
        return []
    out = []
    for sub in sorted(root.iterdir()):
        if not sub.is_dir():
            continue
        cur = sub / "current.json"
        if not cur.is_file():
            continue
        try:
            token = read_json(cur).get("id", "")
            row = open_concept(sub.name, token)
        except (OSError, ValueError):
            continue
        if not row:
            continue
        ct = row["content"]
        sel = ct.get("selectionDossier", {}).get("selectedWorks", [])
        work_titles = [w.get("title") or w.get("workId") for w in sel] or list(ct.get("works", []))
        out.append(
            {
                "slug": sub.name,
                "id": sub.name,
                "concept": ct.get("concept", sub.name),
                "title": ct.get("title", sub.name),
                "question": ct.get("question", ""),
                "editionId": row["id"],
                "works": work_titles,
                "workIds": list(ct.get("works", [])),
                "scopeDecision": ct.get("selectionDossier", {}).get("scopeDecision", "cross-work"),
                "createdAt": row.get("createdAt", ""),
            }
        )
    out.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    return out


def open_concept(slug, token=""):
    """Open a stored Concept reading (canonical or personal branch) and verify its digest."""
    slug = safe_id(slug)
    base = _concepts_dir() / slug
    if not token:
        cur = base / "current.json"
        if not cur.is_file():
            return None
        token = read_json(cur)["id"]
    c.require(bool(re.fullmatch(r"[a-f0-9]{40}", token)), "无效的概念研读版本")
    roots = [base, _personal_concepts_dir() / slug, _concept_cache() / slug / "branches"]
    path = next((p / f"{token}.json" for p in roots if (p / f"{token}.json").is_file()), None)
    c.require(path is not None, "找不到指定概念研读版本")
    result = read_json(path)
    c.require(
        result.get("content", {}).get("slug") == slug
        and digest(result.get("content")) == result.get("digest")
        and result.get("id") == token,
        "概念研读内容与版本标识不符",
    )
    return result


def _list_concept_versions(slug):
    root = _concepts_dir() / slug
    versions = []
    if root.is_dir():
        for p in root.glob("*.json"):
            if p.stem != "current":
                try:
                    item = read_json(p)
                except (OSError, ValueError):
                    continue
                if "content" in item:
                    versions.append({"id": p.stem, "title": item["content"].get("title", slug), "at": item.get("createdAt", "")})
    versions.sort(key=lambda v: v["at"], reverse=True)
    return versions


def load_concept(slug, token="") -> dict:
    """Load a Concept reading together with all referenced work folios (or detached stubs), probes, and runtime."""
    slug = safe_id(slug)
    row = open_concept(slug, token)
    c.require(row is not None, f"找不到跨书概念研读 {slug}")
    content = row["content"]
    books = {}
    stale = False
    fps = content.get("fingerprints", {})
    for wid in content.get("works", []):
        try:
            bk = c.book_for(wid)
        except ValueError:
            bk = _detached_concept_book(wid, content)
        books[wid] = bk
        if bk.get("sourceStatus") != "detached-exemplar" and wid in fps and bk.get("fingerprint") != fps[wid]:
            stale = True

    from . import editorial

    rt = config.runtime_config()
    return {
        "concept": row,
        "edition": None if stale else row,
        "books": books,
        "stale": stale,
        "versions": _list_concept_versions(slug),
        "probes": editorial.list_probes("concept", slug),
        "advisories": visual_conception.editorial_advisories(content) if not stale else [],
        "runtime": rt,
    }


def _strip_work_prefix(token, work_id):
    if not isinstance(token, str) or not token:
        return ""
    prefix = f"{work_id}:"
    return token[len(prefix) :] if token.startswith(prefix) else token


def _find_matching_source_ref(folio_dict, note_row, note_excerpt=""):
    """For legacy returnTrips pointing only at a note, locate the best same-section source passage."""
    if not isinstance(folio_dict, dict):
        return "", None
    refs = folio_dict.get("references", {})
    note_secs = set((note_row or {}).get("sectionIds") or ())
    candidates = []
    for rid, row in refs.items():
        if row.get("kind") != "source":
            continue
        txt = (row.get("text") or "").strip()
        if not txt:
            continue
        is_heading = txt.startswith("#") and "\n" not in txt
        sec_overlap = bool(note_secs and note_secs.intersection(row.get("sectionIds") or ()))
        # Prefer non-heading source passages sharing sectionIds, then containing quoted terms, then longer text.
        score = (
            1 if not is_heading else 0,
            1 if sec_overlap else 0,
            len(txt),
        )
        candidates.append((score, rid, row))
    if not candidates:
        return "", None
    candidates.sort(key=lambda item: item[0], reverse=True)
    _, best_rid, best_row = candidates[0]
    return best_rid, best_row


def _infer_target_part(work_id, source_ref, note_ref, hint_text=""):
    try:
        ed = c.open_edition(work_id)
    except Exception:
        return 1
    if not ed:
        return 1
    parts = ed.get("content", {}).get("parts") or []
    if not parts:
        return 1
    hint_bg = visual_conception._char_bigrams(hint_text)
    best_idx = 1
    best_score = (-1, -1, -1, -1)
    for idx, part in enumerate(parts, 1):
        s_refs = set(c.scene_refs(part))
        r_refs = set(part.get("readRefs") or ())
        note_hit = 2 if (note_ref and note_ref in s_refs) else (1 if (note_ref and note_ref in r_refs) else 0)
        src_hit = 2 if (source_ref and source_ref in s_refs) else (1 if (source_ref and source_ref in r_refs) else 0)
        q_ex = (part.get("quotation") or {}).get("excerpt", "")
        text_blob = " ".join(
            [part.get("title", ""), part.get("pivot", ""), q_ex]
            + [p.get("text", "") for p in part.get("paragraphs", []) if isinstance(p, dict)]
        )
        overlap = len(hint_bg & visual_conception._char_bigrams(text_blob)) if hint_bg else 0
        title_overlap = len(hint_bg & visual_conception._char_bigrams(part.get("title", "") + " " + q_ex)) if hint_bg else 0
        score = (note_hit, title_overlap, overlap, src_hit)
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def _iter_saved_concept_rows():
    """Yield (slug, row) across canonical concepts and personal concept branches, deduplicated."""
    seen = set()
    root = _concepts_dir()
    if root.is_dir():
        for sub in sorted(root.iterdir()):
            if not sub.is_dir():
                continue
            cur = sub / "current.json"
            if not cur.is_file():
                continue
            try:
                token = read_json(cur).get("id", "")
                row = open_concept(sub.name, token)
            except (OSError, ValueError):
                continue
            if row and (sub.name, row["id"]) not in seen:
                seen.add((sub.name, row["id"]))
                yield sub.name, row

    personal_root = _personal_concepts_dir()
    if personal_root.is_dir():
        for sub in sorted(personal_root.iterdir()):
            if not sub.is_dir():
                continue
            # Pick most recent valid personal concept branch per slug if any
            branch_rows = []
            for p in sorted(sub.glob("*.json")):
                if p.stem in ("current", "probes"):
                    continue
                try:
                    row = open_concept(sub.name, p.stem)
                except (OSError, ValueError):
                    continue
                if row:
                    branch_rows.append(row)
            branch_rows.sort(key=lambda r: r.get("createdAt", ""), reverse=True)
            for row in branch_rows[:1]:
                if (sub.name, row["id"]) not in seen:
                    seen.add((sub.name, row["id"]))
                    yield sub.name, row


def incoming_concepts_for_work(work_id, folio_dict=None) -> list:
    """Return normalized cross-work Concept write-back entries targeting work_id (excluding shiftOutcome=='no_shift')."""
    work_id = safe_id(work_id)
    if folio_dict is None:
        try:
            folio_dict = c.book_for(work_id)
        except Exception:
            folio_dict = None
    refs_map = (folio_dict or {}).get("references", {})

    entries = []
    for slug, row in _iter_saved_concept_rows():
        ct = row.get("content") or {}
        ret = ct.get("returnTrip")
        if not isinstance(ret, dict):
            continue
        if ret.get("workId") != work_id:
            continue
        outcome = ret.get("shiftOutcome") or "reframed"
        if outcome == "no_shift":
            continue

        bare_ref = _strip_work_prefix(ret.get("ref", ""), work_id)
        explicit_src = _strip_work_prefix(ret.get("sourceRef", ""), work_id)
        explicit_note = _strip_work_prefix(ret.get("noteRef", ""), work_id)

        source_ref = explicit_src
        source_excerpt = ret.get("sourceExcerpt", "")
        source_locator = ""
        note_ref = explicit_note
        note_excerpt = ret.get("noteExcerpt", "")
        note_locator = ""

        # Backwards-compatible resolution for legacy returnTrip with only `ref` + `excerpt`.
        if not source_ref and not note_ref and bare_ref:
            ref_row = refs_map.get(bare_ref)
            ref_kind = (ref_row or {}).get("kind") or ("source" if bare_ref.startswith("s") else "note")
            if ref_kind == "source":
                source_ref = bare_ref
                source_excerpt = source_excerpt or ret.get("excerpt", "")
            else:
                note_ref = bare_ref
                note_excerpt = note_excerpt or ret.get("excerpt", "")
                matched_src, matched_row = _find_matching_source_ref(folio_dict, ref_row, note_excerpt)
                if matched_src:
                    source_ref = matched_src
                    if not source_excerpt and matched_row:
                        source_excerpt = matched_row.get("text", "")
        elif source_ref and not note_ref and bare_ref and bare_ref != source_ref:
            note_ref = bare_ref
            note_excerpt = note_excerpt or ret.get("excerpt", "")
        elif note_ref and not source_ref:
            if bare_ref and bare_ref != note_ref and (refs_map.get(bare_ref) or {}).get("kind") == "source":
                source_ref = bare_ref
                source_excerpt = source_excerpt or ret.get("excerpt", "")
            else:
                matched_src, matched_row = _find_matching_source_ref(folio_dict, refs_map.get(note_ref), note_excerpt)
                if matched_src:
                    source_ref = matched_src
                    if not source_excerpt and matched_row:
                        source_excerpt = matched_row.get("text", "")

        if source_ref and source_ref in refs_map:
            srow = refs_map[source_ref]
            source_locator = srow.get("locator", "")
            if not source_excerpt:
                source_excerpt = srow.get("text", "")
        if note_ref and note_ref in refs_map:
            nrow = refs_map[note_ref]
            note_locator = nrow.get("locator", "")
            if not note_excerpt:
                note_excerpt = nrow.get("text", "")
        if not note_locator and note_ref and note_ref == bare_ref:
            note_locator = ret.get("locator", "")
        if not source_locator and source_ref and source_ref == bare_ref:
            source_locator = ret.get("locator", "")

        part_num = ret.get("part")
        if type(part_num) is not int or part_num < 1:
            part_num = _infer_target_part(
                work_id,
                source_ref,
                note_ref,
                hint_text=" ".join(x for x in (note_excerpt, ret.get("excerpt", ""), source_excerpt) if x),
            )

        trigger = (ret.get("triggerDetail") or "").strip()
        if not trigger:
            other_shifts = [
                f"《{sh.get('workTitle') or sh.get('workId')}》：{sh.get('heading', '')}"
                for sh in ct.get("shifts", [])
                if sh.get("workId") != work_id and sh.get("heading")
            ]
            trigger = "；".join(other_shifts[:2])

        entries.append(
            {
                "slug": slug,
                "concept": ct.get("concept", slug),
                "title": ct.get("title", slug),
                "editionId": row["id"],
                "workId": work_id,
                "part": part_num,
                "sourceRef": source_ref,
                "sourceExcerpt": source_excerpt,
                "sourceLocator": source_locator,
                "noteRef": note_ref,
                "noteExcerpt": note_excerpt,
                "noteLocator": note_locator,
                "triggerDetail": trigger,
                "beforeReading": ret.get("beforeReading", ""),
                "afterReading": ret.get("afterReading", ""),
                "whyChanged": ret.get("whyChanged", ""),
                "shiftOutcome": outcome,
                "reopenedPremises": list(ret.get("reopenedPremises") or []),
            }
        )
    return entries


def check_concept(content, folios_by_id):
    """Validate cross-work Concept reading contract, cross-work refs, returnTrip verbatim excerpt, and visuals."""
    c.require(isinstance(content, dict), "concept content 需为对象")
    c.require(content.get("schemaVersion") == 2, "concept schemaVersion 必须为 2")
    for key in ("slug", "concept", "title", "question", "opening", "throughline", "returnTo"):
        c.require(isinstance(content.get(key), str) and bool(content[key].strip()), f"concept.{key} 不能为空")
    safe_id(content["slug"])

    works = content.get("works")
    c.require(isinstance(works, list) and len(works) >= 1 and set(works) <= folios_by_id.keys(), "concept.works 无效")
    fps = content.get("fingerprints", {})
    c.require(isinstance(fps, dict), "concept.fingerprints 需为对象")
    for wid in works:
        if wid in fps and folios_by_id[wid].get("sourceStatus") != "detached-exemplar":
            c.require(fps[wid] == folios_by_id[wid]["fingerprint"], f"作品 {wid} 档案已更新，需要重编概念剧场")

    sd = content.get("selectionDossier")
    c.require(isinstance(sd, dict), "selectionDossier 需为对象")
    c.require(sd.get("scopeDecision") in ("deep-single", "cross-work"), "selectionDossier.scopeDecision 无效")
    sel = sd.get("selectedWorks")
    exc = sd.get("excludedWorks")
    c.require(isinstance(sel, list) and len(sel) >= 1 and isinstance(exc, list), "selectionDossier 选书清单无效")
    sel_ids = []
    for item in sel:
        c.require(
            isinstance(item, dict)
            and item.get("workId") in works
            and all(isinstance(item.get(k), str) and item[k].strip() for k in ("title", "role", "reason")),
            "selectedWorks 条目无效",
        )
        sel_ids.append(item["workId"])
    for item in exc:
        c.require(
            isinstance(item, dict)
            and all(isinstance(item.get(k), str) and item[k].strip() for k in ("workId", "title", "reason")),
            "excludedWorks 条目无效",
        )
    if len(sel_ids) == 1:
        c.require(sd["scopeDecision"] == "deep-single", "仅选 1 部作品时 scopeDecision 应为 deep-single")
    else:
        c.require(sd["scopeDecision"] == "cross-work", "选 2 部及以上作品时 scopeDecision 应为 cross-work")

    allowed_refs, allowed_figs = _allowed_cross_tokens(folios_by_id)

    shifts = content.get("shifts")
    c.require(isinstance(shifts, list) and len(shifts) >= 2, "concept.shifts 至少需要 2 幕")
    seen_shift_ids = set()
    for sh in shifts:
        c.require(isinstance(sh, dict), "shift 需为对象")
        c.require(isinstance(sh.get("id"), str) and sh["id"].strip() and sh["id"] not in seen_shift_ids, "shift.id 缺失或重复")
        seen_shift_ids.add(sh["id"])
        c.require(sh.get("workId") in works, f"shift.workId 无效: {sh.get('workId')}")
        c.require(sh.get("operation") in visual_conception.DRIFT_OPERATIONS, f"shift.operation 无效: {sh.get('operation')}")
        for k in ("workTitle", "heading", "detail", "tension"):
            c.require(isinstance(sh.get(k), str) and bool(sh[k].strip()), f"shift.{k} 不能为空")
        sh_refs = sh.get("refs")
        c.require(isinstance(sh_refs, list) and len(sh_refs) >= 1, "shift.refs 不能为空")
        for tok in sh_refs:
            _split_cross_ref(tok, folios_by_id)
        if "quotation" in sh and sh["quotation"]:
            q = sh["quotation"]
            _, _, q_row = _split_cross_ref(q.get("ref"), folios_by_id)
            ex = c.one_space(q.get("excerpt", ""))
            c.require(6 <= len(ex) <= 360 and ex in c.one_space(q_row["text"]), "shift.quotation.excerpt 须逐字出自所引文献")
        for para in sh.get("paragraphs", []):
            c.require(isinstance(para.get("text"), str) and bool(para["text"].strip()), "shift paragraph 不能为空")
            p_refs = para.get("refs", [])
            c.require(isinstance(p_refs, list) and len(p_refs) >= 1, "shift paragraph 须附 refs")
            voice = para.get("voice") or para.get("epistemicKind")
            c.require(voice in ("source", "note", "author", "editor", "hypothesis"), "shift paragraph voice 无效")
            has_source = False
            for tok in p_refs:
                _, _, row = _split_cross_ref(tok, folios_by_id)
                if row["kind"] == "source":
                    has_source = True
            if voice == "source":
                c.require(has_source, "标注为 source 的跨书段落须附 source 依据")
        if "layout" in sh and sh["layout"] is not None:
            c.require(sh["layout"] in visual_conception.PART_LAYOUTS, f"shift.layout 无效: {sh['layout']}")
        if "exhibit" in sh and sh["exhibit"] is not None:
            visual_conception.check_exhibit(sh["exhibit"], allowed_refs, allowed_figs)

    # Mandatory returnTrip check (must anchor back in Work 1 with verbatim excerpt)
    ret = content.get("returnTrip")
    c.require(isinstance(ret, dict), "必须包含 returnTrip")
    first_work = sel_ids[0]
    c.require(ret.get("workId") == first_work, f"returnTrip.workId 必须回到第一部作品 {first_work}")
    r_wid, _, r_row = _split_cross_ref(ret.get("ref"), folios_by_id)
    c.require(r_wid == first_work, "returnTrip.ref 必须属于第一部作品")
    ret_ex = c.one_space(ret.get("excerpt", ""))
    c.require(len(ret_ex) >= 6 and ret_ex in c.one_space(r_row["text"]), "returnTrip.excerpt 必须在第一部作品所引片段中逐字出现")
    for k in ("workTitle", "locator", "beforeReading", "afterReading", "whyChanged"):
        c.require(isinstance(ret.get(k), str) and bool(ret[k].strip()), f"returnTrip.{k} 不能为空")

    first_has_source = any(
        row.get("kind") == "source" for row in folios_by_id[first_work].get("references", {}).values()
    )
    if ret.get("sourceRef"):
        s_wid, _, s_row = _split_cross_ref(ret["sourceRef"], folios_by_id)
        c.require(s_wid == first_work, "returnTrip.sourceRef 必须属于第一部作品")
        if first_has_source:
            c.require(
                s_row.get("kind") == "source",
                f"returnTrip.sourceRef 必须指向 kind=='source' 的原文依据（当前为 {s_row.get('kind')}）",
            )
        if ret.get("sourceExcerpt"):
            s_ex = c.one_space(ret["sourceExcerpt"])
            c.require(len(s_ex) >= 4 and s_ex in c.one_space(s_row["text"]), "returnTrip.sourceExcerpt 须逐字出自 sourceRef")
    if ret.get("noteRef"):
        n_wid, _, n_row = _split_cross_ref(ret["noteRef"], folios_by_id)
        c.require(n_wid == first_work, "returnTrip.noteRef 必须属于第一部作品")
        if ret.get("noteExcerpt"):
            n_ex = c.one_space(ret["noteExcerpt"])
            c.require(len(n_ex) >= 4 and n_ex in c.one_space(n_row["text"]), "returnTrip.noteExcerpt 须逐字出自 noteRef")
    if "part" in ret and ret["part"] is not None:
        c.require(type(ret["part"]) is int and ret["part"] >= 1, "returnTrip.part 需为 >= 1 的整数")
    if "triggerDetail" in ret and ret["triggerDetail"] is not None:
        c.require(isinstance(ret["triggerDetail"], str), "returnTrip.triggerDetail 需为字符串")
    if "shiftOutcome" in ret and ret["shiftOutcome"] is not None:
        c.require(ret["shiftOutcome"] in SHIFT_OUTCOMES, f"returnTrip.shiftOutcome 无效: {ret['shiftOutcome']}")
    if "reopenedPremises" in ret and ret["reopenedPremises"] is not None:
        rp = ret["reopenedPremises"]
        c.require(isinstance(rp, list) and all(isinstance(x, str) for x in rp), "returnTrip.reopenedPremises 需为字符串数组")

    visual_conception.check_palette(content.get("palette"))
    visual_conception.check_typography(content.get("typography"))
    visual_conception.check_landscape(content.get("landscape"), len(shifts), allowed_refs, allowed_figs)

    boundaries = content.get("boundaries")
    c.require(isinstance(boundaries, list), "concept.boundaries 需为列表")
    for bd in boundaries:
        c.require(
            isinstance(bd, dict)
            and all(isinstance(bd.get(k), str) and bd[k].strip() for k in ("label", "gap", "neededEvidence"))
            and isinstance(bd.get("refs"), list),
            "concept.boundaries 条目无效",
        )
        for tok in bd["refs"]:
            _split_cross_ref(tok, folios_by_id)

    visual_conception.check_assets(content.get("assets", []), allowed_refs)
    visual_conception.check_foreground_placeholders(content, include_concept_aliases=True)
    rev = content.get("review") or {}
    c.require(rev.get("verdict") in ("pass", "correct"), "concept 未完成终审")

    if content.get("revisionDiff") is not None:
        diff = content["revisionDiff"]
        c.require(isinstance(diff, dict), "revisionDiff 需为对象")
        for key in ("againstEdition", "againstTitle", "question", "summary"):
            c.require(isinstance(diff.get(key), str) and diff[key].strip(), f"revisionDiff.{key} 不能为空")
        for ch in diff.get("changes", []):
            c.require(
                isinstance(ch, dict) and all(isinstance(ch.get(k), str) and ch[k].strip() for k in ("area", "before", "after", "why")),
                "revisionDiff.changes 条目无效",
            )
        c.require(isinstance(diff.get("stillHolds"), list), "revisionDiff.stillHolds 需为列表")


def _screen_works(run, concept_text, question, requested_works):
    corpus = wiki.load_corpus()
    all_works = corpus.get("works", [])
    c.require(bool(all_works), "当前馆藏没有已编译作品，请先运行 compile")

    summaries = []
    valid_ids = {w["id"] for w in all_works}
    req_set = {safe_id(w) for w in requested_works if w}
    if req_set:
        unknown = req_set - valid_ids
        c.require(not unknown, f"找不到指定作品 {sorted(unknown)}")

    for w in all_works:
        wid = w["id"]
        try:
            full_w = wiki.load_work(wid)
        except ValueError:
            full_w = w
        summaries.append(
            {
                "workId": wid,
                "title": full_w.get("title", wid),
                "creator": full_w.get("creator", ""),
                "domain": full_w.get("domain", ""),
                "question": full_w.get("question", ""),
                "thesis": full_w.get("thesis", ""),
                "concepts": [x.get("term") for x in full_w.get("concepts", [])[:15]],
                "tensions": [x.get("question") for x in full_w.get("tensions", [])[:8]],
            }
        )

    prompt = (
        "你是跨书概念研读的策展筛选编辑。评估下面馆藏所有已编译作品，判断哪些作品真正与目标概念/问题存在实质对话、冲突或互相界定。\n"
        "规则：\n"
        "- 若只有 1 部作品真正切题（或馆藏仅 1 部作品），设 scopeDecision='deep-single'；若 2 部及以上存在可互相改写的实质交锋，设 scopeDecision='cross-work'。\n"
        "- selectedWorks 第一位（下标 0）必须是最适合作为起点、并在结尾带着变化回去重读的「第一部作品」。\n"
        "- 其余未入选作品必须放入 excludedWorks 并诚实写明排除理由；不要因为表面字词相同就硬拉凑数。\n"
        + (f"- 读者已预设偏好作品：{sorted(req_set)}。\n" if req_set else "")
        + f"\n目标概念：{concept_text}\n追问：{question or concept_text}\n"
        + f"\n馆藏作品清单：\n{c.encode(summaries)}"
    )

    def validate(ans):
        sel = ans["selectedWorks"]
        c.require(1 <= len(sel) <= len(all_works), "selectedWorks 数量有误")
        sel_ids = [x["workId"] for x in sel]
        c.require(len(sel_ids) == len(set(sel_ids)) and set(sel_ids) <= valid_ids, "selectedWorks 含无效或重复 workId")
        if req_set:
            c.require(set(sel_ids) <= req_set or req_set <= set(sel_ids), "selectedWorks 须尊重读者限定作品")
        for item in sel + ans["excludedWorks"]:
            for k, v in item.items():
                c.require(isinstance(v, str) and bool(v.strip()), f"筛选记录字段 {k} 不能为空")
        if len(sel_ids) == 1:
            c.require(ans["scopeDecision"] == "deep-single", "单部作品时 scopeDecision 必须为 deep-single")
        else:
            c.require(ans["scopeDecision"] == "cross-work", "多部作品时 scopeDecision 必须为 cross-work")

    screened = run.ask("筛选馆藏作品", prompt, "", SCREEN_LLM, validate, salt=concept_text, tier="fast")
    screened["invited"] = [{"workId": w["workId"], "title": w["title"], "why": w["reason"]} for w in screened["selectedWorks"]]
    screened["excluded"] = [{"workId": w["workId"], "title": w["title"], "reason": w["reason"]} for w in screened["excludedWorks"]]
    return screened


def _prepare_cross_material(folios_by_id, concept_text, question):
    """Build deterministic C1.. / CF1.. alias maps and balanced cross-work excerpts."""
    c_to_canon = {}
    canon_to_c = {}
    cf_to_canon = {}
    canon_to_cf = {}
    blocks = []

    c_idx = 0
    cf_idx = 0
    fig_per_work_limit = max(8, 60 // max(1, len(folios_by_id)))
    for wid, f in folios_by_id.items():
        blocks.append(f"=== 作品 {wid}: {f.get('title', wid)} ({f.get('sourceStatus', '')}) ===\n")
        refs = f.get("references", {})
        # Prioritize source + note + synthesis + contradictions across early/middle/late
        ordered = sorted(
            refs.items(),
            key=lambda kv: (0 if kv[1]["kind"] in ("synthesis", "contradictions", "map") else 1 if kv[1]["kind"] == "source" else 2),
        )
        # Keep representative spread up to ~26 passages per work in prompt, while registering ALL refs in c_to_canon
        for rid, rmeta in refs.items():
            c_idx += 1
            alias = f"C{c_idx}"
            canon = f"{wid}:{rid}"
            c_to_canon[alias] = canon
            canon_to_c[canon] = alias
        shown = 0
        for rid, rmeta in ordered:
            if shown >= 26:
                break
            alias = canon_to_c[f"{wid}:{rid}"]
            snippet = rmeta["text"][:500]
            blocks.append(f"{alias} [{wid} | {rmeta['kind']} | {rmeta['locator']}]\n{snippet}\n")
            shown += 1
        fig_items = list(f.get("figures", {}).items())
        step = max(1, len(fig_items) // fig_per_work_limit) if fig_items else 1
        sampled_fids = {fid for fid, _ in fig_items[::step][:fig_per_work_limit]}
        for fid, fmeta in fig_items:
            cf_idx += 1
            f_alias = f"CF{cf_idx}"
            canon_f = f"{wid}:{fid}"
            cf_to_canon[f_alias] = canon_f
            canon_to_cf[canon_f] = f_alias
            if fid in sampled_fids:
                blocks.append(f"{f_alias} [{wid} | {fmeta['locator']}] {fmeta['text'][:160]}\n")

    return c_to_canon, canon_to_c, cf_to_canon, canon_to_cf, "".join(blocks)


def produce_concept(
    concept_text,
    *,
    works=(),
    question="",
    token="",
    whole=False,
    fresh="",
    expected="",
    job=None,
    verbose=False,
    packets=False,
    runtime=None,
) -> dict:
    """Author, visualize, audit, and store a cross-work Concept reading."""
    concept_clean = str(concept_text or "").strip()
    c.require(bool(concept_clean), "请填写概念或跨书追问")
    slug = slugify(concept_clean)
    rt_overrides = _runtime_overrides(runtime)
    rt = config.runtime_config(rt_overrides)
    run = _ConceptRun(slug, job=job, verbose=verbose, packets=packets, runtime=runtime)
    q_text = str(question or "").strip()
    is_branch = bool(q_text and (token or whole))

    base = open_concept(slug, token) if token else open_concept(slug)
    active_model = _active_model_label(rt)
    active_effort = rt["deep"]["effort"]
    if not fresh and not is_branch and not works and base:
        if packets or (base.get("model"), base.get("effort")) == (active_model, active_effort):
            run.event("复用已完成的概念剧场")
            return base

    # Stage 1: Screen ALL compiled works (fast tier)
    dossier = _screen_works(run, concept_clean, q_text, works)
    selected_ids = [w["workId"] for w in dossier["selectedWorks"]]
    first_work = selected_ids[0]
    folios_by_id = {wid: folio.build(wid) for wid in selected_ids}
    if expected:
        c.require(any(f["fingerprint"] == expected for f in folios_by_id.values()), "关联档案已更新，请刷新")

    # Stage 2: Cross-work explore_readonly (deep tier) mounting works/<wid>/...
    mounts = {}
    for wid in selected_ids:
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

    c_to_canon, canon_to_c, cf_to_canon, canon_to_cf, excerpts_text = _prepare_cross_material(
        folios_by_id, concept_clean, q_text
    )
    allowed_c_by_work = {
        wid: {canon_to_c[f"{wid}:{rid}"] for rid in f.get("references", {})}
        for wid, f in folios_by_id.items()
    }

    explore_guide = EXPLORE_CONCEPT_GUIDE.format(
        concept=concept_clean,
        first_work=first_work,
        first_title=folios_by_id[first_work]["title"],
    )
    explore_data = (
        f"概念：{concept_clean}\n追问：{q_text or concept_clean}\n"
        + f"遴选档案：{c.encode(dossier)}\n"
        + (f"先前读法参考：{c.encode({'id': base['id'], 'title': base['content']['title'], 'question': base['content']['question']})}\n" if (is_branch and base) else "")
        + f"\n已索引摘要与编号：\n{excerpts_text}"
    )

    def validate_explore(ans):
        for k in ("title", "question", "opening", "throughline", "returnTo"):
            c.require(bool(ans[k].strip()), f"概念研读.{k} 不能为空")
        c.require(len(ans["shifts"]) >= 2, "至少需要 2 个概念停靠幕")
        seen_ids = set()
        for sh in ans["shifts"]:
            c.require(sh["id"].strip() and sh["id"] not in seen_ids, "shift.id 无效或重复")
            seen_ids.add(sh["id"])
            c.require(sh["workId"] in folios_by_id, f"未知作品 {sh['workId']}")
            c.require(bool(sh["refs"]) and set(sh["refs"]) <= c_to_canon.keys(), "shift.refs 须用有效 C 编号")
            q = sh["quotation"]
            c.require(q["ref"] in c_to_canon, "shift.quotation.ref 无效")
            q_wid, q_rid = c_to_canon[q["ref"]].split(":", 1)
            q_row = folios_by_id[q_wid]["references"][q_rid]
            q_ex = c.one_space(q["excerpt"])
            c.require(6 <= len(q_ex) <= 360 and q_ex in c.one_space(q_row["text"]), "shift.quotation.excerpt 须逐字出自所引文献")
            c.require(len(sh["paragraphs"]) >= 1, "shift 至少需要 1 段正文")
            for p in sh["paragraphs"]:
                c.require(bool(p["text"].strip()) and bool(p["refs"]) and set(p["refs"]) <= c_to_canon.keys(), "shift 段落缺少文字或有效 C 编号")
                if p["voice"] == "source":
                    has_src = False
                    for tok in p["refs"]:
                        pw, pr = c_to_canon[tok].split(":", 1)
                        if folios_by_id[pw]["references"][pr]["kind"] == "source":
                            has_src = True
                    c.require(has_src, "voice=='source' 的段落必须附带 source 原文依据")
            c.require(bool(sh["boundaryNote"]["title"].strip() and sh["boundaryNote"]["text"].strip()), "shift.boundaryNote 不能为空")
            c.require(set(sh["boundaryNote"]["refs"]) <= c_to_canon.keys(), "shift.boundaryNote.refs 无效")

        ret = ans["returnTrip"]
        c.require(ret["workId"] == first_work, f"returnTrip.workId 必须为第一部作品 {first_work}")
        c.require(ret["ref"] in allowed_c_by_work[first_work], f"returnTrip.ref 必须属于第一部作品 {first_work}")
        _, ret_rid = c_to_canon[ret["ref"]].split(":", 1)
        ret_row = folios_by_id[first_work]["references"][ret_rid]
        ret_ex = c.one_space(ret["excerpt"])
        c.require(len(ret_ex) >= 6 and ret_ex in c.one_space(ret_row["text"]), "returnTrip.excerpt 必须在第一部作品该条正文逐字出现")
        for k in ("workTitle", "beforeReading", "afterReading", "whyChanged"):
            c.require(bool(ret[k].strip()), f"returnTrip.{k} 不能为空")
        first_has_src = any(r.get("kind") == "source" for r in folios_by_id[first_work].get("references", {}).values())
        if ret.get("sourceRef"):
            c.require(ret["sourceRef"] in allowed_c_by_work[first_work], f"returnTrip.sourceRef 必须属于第一部作品 {first_work}")
            _, s_rid = c_to_canon[ret["sourceRef"]].split(":", 1)
            s_row = folios_by_id[first_work]["references"][s_rid]
            if first_has_src:
                c.require(s_row.get("kind") == "source", "returnTrip.sourceRef 必须指向 kind=='source' 的原文")
            if ret.get("sourceExcerpt"):
                s_ex = c.one_space(ret["sourceExcerpt"])
                c.require(len(s_ex) >= 4 and s_ex in c.one_space(s_row["text"]), "returnTrip.sourceExcerpt 须逐字出自 sourceRef")
        if ret.get("noteRef"):
            c.require(ret["noteRef"] in allowed_c_by_work[first_work], f"returnTrip.noteRef 必须属于第一部作品 {first_work}")
            _, n_rid = c_to_canon[ret["noteRef"]].split(":", 1)
            n_row = folios_by_id[first_work]["references"][n_rid]
            if ret.get("noteExcerpt"):
                n_ex = c.one_space(ret["noteExcerpt"])
                c.require(len(n_ex) >= 4 and n_ex in c.one_space(n_row["text"]), "returnTrip.noteExcerpt 须逐字出自 noteRef")
        if "part" in ret and ret["part"] is not None:
            c.require(type(ret["part"]) is int and ret["part"] >= 1, "returnTrip.part 需为 >= 1 的整数")
        if "shiftOutcome" in ret and ret["shiftOutcome"] is not None:
            c.require(ret["shiftOutcome"] in SHIFT_OUTCOMES, "returnTrip.shiftOutcome 无效")
        for bd in ans["boundaries"]:
            c.require(bool(bd["label"].strip() and bd["gap"].strip() and bd["neededEvidence"].strip()), "boundaries 不能为空")
            c.require(set(bd["refs"]) <= c_to_canon.keys(), "boundaries.refs 无效")

    if mounts:
        explored_raw, explore_stats = run.explore(
            "跨书追踪与归返验证",
            explore_guide,
            explore_data,
            EXPLORE_CONCEPT_LLM,
            validate_explore,
            read_mounts=mounts,
            tier="deep",
            max_tool_calls=24,
            salt=f"{slug}:{fresh}",
        )
        dossier["toolTrace"] = list(explore_stats.get("toolTrace") or [])
    else:
        explored_raw = run.ask(
            "跨书追踪与归返验证",
            explore_guide,
            explore_data,
            EXPLORE_CONCEPT_LLM,
            validate_explore,
            salt=f"{slug}:{fresh}",
            tier="deep",
        )
        dossier["toolTrace"] = []

    # Stage 3: Visual Conception + Per-Shift Exhibits + Visual Audit
    used_c = set()
    for sh in explored_raw["shifts"]:
        used_c.update(sh["refs"])
        used_c.add(sh["quotation"]["ref"])
        for p in sh["paragraphs"]:
            used_c.update(p["refs"])
        used_c.update(sh["boundaryNote"]["refs"])
    used_c.add(explored_raw["returnTrip"]["ref"])
    if explored_raw["returnTrip"].get("sourceRef"):
        used_c.add(explored_raw["returnTrip"]["sourceRef"])
    if explored_raw["returnTrip"].get("noteRef"):
        used_c.add(explored_raw["returnTrip"]["noteRef"])
    for bd in explored_raw["boundaries"]:
        used_c.update(bd["refs"])

    allowed_c_list = sorted(used_c, key=lambda tok: (0, int(tok[1:])) if tok[1:].isdigit() else (1, tok))
    per_work_fig_cap = max(8, 48 // max(1, len(selected_ids)))
    balanced_cfs = []
    for wid in selected_ids:
        w_cfs = sorted(
            (cf for cf, canon in cf_to_canon.items() if canon.startswith(wid + ":")),
            key=lambda tok: int(tok[2:]) if tok[2:].isdigit() else 0,
        )
        if w_cfs:
            step = max(1, len(w_cfs) // per_work_fig_cap)
            balanced_cfs.extend(w_cfs[::step][:per_work_fig_cap])
    allowed_cf_list = balanced_cfs[:48]
    parts_outline = [
        {
            "partIndex": idx,
            "title": sh["heading"],
            "pivot": sh["tension"],
            "refs": sh["refs"],
            "figures": [cf for cf in allowed_cf_list if cf_to_canon[cf].startswith(sh["workId"] + ":")][:4],
        }
        for idx, sh in enumerate(explored_raw["shifts"], 1)
    ]
    conception_raw = visual_conception.conceive_visual_system(
        run,
        {
            "concept": concept_clean,
            "title": explored_raw["title"],
            "question": explored_raw["question"],
            "throughline": explored_raw["throughline"],
            "returnTrip": explored_raw["returnTrip"],
        },
        parts_outline,
        allowed_c_list,
        allowed_cf_list,
        tier="deep",
    )
    conception = _resolve_aliases(conception_raw, c_to_canon, cf_to_canon)
    bp_by_part = {bp["partIndex"]: bp for bp in conception_raw["exhibitBlueprints"]}

    exhibits = []
    for idx, sh in enumerate(explored_raw["shifts"], 1):
        bp = bp_by_part.get(idx)
        if bp is None or bp.get("kind") == "none":
            exhibits.append(None)
            continue
        sh_refs = list(dict.fromkeys([*sh["refs"], sh["quotation"]["ref"], explored_raw["returnTrip"]["ref"]]))
        sh_figs = [cf for cf in allowed_cf_list if cf_to_canon[cf].startswith(sh["workId"] + ":")]
        ex_raw = visual_conception.build_exhibit(
            run,
            {
                "partIndex": idx,
                "concept": concept_clean,
                "shift": sh,
            },
            bp,
            sorted(set(sh_refs) | set(allowed_c_list[:6])),
            sh_figs or allowed_cf_list[:4],
            tier="deep",
        )
        exhibits.append(_resolve_aliases(ex_raw, c_to_canon, cf_to_canon) if ex_raw is not None else None)

    cross_figures_map = {}
    for wid, f_obj in folios_by_id.items():
        for fid, fig in f_obj.get("figures", {}).items():
            entry = dict(fig)
            if isinstance(fig.get("page"), int):
                try:
                    from . import work_reader
                    arch = folio.archive_for(wid)
                    img_p = work_reader.page_file(arch, fig["page"])
                    entry["path"] = str(img_p)
                except Exception:
                    pass
            cross_figures_map[f"{wid}:{fid}"] = entry

    allowed_cross_refs, allowed_cross_figs = _allowed_cross_tokens(folios_by_id)
    visuals_dir = _concept_cache() / slug / "visuals"
    audited_conception, audited_exhibits, audit_info = visual_audit.audit_visuals(
        run,
        conception,
        exhibits,
        figures_map=cross_figures_map,
        out_dir=visuals_dir,
        max_rounds=2,
        allowed_refs=allowed_cross_refs,
        allowed_figures=allowed_cross_figs,
    )

    from . import editorial

    canonical_shifts = []
    for idx, (sh, ex) in enumerate(zip(explored_raw["shifts"], audited_exhibits), 1):
        c_sh = _resolve_aliases(sh, c_to_canon, cf_to_canon)
        for p in c_sh["paragraphs"]:
            p["epistemicKind"] = p["voice"]
        c_sh["title"] = c_sh["heading"]
        c_sh["exhibit"] = ex
        bp = bp_by_part.get(idx)
        layout = (bp or {}).get("layout")
        if layout in visual_conception.PART_LAYOUTS:
            c_sh["layout"] = layout
        elif ex is None:
            c_sh["layout"] = "quiet_prose"
        canonical_shifts.append(c_sh)

    ret_canon = _resolve_aliases(explored_raw["returnTrip"], c_to_canon, cf_to_canon)
    _, ret_rid = ret_canon["ref"].split(":", 1)
    ret_row = folios_by_id[first_work]["references"][ret_rid]
    ret_canon["page"] = ret_row.get("page")
    ret_canon["locator"] = ret_row.get("locator", "")

    assets = []
    seen_assets = set()
    for stats in list(run.log.values()) + ([run.last_stats] if run.last_stats else []):
        for item in (stats or {}).get("assets", []) or ():
            row = _resolve_aliases(deepcopy(item), c_to_canon, {})
            if row.get("id") and row["id"] not in seen_assets:
                seen_assets.add(row["id"])
                assets.append(row)

    audit_record = {
        "method": audit_info.get("method", "geometry"),
        "verdict": audit_info.get("verdict", "pass"),
        "note": audit_info.get("note", ""),
        "rounds": audit_info.get("rounds", []),
        "screenshots": editorial._normalize_screenshots(audit_info.get("screenshots", []), visuals_dir),
    }

    content = {
        "schemaVersion": 2,
        "slug": slug,
        "concept": concept_clean,
        "title": explored_raw["title"],
        "question": explored_raw["question"],
        "opening": explored_raw["opening"],
        "throughline": explored_raw["throughline"],
        "returnTo": explored_raw["returnTo"],
        "works": selected_ids,
        "fingerprints": {wid: folios_by_id[wid]["fingerprint"] for wid in selected_ids},
        "selectionDossier": dossier,
        "shifts": canonical_shifts,
        "returnTrip": ret_canon,
        "boundaries": _resolve_aliases(explored_raw["boundaries"], c_to_canon, cf_to_canon),
        "palette": audited_conception["palette"],
        "typography": audited_conception["typography"],
        "landscape": audited_conception["landscape"],
        "assets": assets,
        "visualConception": {
            "centralRelation": audited_conception["centralRelation"],
            "proposals": audited_conception["proposals"],
            "exhibitBlueprints": audited_conception["exhibitBlueprints"],
        },
        "visualAudit": audit_record,
        "review": {"verdict": "pass", "note": "", "edits": []},
    }

    if is_branch and base:
        old_c = base["content"]
        diff_prompt = c.encode(
            {
                "question": q_text,
                "before": {"title": old_c.get("title", ""), "question": old_c.get("question", ""), "opening": old_c.get("opening", "")},
                "after": {"title": content["title"], "question": content["question"], "opening": content["opening"]},
            }
        )
        diff = run.ask(
            "对比先前概念剧场生成修订说明",
            "比较前后两版概念研读的变化与保留之处，不编造依据。",
            diff_prompt,
            CONCEPT_REVISION_LLM,
            lambda a: c.require(bool(a["summary"].strip()), "summary 不能为空"),
            salt=base["id"],
            tier="fast",
        )
        content["previous"] = {"id": base["id"], "title": old_c.get("title", "")}
        content["revisionDiff"] = {
            "againstEdition": base["id"],
            "againstTitle": old_c.get("title", ""),
            "question": q_text,
            "summary": diff["summary"],
            "before": diff["before"],
            "after": diff["after"],
            "changes": diff["changes"],
            "stillHolds": diff["stillHolds"],
        }

    # Stage 4: Independent cross-session --no-tools final audit
    canon_refs = set()
    canon_figs = set()
    for tok in used_c:
        resolved = c_to_canon.get(tok, tok)
        if ":" in resolved:
            canon_refs.add(resolved)

    def _collect_audit_tokens(node):
        if isinstance(node, list):
            for item in node:
                _collect_audit_tokens(item)
        elif isinstance(node, dict):
            for k, v in node.items():
                if k in ("ref", "sourceRef", "noteRef") and isinstance(v, str) and ":" in v:
                    canon_refs.add(v)
                elif k == "refs" and isinstance(v, list):
                    for r in v:
                        if isinstance(r, str) and ":" in r:
                            canon_refs.add(r)
                elif k == "figure" and isinstance(v, str) and ":" in v:
                    canon_figs.add(v)
                elif k == "figures" and isinstance(v, list):
                    for fid in v:
                        if isinstance(fid, str) and ":" in fid:
                            canon_figs.add(fid)
                elif isinstance(v, (dict, list)):
                    _collect_audit_tokens(v)

    _collect_audit_tokens(content["shifts"])
    _collect_audit_tokens(content["landscape"])
    _collect_audit_tokens(content["returnTrip"])
    _collect_audit_tokens(content["boundaries"])

    priority_refs = {content["returnTrip"]["ref"]}
    if content["returnTrip"].get("sourceRef"):
        priority_refs.add(content["returnTrip"]["sourceRef"])
    if content["returnTrip"].get("noteRef"):
        priority_refs.add(content["returnTrip"]["noteRef"])
    for s in content["shifts"]:
        if (s.get("quotation") or {}).get("ref"):
            priority_refs.add(s["quotation"]["ref"])
        for p in s.get("paragraphs", []):
            if p.get("voice") == "source":
                priority_refs.update(p.get("refs", []))
    ordered_refs = sorted(canon_refs, key=lambda t: (0 if t in priority_refs else 1, t))

    evidence_dump = []
    total_chars = 0
    for tok in ordered_refs:
        if ":" not in tok:
            continue
        wid, rid = tok.split(":", 1)
        row = folios_by_id.get(wid, {}).get("references", {}).get(rid)
        if not row:
            continue
        snippet = row["text"]
        if row.get("quote"):
            snippet = f"{snippet}\n[引用原文] {row['quote']}"
        block = f"{tok} [{row['kind']}] {row['locator']}\n{snippet}\n"
        if evidence_dump and total_chars + len(block) > 60000:
            break
        evidence_dump.append(block)
        total_chars += len(block)

    figure_dump = []
    for ftok in sorted(canon_figs):
        frow = cross_figures_map.get(ftok)
        if frow:
            figure_dump.append(f"{ftok} [图版] {frow.get('locator', '')} {frow.get('text', '')[:320]}\n")

    c.require(bool(evidence_dump), "跨书概念终审缺少可核查的文献证据列表")

    audit_payload = (
        "概念研读成稿摘要\n"
        + c.encode(
            {
                "title": content["title"],
                "question": content["question"],
                "opening": content["opening"],
                "throughline": content["throughline"],
                "returnTo": content["returnTo"],
                "returnTrip": content["returnTrip"],
                "shifts": [
                    {
                        "id": s["id"],
                        "workId": s["workId"],
                        "operation": s["operation"],
                        "quotation": s["quotation"],
                        "paragraphs": s["paragraphs"],
                        "boundaryNote": s["boundaryNote"],
                        "exhibit": {
                            "kind": (s.get("exhibit") or {}).get("kind", ""),
                            "title": (s.get("exhibit") or {}).get("title", ""),
                            "epistemicNote": (s.get("exhibit") or {}).get("epistemicNote", ""),
                        },
                    }
                    for s in content["shifts"]
                ],
                "boundaries": content["boundaries"],
            }
        )
        + "\n相关原文、笔记与图注\n"
        + "".join(evidence_dump)
        + "".join(figure_dump[:60])
    )

    def validate_audit(audit):
        c.check_shape(audit, c.REVIEW)
        c.require(bool(audit["note"].strip()), "终审说明不能为空")
        if audit["verdict"] == "rewrite":
            return
        edited, _ = c.apply_edits(content, audit)
        check_concept(dict(edited, review={"verdict": "pass", "note": audit["note"], "edits": []}), folios_by_id)

    final_review = run.ask(
        "跨书概念终审",
        CONCEPT_AUDIT_GUIDE,
        audit_payload,
        c.REVIEW,
        validate_audit,
        salt=f"{slug}:{fresh}:audit",
        tier="deep",
    )
    if final_review["verdict"] == "rewrite":
        raise ValueError("跨书概念终审未通过 · " + final_review["note"])
    content, applied = c.apply_edits(content, final_review)
    content["review"] = applied

    check_concept(content, folios_by_id)
    c.require(not job or not job.get("stopping"), "编创已暂停。已完成的步骤仍可复用。")
    key = digest(content)
    ident = key[:40] if not is_branch else secrets.token_hex(20)
    supplied = any(item.get("origin") == "packet" for item in run.log.values())
    result = {
        "id": ident,
        "digest": key,
        "content": content,
        "createdAt": c.now(),
        "model": "编创包" if supplied else active_model,
        "effort": "" if supplied else active_effort,
        "calls": run.log,
    }
    home = (_personal_concepts_dir() / slug) if is_branch else (_concepts_dir() / slug)
    if (home / f"{ident}.json").is_file():
        result = open_concept(slug, ident)
    else:
        c.save(home / f"{ident}.json", result)
    if not is_branch:
        c.save(home / "current.json", {"id": ident})
    run.event("概念剧场编创完成")
    return result


compose_concept = produce_concept


def start(data, lock) -> dict:
    """Start a background Concept composition job (matching composition.start)."""
    concept_text = str(data.get("concept") or data.get("question") or data.get("slug") or "").strip()
    c.require(bool(concept_text), "请填写概念或跨书追问")
    slug = safe_id(data.get("slug")) if data.get("slug") else slugify(concept_text)
    c.require(lock.acquire(blocking=False), "本机正在运行另一个模型任务，完成后可继续。")
    job = {
        "job": secrets.token_hex(16),
        "slug": slug,
        "scope": "concept",
        "started": c.now(),
        "state": "running",
        "steps": 0,
        "message": "准备跨书概念编创",
    }
    JOBS[job["job"]] = job
    if len(JOBS) > 64:
        JOBS.pop(next(iter(JOBS)))
    fresh_arg = data.get("fresh", "")
    if not fresh_arg and data.get("variant"):
        fresh_arg = str(data["variant"]) if isinstance(data["variant"], str) else "variant-" + secrets.token_hex(4)

    rt_overrides = {
        k: v
        for k, v in (
            ("backend", data.get("backend")),
            ("model", data.get("model")),
            ("fast_model", data.get("fast_model") or data.get("fastModel")),
            ("effort", data.get("effort")),
            ("fast_effort", data.get("fast_effort") or data.get("fastEffort")),
        )
        if v is not None
    }

    def run_bg():
        try:
            result = produce_concept(
                concept_text,
                works=data.get("works") or (),
                question=data.get("question", ""),
                token=data.get("edition", ""),
                whole=bool(data.get("whole", False)),
                fresh=fresh_arg,
                expected=data.get("fingerprint", ""),
                job=job,
                runtime=rt_overrides or None,
            )
            job.update(edition=result["id"], slug=result["content"]["slug"], state="ready")
        except Exception as exc:
            job.update(message=str(exc), state="error")
        finally:
            job.pop("preview", None)
            lock.release()

    threading.Thread(target=run_bg, daemon=True).start()
    return status(job["job"])


def status(ident, action="") -> dict:
    """Return status or preview for a Concept composition job."""
    job = JOBS.get(ident)
    if not job:
        return {"state": "error", "message": "任务已中断。重试会复用已经完成的步骤。"}
    if action == "preview":
        return dict(job.get("preview", {}))
    if action == "stop" and job["state"] == "running":
        job["stopping"] = True
    result = dict(job)
    result["hasPreview"] = bool(result.pop("preview", None))
    return result
