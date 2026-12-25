"""Offline deterministic tests for Locus v2 autonomous editorial engine, probes, and v1/v2 compatibility."""

from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engine import (
    catalog,
    composition as c,
    config,
    editorial,
    folio,
    lenses,
    notebook,
    runner,
    visual_audit,
    wiki,
)
from engine.releases import write_json


PALETTE_A = {
    "paper": "#faf7f0",
    "paperAlt": "#f0ebe0",
    "ink": "#1f2a29",
    "inkMuted": "#5f6b67",
    "accent": "#9a3f2d",
    "counter": "#1b5e57",
    "voidTone": "#e4dfd3",
}
PALETTE_B = {
    "paper": "#f5f7fa",
    "paperAlt": "#e6ebf1",
    "ink": "#18212b",
    "inkMuted": "#586575",
    "accent": "#b54925",
    "counter": "#235c8f",
    "voidTone": "#d7dee6",
}


def _create_synthetic_archive(root: Path, wid: str, title: str, creator: str):
    arch = root / wid
    (arch / "sections").mkdir(parents=True, exist_ok=True)
    source_text = (
        "# Chapter One\n\n"
        "<!-- pdf-page: 1 -->\n"
        "The vessel bore two incised marks along the rim, yet no workshop stamp appeared on the base.\n\n"
        "<!-- pdf-page: 2 -->\n"
        "Later inventories grouped these rims with ceremonial vessels, though field notes recorded only ash residue.\n"
    )
    (arch / "source.md").write_text(source_text, encoding="utf-8")
    note1 = (
        "# Section 1 — Rim Markings\n"
        "- Status: read\n"
        "- Source span: PDF p. 1\n\n"
        "## Section précis\n"
        "- First survey notes two rim marks without a base stamp.\n\n"
        "## Concepts\n"
        "- calibration: aligning rim marks against kiln records; locator: PDF p. 1\n\n"
        "## Questions\n"
        "- Could rim marks serve counting rather than ownership?; basis: no base stamp; locator: PDF p. 1\n"
    )
    note2 = (
        "# Section 2 — Inventory Reclassification\n"
        "- Status: read\n"
        "- Source span: PDF p. 2\n\n"
        "## Section précis\n"
        "- Later catalogs relabeled the vessels despite purely domestic ash traces.\n\n"
        "## Concepts\n"
        "- calibration: catalog terms shifting away from ash evidence; locator: PDF p. 2\n"
    )
    (arch / "sections" / "ch01-s01-rim.md").write_text(note1, encoding="utf-8")
    (arch / "sections" / "ch01-s02-inv.md").write_text(note2, encoding="utf-8")
    (arch / "synthesis.md").write_text(
        "Across both sections, catalog classification outpaces what ash residue and rim marks directly prove.\n",
        encoding="utf-8",
    )
    (arch / "contradictions.md").write_text(
        "Field logs report cooking ash inside the vessel; later museum labels assume ritual use without testing residue.\n",
        encoding="utf-8",
    )
    write_json(
        arch / "checkpoint.json",
        {
            "schema_version": 2,
            "source": {
                "source_id": "sha256:" + ("0" * 64),
                "fingerprint_strength": "weak",
                "title": title,
                "creators": [creator],
                "edition": "Synthetic 2025",
                "format": "markdown",
            },
            "reading_plan": {
                "purpose": "test",
                "scope": "whole",
                "section_order": [
                    {
                        "section_id": "ch01-s01",
                        "heading_path": "Ch1 > Rim",
                        "source_span": "PDF p. 1",
                        "status": "read",
                    },
                    {
                        "section_id": "ch01-s02",
                        "heading_path": "Ch1 > Inventory",
                        "source_span": "PDF p. 2",
                        "status": "read",
                    },
                ],
            },
        },
    )
    return arch


class _MockPipeline:
    """Stateful deterministic mock for runner.ask_json and runner.explore_readonly."""

    def __init__(self, book, *, rival_pair=False, allow_deep_probe=False):
        self.book = book
        self.rival_pair = rival_pair
        self.allow_deep_probe = allow_deep_probe
        self.calls = []
        self.explore_mounts_seen = []

        self.r_by_kind = {}
        for rk, row in book.refs.items():
            self.r_by_kind.setdefault(row["kind"], []).append(rk)
        self.src1 = self.r_by_kind["source"][0]
        self.src2 = self.r_by_kind["source"][min(1, len(self.r_by_kind["source"]) - 1)]
        self.note1 = self.r_by_kind["note"][0]
        self.note2 = self.r_by_kind["note"][min(1, len(self.r_by_kind["note"]) - 1)]
        self.sec_ids = list(book.sid.keys())

    def _step_excerpt(self, ref_key):
        txt = self.book.refs[ref_key]["text"].strip()
        line = txt.splitlines()[0].strip()
        return line[:80] if len(line) >= 8 else txt[:80]

    def explore_readonly(self, prompt, schema, *, read_mounts, tier="deep", **kwargs):
        self.calls.append(("explore", kwargs.get("name", ""), tier, sorted(read_mounts.keys())))
        self.explore_mounts_seen.append(dict(read_mounts))
        name = kwargs.get("name", "")
        if "就地追查" in name:
            ans = {
                "answer": "经核对 source.md 与两节笔记，器底无戳记，仅器沿见两道刻痕，尚不足以证明作坊归属。",
                "boundary": "现有原文仅记刻痕与灰烬，未见作坊印记或残余物检测。",
                "refs": ["R1"],
            }
            if kwargs.get("validate"):
                kwargs["validate"](ans)
            return ans, {"ok": True, "tier": tier, "toolTrace": [{"tool": "read", "path": "source.md", "summary": "read source.md -> 240 chars"}], "assets": []}

        # Stage 2 editorialDossier
        cands = [
            {
                "id": "cand-drift",
                "entryKind": "lexical_drift",
                "question": "同一组器物术语如何在田野记录与馆藏目录间发生归类漂移？",
                "appeal": "能把前后两节术语变化与灰烬反证串成完整主线。",
                "verification": "source.md 第一页明言无底座戳记，第二页目录却将其并入礼器。",
                "counterEvidence": "若缺失原始检测记录，仅凭目录用词仍难断定最初用途。",
                "status": "primary",
                "refs": [self.src1, self.src2, self.note1],
            },
            {
                "id": "cand-boundary",
                "entryKind": "epistemic_boundary",
                "question": "灰烬记录与礼器标签之间的缺口何在？",
                "appeal": "聚焦证据链断裂位置，防止过度推论。",
                "verification": "contradictions.md 直接指出并未做过残余物分析。",
                "counterEvidence": "同批器型若无别处对照，单一残迹仍无法排除多重用途。",
                "status": "rival" if self.rival_pair else "rejected",
                "refs": [self.src2, self.note2],
            },
            {
                "id": "cand-delayed",
                "entryKind": "delayed_opening",
                "question": "开篇器沿刻痕到后文目录归类才显露的分歧",
                "appeal": "具备叙事悬念，但可独立成章的材料较少。",
                "verification": "仅见于首尾两段，中间缺少过渡细节。",
                "counterEvidence": "篇幅较短时容易显得重复。",
                "status": "rejected",
                "refs": [self.src1],
            },
        ]
        rejected = [
            {"id": "cand-delayed", "title": "开篇延宕线", "reason": "独立佐证少于前两线。", "refs": [self.src1]},
        ]
        if not self.rival_pair:
            rejected.append({"id": "cand-boundary", "title": "单纯边界线", "reason": "可作为主线各步的材料边界而非另立主轴。", "refs": [self.src2]})
        ans = {
            "candidates": cands,
            "rejected": rejected,
            "decision": "rival_pair" if self.rival_pair else "single",
            "selectionReason": "两条线各自紧扣原文刻痕与目录漂移的直接张力。" if self.rival_pair else "术语归类漂移线能统摄全篇结构。",
        }
        if kwargs.get("validate"):
            kwargs["validate"](ans)
        trace = [{"tool": "read", "path": "source.md", "summary": "read source.md -> 200 chars"}]
        return ans, {"ok": True, "tier": tier, "toolTrace": trace, "assets": []}

    def ask_json(self, prompt, schema, *, tier="deep", **kwargs):
        name = kwargs.get("name", "")
        self.calls.append(("ask", name, tier))
        props = set(schema.get("properties", {}).keys())

        if props == {"points"}:
            ans = {"points": [{"thought": "器沿刻痕与后文目录标签之间存在分类张力。", "refs": [self.src1, self.note1]}]}
        elif props == {"answer", "boundary", "refs", "needsDeep", "searchHints"}:
            ans = {
                "answer": "局部笔记显示器沿有刻痕但底面无戳记。",
                "boundary": "局部笔记未附完整原句，需回查原文。",
                "refs": ["R1"],
                "needsDeep": self.allow_deep_probe,
                "searchHints": ["workshop stamp"] if self.allow_deep_probe else [],
            }
        elif props == {"reopenRef", "pacing", "boundaries", "steps", "title", "question", "opening", "throughline", "returnTo"}:
            is_rival = "第二种" in name
            ans = {
                "title": "归类边缘：无戳记器物的双重位置" if is_rival else "从刻痕到目录：命名如何改写器物",
                "question": "在未测残余物的条件下，目录如何重塑器物归属？" if is_rival else "器沿刻痕如何从计数线索变成礼器目录？",
                "opening": "第一页器沿上的两道刻痕原本并不指向仪式，却在第二页进入了礼器清单。",
                "throughline": "全篇追踪器物物理特征与后出目录命名之间的落差，揭示证据停步的位置。",
                "returnTo": "回到第一页无戳记的器底，重新审视每一次分类命名所依赖的隐含前提。",
                "reopenRef": self.src1,
                "pacing": {
                    "withheldReveals": [
                        {"partIndex": 1, "detail": "先呈现刻痕而不急于下仪式定论", "whyDelayed": "需待第二节灰烬记录对照后方见落差"}
                    ]
                },
                "boundaries": [
                    {
                        "label": "灰烬成分未测",
                        "gap": "记录仅提到灰烬存在，未做成分鉴定",
                        "neededEvidence": "实验室残余物有机分析报告",
                        "refs": [self.src2],
                    }
                ],
                "steps": [
                    {
                        "title": "无戳记的器沿",
                        "pivot": "有刻痕却无作坊印记",
                        "lead": "检视第一页刻痕位置与笔记界定",
                        "sections": [self.sec_ids[0]],
                        "pages": [],
                        "refs": [self.src1, self.note1],
                        "figures": [],
                        "form": "comparison",
                        "design": "对比器沿刻痕与作坊印记的缺席",
                    },
                    {
                        "title": "灰烬与目录的错位",
                        "pivot": "灰烬 traces 遇到礼器标签",
                        "lead": "对照第二页目录词与田野灰烬记录",
                        "sections": [self.sec_ids[-1]],
                        "pages": [],
                        "refs": [self.src2, self.note2],
                        "figures": [],
                        "form": "regroup",
                        "design": "按证据与推论层级重分目录说法",
                    },
                ],
            }
        elif props == {"centralRelation", "proposals", "palette", "typography", "landscape", "exhibitBlueprints"}:
            ans = {
                "centralRelation": "让读者亲眼看见同一批器物在物理刻痕轨与目录命名轨之间的错位。",
                "proposals": [
                    {
                        "id": "p-dual",
                        "title": "双轨张力图",
                        "metaphor": "物理痕迹与目录命名并排对照",
                        "topology": "dual_axis",
                        "palette": PALETTE_A,
                        "typography": "editorial-serif",
                        "exhibitKinds": ["assemblage_swap", "negative_space_plate"],
                        "strength": "直呈两条证据轨的平行与偏移",
                        "whyChosenOrRejected": "最贴合刻痕与目录的对照关系，予采纳。",
                        "selected": True,
                    },
                    {
                        "id": "p-strata",
                        "title": "静态剖面",
                        "metaphor": "仅列层级静图",
                        "topology": "strata",
                        "palette": PALETTE_B,
                        "typography": "archival-plate",
                        "exhibitKinds": ["stratigraphy_layers"],
                        "strength": "层级清楚",
                        "whyChosenOrRejected": "未能突出两条线索在时间与语境中的同步拉扯，故淘汰。",
                        "selected": False,
                    },
                ],
                "palette": PALETTE_A,
                "typography": "editorial-serif",
                "landscape": {
                    "topology": "dual_axis",
                    "title": "器痕与目录双轴图",
                    "subtitle": "物理所见与馆藏定名对照",
                    "centralTension": "刻痕与灰烬止步于器表，目录却完成归类跳跃（示意图）",
                    "nodes": [
                        {
                            "id": "n1",
                            "label": "器沿刻痕",
                            "sublabel": "无底戳",
                            "x": 20,
                            "y": 30,
                            "weight": 4,
                            "tone": "origin",
                            "targetPart": 1,
                            "refs": [self.src1],
                            "figure": "",
                            "epistemicKind": "source",
                        },
                        {
                            "id": "n2",
                            "label": "礼器定名",
                            "sublabel": "灰烬未测",
                            "x": 78,
                            "y": 65,
                            "weight": 5,
                            "tone": "tension",
                            "targetPart": 2,
                            "refs": [self.src2],
                            "figure": "",
                            "epistemicKind": "editor",
                        },
                    ],
                    "edges": [{"from": "n1", "to": "n2", "label": "跨语境重定名", "style": "tension"}],
                    "topologySpecJson": json.dumps(
                        {
                            "tracks": [
                                {
                                    "id": "tr-phys",
                                    "label": "物理痕轨",
                                    "tone": "origin",
                                    "events": [
                                        {
                                            "id": "ev1",
                                            "pos": 25,
                                            "label": "器沿两刻痕",
                                            "detail": "无底戳",
                                            "targetPart": 1,
                                            "ref": self.src1,
                                            "figure": "",
                                            "epistemicKind": "source",
                                        }
                                    ],
                                },
                                {
                                    "id": "tr-cat",
                                    "label": "目录命名轨",
                                    "tone": "tension",
                                    "events": [
                                        {
                                            "id": "ev2",
                                            "pos": 75,
                                            "label": "编入礼器目录",
                                            "detail": "仅据形态归类",
                                            "targetPart": 2,
                                            "ref": self.src2,
                                            "figure": "",
                                            "epistemicKind": "note",
                                        }
                                    ],
                                },
                            ]
                        },
                        ensure_ascii=False,
                    ),
                },
                "exhibitBlueprints": [
                    {"partIndex": 1, "kind": "negative_space_plate", "focus": "缺席的作坊戳记", "designPrompt": "对照可见刻痕与空白底款"},
                    {"partIndex": 2, "kind": "assemblage_swap", "focus": "切换田野与目录语境", "designPrompt": "同一器物在灰烬与目录语境间的推论变化"},
                ],
            }
        elif props == {"paragraphs", "quotation", "boundaryNote", "visual", "graph", "challenge"}:
            use_first = "无戳记" in name
            rk = self.src1 if use_first else self.src2
            nk = self.note1 if use_first else self.note2
            ans = {
                "paragraphs": [
                    {
                        "text": ("原文第一页明确记录器沿见两道刻痕而器底没有作坊戳记。这段观察直接来自器表检查，未作任何工艺或礼仪属性的推衍，为我们保留了最干净的物质出发点。" * 2),
                        "refs": [rk],
                        "voice": "source",
                    },
                    {
                        "text": ("精读笔记提示，不能单凭器沿的简短刻痕反推所有权，而须将它放在后文目录变更的整条链条里检视。一旦跳过实测环节，后续命题就只能停留在待检假说层级。" * 2),
                        "refs": [nk],
                        "voice": "note",
                    },
                ],
                "quotation": {
                    "ref": rk,
                    "excerpt": self._step_excerpt(rk),
                    "translation": "器沿见两道刻痕而底面无戳记。" if use_first else "后世清单将其归为礼器，而田野仅见灰烬。",
                },
                "boundaryNote": {
                    "title": "证据止步于器表观察",
                    "text": "现有文本只记录可见刻痕与灰烬，并未提供作坊印记或化学检测结果。",
                    "refs": [rk, nk],
                },
                "visual": {
                    "form": "comparison",
                    "title": "观察与推论对照",
                    "instruction": "切换两种解释角度",
                    "items": [
                        {"id": "i1", "label": "器表刻痕", "detail": "直接记录", "ref": rk, "figure": ""},
                        {"id": "i2", "label": "目录定名", "detail": "后出归类", "ref": nk, "figure": ""},
                        {"id": "i3", "label": "未测印记", "detail": "材料缺口", "ref": rk, "figure": ""},
                    ],
                    "views": [
                        {
                            "label": "仅据器表",
                            "result": "可见刻痕与无戳记，无法定名礼器。",
                            "groups": [{"label": "实见", "entries": [{"item": "i1", "reading": "两道刻痕"}, {"item": "i2", "reading": "暂不采纳"}, {"item": "i3", "reading": "缺席"}]}],
                            "links": [],
                        },
                        {
                            "label": "对照目录",
                            "result": "目录试图补足分类，但缺中间测试。",
                            "groups": [{"label": "实见", "entries": [{"item": "i1", "reading": "待定计数"}]}, {"label": "目录层", "entries": [{"item": "i2", "reading": "礼器定名"}, {"item": "i3", "reading": "悬置"}]}],
                            "links": [{"from": "i2", "to": "i1", "label": "跨步归类"}],
                        },
                    ],
                },
                "graph": {
                    "root": "c1",
                    "sources": [
                        {"id": "s1", "kind": "材料", "label": "器表记录", "detail": "有刻痕无底戳", "refs": [rk]},
                        {"id": "s2", "kind": "精读转述", "label": "笔记限度", "detail": "需慎用目录标签", "refs": [nk]},
                    ],
                    "claims": [{"id": "c1", "label": "不能单凭刻痕定性", "detail": "须保留分类边界"}],
                    "rules": [{"id": "r1", "label": "以边界限缩判断", "warrant": "缺少印记与实测", "from": ["s1", "s2"], "to": "c1"}],
                    "boundary": "未见作坊戳记与残余物检测前不能定性。",
                },
                "challenge": {
                    "hypothesis": "刻痕可能记录器组清点而非所有权。",
                    "rival": "也可能是烧制批次标记。",
                    "observation": "检索同批器物底座与器沿是否成比例出现同型刻痕。",
                    "transfer": "若另一批档案同样缺底戳而有边刻，应先核对哪类文字？",
                    "response": "应先核对原始田野记录而非后出展览图录的命名。",
                },
            }
        elif props == {"kind", "title", "instruction", "epistemicNote", "payloadJson"}:
            kind = schema["properties"]["kind"]["enum"][0]
            if kind == "negative_space_plate":
                payload = {
                    "lines": [
                        {
                            "id": "l1",
                            "text": "器沿留有两道刻痕，而器底处呈空白。",
                            "gaps": [
                                {
                                    "id": "g1",
                                    "placeholder": "底款戳记？",
                                    "reveal": "原文记无作坊印记",
                                    "epistemicKind": "source",
                                    "ref": self.src1,
                                    "note": "不能补入印记推想",
                                }
                            ],
                        }
                    ],
                    "states": [
                        {"id": "s0", "label": "保留空白", "revealedGapIds": [], "caption": "底面保持空白以反映原文缺记"},
                        {"id": "s1", "label": "对照批注", "revealedGapIds": ["g1"], "caption": "显出原文对无戳记的明文陈述"},
                    ],
                }
            else:
                payload = {
                    "anchor": {"id": "anc", "label": "出土器表", "detail": "两道刻痕与灰烬", "ref": self.src2, "figure": ""},
                    "contexts": [
                        {
                            "id": "ctx1",
                            "label": "田野现场语境",
                            "caption": "灰烬指向日常使用可能",
                            "claimShift": "仅见炊煮或盛放迹象",
                            "neighbors": [{"label": "灰烬层", "role": "伴出迹", "epistemicKind": "source", "ref": self.src2, "figure": ""}],
                            "boundary": "未作成分测试",
                        },
                        {
                            "id": "ctx2",
                            "label": "馆藏目录语境",
                            "caption": "后出清册将其归为礼器",
                            "claimShift": "在缺少新证下将器物升格为礼器",
                            "neighbors": [{"label": "礼器栏", "role": "目录类目", "epistemicKind": "note", "ref": self.note2, "figure": ""}],
                            "boundary": "目录推论不能替代田野证据",
                        },
                    ],
                }
            ans = {
                "kind": kind,
                "title": "展台：" + kind,
                "instruction": "点击切换状态以观察证据与目录的落差",
                "epistemicNote": "本展台仅映射已知记录边界，非实测复原。",
                "payloadJson": json.dumps(payload, ensure_ascii=False),
            }
        elif props == {"opening", "throughline", "returnTo", "links", "experiment"}:
            ans = {
                "opening": "第一页器沿的两道刻痕与第二页的目录标签构成整篇主轴。",
                "throughline": "通过并置田野记录与后出目录，我们看见定名如何在材料止步处悄悄跨出一步。",
                "returnTo": "回到开篇的无戳记器底，方法上应先锁定一手所见与未测缺口，再检验后出定名。",
                "links": [
                    {
                        "a": 1,
                        "b": 2,
                        "left": self.src1,
                        "right": self.src2,
                        "title": "刻痕与灰烬",
                        "relation": "互限",
                        "reading": "一处缺戳记，一处仅有灰烬，合并看方知目录礼器标签缺乏直接实证。",
                        "ask": "若新增残余物检测结果，这一判断如何改判？",
                    }
                ],
                "experiment": {
                    "title": "假设性检验证伪练习",
                    "setup": "假想新取得同一批器物的底座印模与灰烬采样（假想情境，非本书实测）。",
                    "refs": [self.src1, self.src2],
                    "possibilities": [
                        {"id": "h1", "label": "日常炊煮组", "premise": "若灰烬含食物碳化物且无作坊礼印，则偏向日常用器。"},
                        {"id": "h2", "label": "专设仪式器", "premise": "若出现专用印记且灰烬为特殊香料，则支持目录礼器读法。"},
                    ],
                    "tests": [
                        {"label": "检测灰烬中的脂肪与香料残留", "excludes": [{"id": "h2", "why": "若全为普通炭灰与谷物残渣，不支持专用香料假说"}]},
                        {"label": "补检底座显微镜磨痕", "excludes": [{"id": "h1", "why": "若完全无热痕且见特定礼印，则削弱炊煮读法"}]},
                    ],
                    "insight": "单独靠器沿刻痕不能区分两种机制，须组合残余物与磨痕观察。",
                },
            }
        elif props == {"verdict", "note", "edits"}:
            ans = {"verdict": "pass", "note": "经核查引文逐字一致，声部边界清晰。", "edits": []}
        elif props == {"verdict", "note", "checks", "repairs"}:
            ans = {
                "verdict": "pass",
                "note": "五项实渲视觉检查均通过。",
                "checks": {
                    "focalClarity": "重心与主次关系一目了然",
                    "overlapClipping": "无文字遮挡与截断",
                    "whitespaceRhythm": "留白比例疏密适度",
                    "stateTransition": "切换状态间布局差异明确",
                    "epistemicBoundary": "边界标注清晰未冒充实测",
                },
                "repairs": [],
            }
        elif props == {"divergences", "rivalSummary"}:
            ans = {"divergences": ["主读法追踪术语漂移，竞争读法直接围绕实证缺口立论。"], "rivalSummary": "两条读法在同一缺口处给出不同阅读重心。"}
        elif props == {"summary", "before", "after", "changes", "stillHolds"}:
            ans = {
                "summary": "从新问题重编全篇并升级为包含宏观地形与交互展台的 v2 读法。",
                "before": "旧版按固定步骤展开局部论证。",
                "after": "新版增加了自主选题档案、双轴宏观地形与每节材料边界。",
                "changes": [{"area": "结构与视觉", "before": "v1 静态图台", "after": "v2 双轴地形与展台", "why": "突出刻痕与目录的落差"}],
                "stillHolds": ["器底无作坊戳记这一原始记录依然成立。"],
            }
        else:
            raise AssertionError(f"Unexpected mock schema in {name}: {props}")

        if kwargs.get("validate"):
            kwargs["validate"](ans)
        return ans, {"ok": True, "tier": tier, "toolTrace": [], "assets": []}


class EditorialV2Tests(TestCase):
    def _setup_workspace(self, tmp: Path):
        fake_home = tmp / "home"
        palace = fake_home / "palace"
        readings = palace / "readings"
        readings.mkdir(parents=True, exist_ok=True)
        _create_synthetic_archive(readings, "vessel-study", "Vessel Marks and Catalogs", "A. Researcher")
        return fake_home, palace, readings

    def test_full_v2_editorial_pipeline_single_and_rival_and_probes(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home, palace, _ = self._setup_workspace(tmp)
            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", palace / "readings"),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
                patch.object(c, "CACHE", tmp / "cache" / "studio"),
                patch.object(c.generation, "run", side_effect=AssertionError("codex must not be called")),
            ):
                config.configure(readings=str(palace / "readings"))
                try:
                    wiki.compile_all()
                    book = c.Book("vessel-study")

                    # 1. Single autonomous v2 edition
                    mock_pipe = _MockPipeline(book, rival_pair=False, allow_deep_probe=True)
                    with (
                        patch.object(runner, "ask_json", side_effect=mock_pipe.ask_json),
                        patch.object(runner, "explore_readonly", side_effect=mock_pipe.explore_readonly),
                        patch.object(
                            visual_audit,
                            "capture_screenshots",
                            side_effect=lambda specs, out_dir, **kw: [
                                {
                                    "id": s["id"],
                                    "label": s["label"],
                                    "kind": s["kind"],
                                    "stateIndex": s["stateIndex"],
                                    "htmlPath": str(Path(out_dir) / f"{s['id']}.html"),
                                    "pngPath": "",
                                    "file": "",
                                    "method": "geometry",
                                    "ok": False,
                                    "error": "offline test",
                                }
                                for s in specs
                            ],
                        ),
                    ):
                        ed1 = c.produce("vessel-study")

                    ct = ed1["content"]
                    self.assertEqual(ct["schemaVersion"], 2)
                    self.assertEqual(ct["editorialDossier"]["decision"], "single")
                    self.assertTrue(ct["editorialDossier"]["toolTrace"])
                    self.assertGreaterEqual(len(ct["editorialDossier"]["candidates"]), 3)
                    self.assertEqual(ct["landscape"]["topology"], "dual_axis")
                    self.assertEqual(ct["parts"][0]["exhibit"]["kind"], "negative_space_plate")
                    self.assertEqual(ct["parts"][0]["paragraphs"][0]["voice"], "source")
                    self.assertEqual(ct["parts"][0]["paragraphs"][0]["epistemicKind"], "source")
                    self.assertIn("visualAudit", ct)
                    self.assertEqual(ct["visualAudit"]["screenshots"][0]["id"], "landscape-s0")
                    self.assertIn("assetName", ct["visualAudit"]["screenshots"][0])
                    self.assertIn("path", ct["visualAudit"]["screenshots"][0])
                    c.check_edition(ct, folio.build("vessel-study"))
                    self.assertTrue(all(set(m.keys()) >= {"checkpoint.json", "source.md", "sections"} for m in mock_pipe.explore_mounts_seen))

                    # 2. Local probe fast -> deep
                    with (
                        patch.object(runner, "ask_json", side_effect=mock_pipe.ask_json),
                        patch.object(runner, "explore_readonly", side_effect=mock_pipe.explore_readonly),
                    ):
                        probe = editorial.probe_local(
                            "work",
                            "vessel-study",
                            question="底座到底有没有戳记？",
                            edition=ed1["id"],
                            part=1,
                            ref=ct["parts"][0]["quotation"]["ref"],
                            excerpt=ct["parts"][0]["quotation"]["excerpt"],
                        )
                    self.assertEqual(probe["tierUsed"], "deep")
                    self.assertEqual(probe["epistemicKind"], "reader")
                    loaded = c.load("vessel-study")
                    self.assertEqual(len(loaded["probes"]), 1)
                    self.assertEqual(loaded["runtime"]["backend"], "pi")

                    # 3. Rival pair edition (using fresh variant)
                    mock_rival = _MockPipeline(book, rival_pair=True)
                    with (
                        patch.object(runner, "ask_json", side_effect=mock_rival.ask_json),
                        patch.object(runner, "explore_readonly", side_effect=mock_rival.explore_readonly),
                        patch.object(
                            visual_audit,
                            "capture_screenshots",
                            return_value=[],
                        ),
                    ):
                        ed_rival = c.produce("vessel-study", fresh="rival-check")
                    self.assertEqual(ed_rival["content"]["editorialDossier"]["decision"], "rival_pair")
                    self.assertEqual(len(ed_rival["content"]["rivalReadings"]), 1)
                    self.assertTrue(ed_rival["content"]["rivalDivergence"])
                    c.check_edition(ed_rival["content"], folio.build("vessel-study"))

                    # 4. Detached offline fallback for v2
                    with patch.object(folio, "build", side_effect=ValueError("unmounted")):
                        detached = c.book_for("vessel-study", ed_rival)
                    self.assertEqual(detached["sourceStatus"], "detached-exemplar")
                    self.assertIn(ct["reopenRef"], detached["references"])

                    # 5. Re-author from an earlier v1 edition -> revisionDiff + preserve v1 file + notebook compare
                    v1_content = {
                        "schemaVersion": 1,
                        "work": "vessel-study",
                        "fingerprint": book.f["fingerprint"],
                        "sourceStatus": book.f["sourceStatus"],
                        "title": "旧版线性读法",
                        "question": "刻痕说明了什么？",
                        "opening": "第一页有刻痕。",
                        "throughline": "旧版线性主线。",
                        "returnTo": "回到第一页。",
                        "survey": [],
                        "parts": [
                            {
                                "title": "旧版第一节",
                                "pivot": "看刻痕",
                                "sections": [list(book.sid.keys())[0]],
                                "design": "旧版设计",
                                "readRefs": [book.keys[mock_pipe.src1], book.keys[mock_pipe.note1]],
                                "readFigures": [],
                                "imagePages": [],
                                "paragraphs": [
                                    {"text": "第一页记述器沿刻痕而未见底戳，这里用足够长度展开旧版的第一段讨论。" * 5, "refs": [book.keys[mock_pipe.src1]]},
                                    {"text": "旧版第二段只引用精读笔记提醒读法边界，保留足够的学术说明文字。" * 5, "refs": [book.keys[mock_pipe.note1]]},
                                ],
                                "quotation": {
                                    "ref": book.keys[mock_pipe.src1],
                                    "excerpt": mock_pipe._step_excerpt(mock_pipe.src1),
                                    "translation": "",
                                },
                                "visual": ed1["content"]["parts"][0]["visual"],
                                "graph": ed1["content"]["parts"][0]["graph"],
                                "challenge": ed1["content"]["parts"][0]["challenge"],
                                "review": {"verdict": "pass", "note": "v1", "edits": []},
                            }
                        ],
                        "links": [],
                        "experiment": {**ed1["content"]["experiment"], "refs": [book.keys[mock_pipe.src1]]},
                        "review": {"verdict": "pass", "note": "v1", "edits": []},
                    }
                    v1_id = c.digest(v1_content)[:40]
                    v1_row = {
                        "id": v1_id,
                        "digest": c.digest(v1_content),
                        "content": v1_content,
                        "createdAt": "2026-01-01T00:00:00+00:00",
                        "model": "v1-test",
                        "effort": "high",
                        "calls": {},
                        "notesCount": 2,
                    }
                    c.save(c.destination("vessel-study") / f"{v1_id}.json", v1_row)
                    v1_bytes_before = (c.destination("vessel-study") / f"{v1_id}.json").read_bytes()

                    with (
                        patch.object(runner, "ask_json", side_effect=mock_pipe.ask_json),
                        patch.object(runner, "explore_readonly", side_effect=mock_pipe.explore_readonly),
                        patch.object(visual_audit, "capture_screenshots", return_value=[]),
                    ):
                        ed_reauth = c.produce(
                            "vessel-study",
                            question="从灰烬缺口重新全篇编创",
                            token=ed1["id"],
                            whole=True,
                            against=v1_id,
                        )
                    self.assertEqual((c.destination("vessel-study") / f"{v1_id}.json").read_bytes(), v1_bytes_before)
                    self.assertIn("revisionDiff", ed_reauth["content"])
                    self.assertEqual(ed_reauth["content"]["revisionDiff"]["againstEdition"], v1_id)

                    with (
                        patch.object(runner, "ask_json", side_effect=mock_pipe.ask_json),
                        patch.object(runner, "explore_readonly", side_effect=mock_pipe.explore_readonly),
                        patch.object(visual_audit, "capture_screenshots", return_value=[]),
                    ):
                        ed_from_v1 = c.produce(
                            "vessel-study",
                            question="直接从旧版重编全篇",
                            token=v1_id,
                            whole=True,
                        )
                    self.assertEqual(ed_from_v1["content"]["revisionDiff"]["againstEdition"], v1_id)

                    f_live = folio.build("vessel-study")
                    nb = notebook.build(f_live, ed_reauth)
                    self.assertTrue(any(e["kind"] == "选题档案" for e in nb["entries"]))
                    self.assertTrue(any(e["kind"] == "交互展台" for e in nb["entries"]))
                    self.assertTrue(any(e["kind"] == "材料边界" for e in nb["entries"]))
                    cmp_v1_v2 = notebook.compare(f_live, v1_row, ed_reauth)
                    self.assertEqual(cmp_v1_v2["schemaVersions"], {"before": 1, "after": 2})
                    self.assertIn("交互展台", cmp_v1_v2["parts"][0]["changed"])
                    cmp_v2_v2 = notebook.compare(f_live, ed1, ed_reauth)
                    self.assertEqual(cmp_v2_v2["schemaVersions"], {"before": 2, "after": 2})

                    # 6. Check validation rejections on corrupted v2 edition
                    bad_voice = deepcopy(ct)
                    bad_voice["parts"][0]["paragraphs"][0]["voice"] = "source"
                    bad_voice["parts"][0]["paragraphs"][0]["epistemicKind"] = "source"
                    bad_voice["parts"][0]["paragraphs"][0]["refs"] = [book.keys[mock_pipe.note1]]
                    with self.assertRaisesRegex(ValueError, "source"):
                        c.check_edition(bad_voice, f_live)

                    bad_pal = deepcopy(ct)
                    bad_pal["palette"]["accent"] = "red"
                    with self.assertRaises(ValueError):
                        c.check_edition(bad_pal, f_live)

                    bad_reopen = deepcopy(ct)
                    bad_reopen["reopenRef"] = "missing-ref"
                    with self.assertRaisesRegex(ValueError, "reopenRef"):
                        c.check_edition(bad_reopen, f_live)

                    bad_rival = deepcopy(ct)
                    bad_rival["editorialDossier"]["decision"] = "rival_pair"
                    bad_rival["editorialDossier"]["candidates"][1]["status"] = "rival"
                    with self.assertRaisesRegex(ValueError, "rivalReadings"):
                        c.check_edition(bad_rival, f_live)

                    bad_exhibit = deepcopy(ct)
                    bad_exhibit["parts"][0]["exhibit"]["data"]["lines"][0]["gaps"][0]["ref"] = "non-existent-ref"
                    with self.assertRaises(ValueError):
                        c.check_edition(bad_exhibit, f_live)
                finally:
                    config.reset()

    def test_scout_fast_tier_multibatch_and_legacy_routing(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home, palace, _ = self._setup_workspace(tmp)
            # Create a large note (> 43000 chars) so Stage 1 triggers fast-tier batch scouting
            arch = palace / "readings" / "vessel-study"
            (arch / "sections" / "ch01-s01-rim.md").write_text(
                "# Section 1 — Rim Markings\n- Status: read\n\n## Section précis\n- " + ("Detailed physical record. " * 2500),
                encoding="utf-8",
            )
            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", palace / "readings"),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
                patch.object(c, "CACHE", tmp / "cache" / "studio"),
            ):
                config.configure(readings=str(palace / "readings"))
                try:
                    run = c.Run("vessel-study")
                    tiers_used = []

                    def mock_ask(prompt, schema, *, tier="deep", **kwargs):
                        tiers_used.append(tier)
                        batch_refs = [ln.split()[0] for ln in prompt.splitlines() if ln.startswith("R") and " note " in ln]
                        ans = {"points": [{"thought": "长文分段线索保留前后变化。", "refs": batch_refs[:1]}]}
                        kwargs["validate"](ans)
                        return ans, {"ok": True, "tier": tier, "toolTrace": [], "assets": []}

                    with patch.object(runner, "ask_json", side_effect=mock_ask):
                        pts, direct = editorial.scout_work(run)
                    self.assertTrue(pts)
                    self.assertEqual(direct, [])
                    self.assertTrue(all(t == "fast" for t in tiers_used))

                    with patch.object(editorial, "produce_v2", side_effect=AssertionError("should not call v2")) as _:
                        with patch.object(c, "initial_reading", side_effect=RuntimeError("legacy reached")):
                            with self.assertRaisesRegex(RuntimeError, "legacy reached"):
                                c.produce("vessel-study", legacy=True)
                finally:
                    config.reset()

    def test_visual_screenshot_normalization_and_packets_assets(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home, palace, _ = self._setup_workspace(tmp)
            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", palace / "readings"),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
                patch.object(c, "CACHE", tmp / "cache" / "studio"),
                patch.object(c.generation, "run", side_effect=AssertionError("codex must not be called")),
            ):
                config.configure(readings=str(palace / "readings"))
                try:
                    wiki.compile_all()
                    book = c.Book("vessel-study")
                    mock_pipe = _MockPipeline(book)

                    def fake_capture(specs, out_dir, **kwargs):
                        Path(out_dir).mkdir(parents=True, exist_ok=True)
                        shots = []
                        for s in specs[:2]:
                            png = Path(out_dir) / f"{s['id']}.png"
                            png.write_bytes(b"\x89PNG\r\n\x1a\nfake")
                            shots.append(
                                {
                                    "id": s["id"],
                                    "label": s["label"],
                                    "kind": s["kind"],
                                    "stateIndex": s["stateIndex"],
                                    "htmlPath": str(Path(out_dir) / f"{s['id']}.html"),
                                    "pngPath": str(png),
                                    "file": png.name,
                                    "method": "chrome",
                                    "ok": True,
                                    "error": "",
                                }
                            )
                        return shots

                    def ask_with_asset(prompt, schema, *, tier="deep", **kwargs):
                        ans, stats = mock_pipe.ask_json(prompt, schema, tier=tier, **kwargs)
                        if "制作单幕展台" in kwargs.get("name", ""):
                            stats["assets"] = [
                                {
                                    "id": "illus-01",
                                    "assetName": "schematic.png",
                                    "caption": "器物刻痕示意分布图（非实测）",
                                    "provenance": "generated-illustration",
                                    "notPrimaryEvidence": True,
                                    "promptSummary": "schematic of rim marks",
                                    "refs": [mock_pipe.src1],
                                }
                            ]
                        return ans, stats

                    with (
                        patch.object(runner, "ask_json", side_effect=ask_with_asset),
                        patch.object(runner, "explore_readonly", side_effect=mock_pipe.explore_readonly),
                        patch.object(visual_audit, "capture_screenshots", side_effect=fake_capture),
                    ):
                        ed = c.produce("vessel-study")

                    shots = ed["content"]["visualAudit"]["screenshots"]
                    self.assertEqual(len(shots), 2)
                    self.assertEqual(set(shots[0].keys()), {"id", "label", "assetName", "path"})
                    self.assertTrue(Path(shots[0]["path"]).is_file())
                    self.assertIn("visuals", shots[0]["path"])
                    self.assertEqual(len(ed["content"]["assets"]), 1)
                    self.assertTrue(ed["content"]["assets"][0]["notPrimaryEvidence"])
                finally:
                    config.reset()

    def test_architect_reading_distinct_cap_and_id_errors(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home, palace, _ = self._setup_workspace(tmp)
            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", palace / "readings"),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
                patch.object(c, "CACHE", tmp / "cache" / "studio"),
            ):
                config.configure(readings=str(palace / "readings"))
                try:
                    wiki.compile_all()
                    run = c.Run("vessel-study")
                    b = run.book
                    b.f.setdefault("figures", {})["fig-synthetic-1"] = {
                        "locator": "PDF p. 1",
                        "text": "Rim vessel diagram",
                        "url": "",
                        "workUrl": "",
                        "sectionIds": [],
                    }
                    b.images["F1"] = "fig-synthetic-1"
                    r_valid = next(iter(b.refs.keys()))
                    sid_valid = next(iter(b.sid.keys()))
                    f_valid = "F1"
                    page_valid = next(v.get("page") for v in b.refs.values() if v["kind"] == "source")
                    captured = {}

                    def mock_ask(prompt, schema, **kwargs):
                        captured["validate"] = kwargs["validate"]
                        captured["prompt"] = prompt
                        return (
                            {
                                "title": "测试标题",
                                "question": "核心问题？",
                                "opening": "开场导读。",
                                "throughline": "贯穿主线。",
                                "returnTo": "回到原点。",
                                "reopenRef": r_valid,
                                "pacing": {"withheldReveals": []},
                                "boundaries": [],
                                "steps": [
                                    {
                                        "title": "第一步",
                                        "pivot": "转折点",
                                        "sections": [sid_valid],
                                        "pages": [page_valid],
                                        "refs": [r_valid],
                                        "figures": [f_valid],
                                        "withhold": "",
                                        "note": "推进。",
                                    }
                                ],
                            },
                            {"ok": True, "toolTrace": [], "assets": []},
                        )

                    dossier = {"candidates": [{"refs": [r_valid]}]}
                    with patch.object(runner, "ask_json", side_effect=mock_ask):
                        editorial.architect_reading(run, [], [r_valid], dossier, salt="cap-test")

                    self.assertIn("1–8 个", captured["prompt"])
                    self.assertIn("1–12 个", captured["prompt"])
                    self.assertIn("0–6 个", captured["prompt"])

                    validate = captured["validate"]
                    over_cap = {
                        "title": "标题",
                        "question": "问题",
                        "opening": "开场",
                        "throughline": "主线",
                        "returnTo": "回到",
                        "reopenRef": r_valid,
                        "pacing": {"withheldReveals": []},
                        "boundaries": [],
                        "steps": [
                            {
                                "title": "超限步",
                                "pivot": "超限",
                                "sections": [sid_valid] * 9,
                                "pages": [page_valid] * 17,
                                "refs": [r_valid] * 13,
                                "figures": [f_valid] * 7,
                                "withhold": "",
                                "note": "检验超限计数报错。",
                            }
                        ],
                    }
                    with self.assertRaises(ValueError) as cap_ctx:
                        validate(over_cap)
                    cap_msg = str(cap_ctx.exception)
                    self.assertIn("1–8 个", cap_msg)
                    self.assertIn("0–16 个", cap_msg)
                    self.assertIn("1–12 个", cap_msg)
                    self.assertIn("0–6 个", cap_msg)
                    self.assertNotIn("未知 R 编号", cap_msg)
                    self.assertNotIn("未知 F 编号", cap_msg)

                    bad_ids = deepcopy(over_cap)
                    bad_ids["steps"][0].update(
                        {
                            "sections": ["unknown-sec"],
                            "pages": [9999],
                            "refs": ["R999"],
                            "figures": ["F999"],
                        }
                    )
                    with self.assertRaises(ValueError) as id_ctx:
                        validate(bad_ids)
                    id_msg = str(id_ctx.exception)
                    self.assertIn("未知目录 id", id_msg)
                    self.assertIn("不在档案的页码", id_msg)
                    self.assertIn("未知 R 编号", id_msg)
                    self.assertIn("未知 F 编号", id_msg)
                finally:
                    config.reset()

    def test_check_scene_rejects_non_source_quote_before_excerpt_mismatch(self):
        long_para_a = "第一段详细分析材料分布与文本表述之间的差异，考察早期记载与后出编目之间的对应关系与限定条件。" * 5
        long_para_b = "第二段进一步对照不同档案段落的证据效力，避免把图录转述或二级评注直接当成一手原文依据。" * 5
        refs_with_source = {
            "R1": {"kind": "source", "text": "Primary field record on page ten.", "locator": "PDF p. 10"},
            "R2": {
                "kind": "atlas",
                "text": "全书的独立证据原则",
                "quote": "textual narratives and material patterns as independent evidence",
                "locator": "核读图读 · PDF p. 10",
            },
        }
        scene = {
            "paragraphs": [
                {"text": long_para_a, "refs": ["R1"]},
                {"text": long_para_b, "refs": ["R2"]},
            ],
            "quotation": {
                "ref": "R2",
                "excerpt": "textual narratives and material patterns as independent evidence",
                "translation": "文本叙事与物质格局作为独立证据",
            },
            "visual": {
                "form": "comparison",
                "title": "证据对照",
                "instruction": "切换视角",
                "items": [
                    {"id": "i1", "label": "原典", "detail": "一手记录", "ref": "R1", "figure": ""},
                    {"id": "i2", "label": "图读", "detail": "二级归纳", "ref": "R2", "figure": ""},
                    {"id": "i3", "label": "界限", "detail": "材料边界", "ref": "R1", "figure": ""},
                ],
                "views": [
                    {
                        "label": "视角一",
                        "result": "区分一手与二级。",
                        "groups": [{"label": "分组", "entries": [{"item": "i1", "reading": "一手"}, {"item": "i2", "reading": "二级"}, {"item": "i3", "reading": "保留"}]}],
                        "links": [],
                    },
                    {
                        "label": "视角二",
                        "result": "建立对应关系。",
                        "groups": [{"label": "分组", "entries": [{"item": "i1", "reading": "基础"}]}, {"label": "引申", "entries": [{"item": "i2", "reading": "归纳"}, {"item": "i3", "reading": "限定"}]}],
                        "links": [{"from": "i2", "to": "i1", "label": "依托"}],
                    },
                ],
            },
            "graph": {
                "root": "c1",
                "sources": [
                    {"id": "s1", "kind": "材料", "label": "原文", "detail": "记录内容", "refs": ["R1"]},
                    {"id": "s2", "kind": "图读", "label": "归纳", "detail": "方法原则", "refs": ["R2"]},
                ],
                "claims": [{"id": "c1", "label": "须由原文引句", "detail": "不可用图读代替"}],
                "rules": [{"id": "r1", "label": "来源规则", "warrant": "存在原文时优先原文", "from": ["s1", "s2"], "to": "c1"}],
                "boundary": "存在 source 时不可越级引用。",
            },
        }
        with self.assertRaises(ValueError) as ctx:
            c.check_scene(scene, refs_with_source, [])
        msg = str(ctx.exception)
        self.assertIn("source", msg)
        self.assertIn("atlas", msg)
        self.assertNotIn("逐字出现", msg)

        refs_without_source = {
            "R2": refs_with_source["R2"],
            "R3": {"kind": "note", "text": "精读笔记分析局部结构与方法限制。", "locator": "精读 L1–2"},
        }
        scene_no_source = deepcopy(scene)
        scene_no_source["paragraphs"][0]["refs"] = ["R3"]
        for idx in (0, 2):
            scene_no_source["visual"]["items"][idx]["ref"] = "R3"
        scene_no_source["graph"]["sources"][0]["refs"] = ["R3"]
        c.check_scene(scene_no_source, refs_without_source, [])

        scene_bad_excerpt = deepcopy(scene_no_source)
        scene_bad_excerpt["quotation"]["excerpt"] = "unmatched phrase nowhere in quote or text"
        with self.assertRaisesRegex(ValueError, "逐字出现"):
            c.check_scene(scene_bad_excerpt, refs_without_source, [])

    def test_lenses_available_attaches_same_fingerprint_for_v2_without_breaking_v1(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home, palace, _ = self._setup_workspace(tmp)
            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(lenses, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", palace / "readings"),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
                patch.object(c, "CACHE", tmp / "cache" / "studio"),
            ):
                config.configure(readings=str(palace / "readings"))
                try:
                    wiki.compile_all()
                    f = folio.build("vessel-study")
                    src_id = next(k for k, v in f["references"].items() if v["kind"] == "source")
                    note_id = next(k for k, v in f["references"].items() if v["kind"] == "note")

                    v1_content = {
                        "work": "vessel-study",
                        "fingerprint": f["fingerprint"],
                        "art": {"frames": [{"step": 1, "note": "frame 1", "refs": [src_id]}]},
                    }
                    v1_id = c.digest(v1_content)[:40]
                    write_json(
                        c.destination("vessel-study") / f"{v1_id}.json",
                        {"id": v1_id, "digest": c.digest(v1_content), "content": v1_content},
                    )
                    other_v1_id = "b" * 40
                    other_v1_row = {
                        "id": other_v1_id,
                        "content": {"work": "vessel-study", "fingerprint": f["fingerprint"]},
                    }
                    v2_row = {
                        "id": "c" * 40,
                        "content": {"schemaVersion": 2, "work": "vessel-study", "fingerprint": f["fingerprint"]},
                    }
                    stale_v2_row = {
                        "id": "d" * 40,
                        "content": {"schemaVersion": 2, "work": "vessel-study", "fingerprint": "0" * 64},
                    }

                    lens_obj = {
                        "id": "rim-vs-catalog",
                        "title": "器沿与目录异读",
                        "question": "无底戳的刻痕还能如何解读？",
                        "relation": "与主线比较另一种解释路径。",
                        "opening": "先对照刻痕与记录位置。",
                        "movements": [
                            {
                                "title": "第一幕",
                                "paragraphs": [{"text": "原文只见器沿刻痕。", "refs": [src_id], "voice": "source"}],
                                "visual": {
                                    "title": "对照",
                                    "form": "comparison",
                                    "panels": [
                                        {"label": "甲", "focus": "刻痕", "detail": "器沿所见", "status": "source", "refs": [src_id], "asset": {"kind": "frame", "key": "1"}},
                                        {"label": "乙", "focus": "笔记", "detail": "精读转述", "status": "editor", "refs": [note_id], "asset": {"kind": "none", "key": ""}},
                                    ],
                                    "turn": "由此区分观察与命名。",
                                },
                            },
                            {
                                "title": "第二幕",
                                "paragraphs": [{"text": "笔记补充了分类背景。", "refs": [note_id], "voice": "editor"}],
                                "visual": {
                                    "title": "分流",
                                    "form": "comparison",
                                    "panels": [
                                        {"label": "甲", "focus": "直接证据", "detail": "无印记", "status": "source", "refs": [src_id], "asset": {"kind": "none", "key": ""}},
                                        {"label": "乙", "focus": "待证", "detail": "缺化验", "status": "author", "refs": [note_id], "asset": {"kind": "none", "key": ""}},
                                    ],
                                    "turn": "回到原始位置。",
                                },
                            },
                        ],
                        "returnTo": "回到第一页刻痕。",
                        "disagreement": "主要分歧在于计数还是礼器归类。",
                        "open": "仍待补测器内残余物。",
                        "directions": [{"title": "核查底戳", "question": "其余器底是否同样空白？", "refs": [src_id]}],
                    }
                    write_json(
                        fake_home / "atlas" / "lenses" / "vessel-study.json",
                        {"edition": v1_id, "fingerprint": f["fingerprint"], "lenses": [lens_obj]},
                    )

                    self.assertEqual([x["id"] for x in lenses.available(f, {"id": v1_id, "content": v1_content})], ["rim-vs-catalog"])
                    self.assertEqual(lenses.available(f, other_v1_row), [])
                    self.assertEqual([x["id"] for x in lenses.available(f, v2_row)], ["rim-vs-catalog"])
                    self.assertEqual(lenses.available(f, stale_v2_row), [])
                finally:
                    config.reset()

    def test_apply_edits_permits_v2_prose_and_blocks_provenance(self):
        doc = {
            "quotation": {"ref": "R1", "excerpt": "Original rim line"},
            "boundaries": [{"label": "限度", "gap": "旧缺口说明", "neededEvidence": "旧待补材料"}],
            "returnTrip": {"beforeReading": "初读", "afterReading": "后读", "whyChanged": "旧变化说明"},
            "parts": [
                {
                    "paragraphs": [{"text": "段落", "voice": "source"}],
                    "exhibit": {"kind": "plate_dissection", "epistemicNote": "旧材料说明"},
                }
            ],
            "shifts": [
                {
                    "id": "s1",
                    "operation": "anchor",
                    "heading": "旧标题",
                    "tension": "旧张力",
                    "exhibit": {"kind": "concept_drift", "epistemicNote": "旧概念展台说明"},
                }
            ],
        }
        updated, rev = c.apply_edits(
            doc,
            {
                "verdict": "correct",
                "note": "修正材料定性与边界说明",
                "edits": [
                    {"path": "/parts/0/exhibit/epistemicNote", "text": "仅据笔记整理，未附原件。", "reason": "材料状态写实"},
                    {"path": "/shifts/0/exhibit/epistemicNote", "text": "对照两书各自文本范围。", "reason": "明确边界"},
                    {"path": "/boundaries/0/gap", "text": "缺原始测量数据", "reason": "精准化"},
                    {"path": "/returnTrip/whyChanged", "text": "对照后看出制度差异", "reason": "理顺因果"},
                ],
            },
        )
        self.assertEqual(updated["parts"][0]["exhibit"]["epistemicNote"], "仅据笔记整理，未附原件。")
        self.assertEqual(updated["shifts"][0]["exhibit"]["epistemicNote"], "对照两书各自文本范围。")
        self.assertEqual(updated["boundaries"][0]["gap"], "缺原始测量数据")
        self.assertEqual(updated["returnTrip"]["whyChanged"], "对照后看出制度差异")
        self.assertEqual(rev["edits"][0]["before"], "旧材料说明")

        for forbidden_path in ("/quotation/ref", "/quotation/excerpt", "/parts/0/paragraphs/0/voice", "/shifts/0/operation", "/parts/0/exhibit/kind"):
            with self.subTest(path=forbidden_path):
                with self.assertRaisesRegex(ValueError, "只能校订文本字段"):
                    c.apply_edits(
                        doc,
                        {
                            "verdict": "correct",
                            "note": "越界修改测试",
                            "edits": [{"path": forbidden_path, "text": "tampered", "reason": "illegal"}],
                        },
                    )


if __name__ == "__main__":
    main()
