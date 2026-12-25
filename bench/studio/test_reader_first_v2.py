"""Offline deterministic tests for Locus V2 Reader-First Redesign (zero LLM calls)."""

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
    concepts,
    config,
    editorial,
    folio,
    runner,
    visual_audit as va,
    visual_conception as vc,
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


def _create_archive(root: Path, wid: str, title: str, creator: str, *, include_big_contradictions=False):
    arch = root / wid
    (arch / "sections").mkdir(parents=True, exist_ok=True)
    source_text = (
        "# Chapter One\n\n"
        "<!-- pdf-page: 1 -->\n"
        "Tomb M3002 yielded a single bronze bell beside the foot end, while pit H3001 held scattered clay shards.\n\n"
        "<!-- pdf-page: 2 -->\n"
        "Tomb M3296 contained a small 2.65 cm bell dated by C14 analysis to the late Taosi phase.\n\n"
        "<!-- pdf-page: 3 -->\n"
        "Later observers compared the enlarged hall with the enlarged zither without separating space from instrument.\n"
    )
    (arch / "source.md").write_text(source_text, encoding="utf-8")
    (arch / "sections" / "s01-bell.md").write_text(
        "# s01 — M3002 & M3296\n"
        "- Status: read\n"
        "- Source span: PDF p. 1–2\n\n"
        "## Section précis\n"
        "- Distinguishes foot-end burial placement from disturbed pit H3001 fragments.\n\n"
        "## Concepts\n"
        "- boundary: burial placement versus pit disturbance; locator: PDF p. 1\n",
        encoding="utf-8",
    )
    (arch / "sections" / "s02-zither.md").write_text(
        "# s02 — Hall and Zither\n"
        "- Status: read\n"
        "- Source span: PDF p. 3\n\n"
        "## Section précis\n"
        "- Hall size and zither size describe two distinct physical scales.\n\n"
        "## Concepts\n"
        "- boundary: acoustic hall versus instrument body; locator: PDF p. 3\n",
        encoding="utf-8",
    )
    (arch / "synthesis.md").write_text(
        "Core synthesis: physical placement and acoustic scale must be read separately from later ritual assumptions.\n",
        encoding="utf-8",
    )
    contra_body = (
        "Table 15 lists 14 items while Figure 66 counts 15 items; minor typographical discrepancy.\n"
        * (800 if include_big_contradictions else 1)
    )
    (arch / "contradictions.md").write_text(contra_body, encoding="utf-8")
    write_json(
        arch / "checkpoint.json",
        {
            "schema_version": 2,
            "source": {
                "source_id": "sha256:" + ("a" if wid == "taosi-demo" else "b") * 64,
                "fingerprint_strength": "weak",
                "title": title,
                "creators": [creator],
                "edition": "Demo 2026",
                "format": "markdown",
            },
            "reading_plan": {
                "purpose": "test",
                "scope": "whole",
                "section_order": [
                    {"section_id": "s01", "heading_path": "Ch1 > Bells", "source_span": "PDF p. 1–2", "status": "read"},
                    {"section_id": "s02", "heading_path": "Ch1 > Zither", "source_span": "PDF p. 3", "status": "read"},
                ],
            },
        },
    )
    return arch


class _PureProseEditorialMock:
    """Scripted mock for editorial.produce_v2 testing pure-prose sections and landscape=None."""

    def __init__(self, book, *, all_prose=False):
        self.book = book
        self.all_prose = all_prose
        self.r_by_kind = {}
        for rk, row in book.refs.items():
            self.r_by_kind.setdefault(row["kind"], []).append(rk)
        self.srcs = self.r_by_kind["source"]
        self.notes = self.r_by_kind["note"]
        self.sec_ids = list(book.sid.keys())

    def _excerpt(self, rk):
        return self.book.refs[rk]["text"].strip().splitlines()[0][:90]

    def explore_readonly(self, prompt, schema, *, read_mounts, tier="deep", **kwargs):
        ans = {
            "candidates": [
                {
                    "id": "c-distinction",
                    "entryKind": "distant_juxtaposition",
                    "question": "空间尺度的变化为何不能直接等同于器物尺度的变化？",
                    "appeal": "直击 M3002、M3296 与后文筝体讨论之间的核心区分。",
                    "verification": "原文第 1 页与第 3 页分别记录了墓葬埋藏位置与乐器尺度。",
                    "counterEvidence": "现存材料未提供声学实测。",
                    "status": "primary",
                    "refs": [self.srcs[0], self.srcs[-1]],
                },
                {
                    "id": "c-boundary",
                    "entryKind": "epistemic_boundary",
                    "question": "扰坑碎片与墓主足端器组之间的推论边界何在？",
                    "appeal": "能明确区分同埋与同奏。",
                    "verification": "H3001 与 M3002 位置分离。",
                    "counterEvidence": "单墓个案不足以代表全期。",
                    "status": "rejected",
                    "refs": [self.srcs[0], self.notes[0]],
                },
                {
                    "id": "c-drift",
                    "entryKind": "lexical_drift",
                    "question": "尺度用语在两节中的指称对象变化",
                    "appeal": "有助于拆解概念混用。",
                    "verification": "第 3 页区分了厅堂与筝体。",
                    "counterEvidence": "独立成篇素材偏少。",
                    "status": "rejected",
                    "refs": [self.srcs[-1], self.notes[-1]],
                },
            ],
            "rejected": [
                {"id": "c-boundary", "title": "单纯边界线", "reason": "并入主线第一节展开更自然。", "refs": [self.srcs[0]]},
                {"id": "c-drift", "title": "单一词语线", "reason": "覆盖面较窄。", "refs": [self.srcs[-1]]},
            ],
            "decision": "single",
            "selectionReason": "以实存位置与尺度区分为主线最贴近原书思路。",
        }
        if kwargs.get("validate"):
            kwargs["validate"](ans)
        return ans, {"ok": True, "tier": tier, "toolTrace": [{"tool": "read", "path": "source.md", "summary": "ok"}], "assets": []}

    def ask_json(self, prompt, schema, *, tier="deep", **kwargs):
        name = kwargs.get("name", "")
        props = set(schema.get("properties", {}).keys())

        if props == {"points"}:
            ans = {"points": [{"thought": "M3002 足端与 H3001 扰坑应分开阅读。", "refs": [self.srcs[0], self.notes[0]]}]}
        elif props == {"reopenRef", "pacing", "boundaries", "steps", "title", "question", "opening", "throughline", "returnTo"}:
            s0, s1, s2 = self.srcs[0], self.srcs[min(1, len(self.srcs) - 1)], self.srcs[-1]
            n0, n1 = self.notes[0], self.notes[-1]
            ans = {
                "title": "墓内位置与器物尺度",
                "question": "同一墓坑与同一词语如何隐藏两层不同对象？",
                "opening": "陶寺 M3296 骨盆旁的 2.65 厘米小铜铃与 M3002 足端器组提示我们，先看位置再谈合奏。",
                "throughline": "先区分墓葬主位与 H3001 扰坑，再辨析厅堂变大与筝体变大两句不同所指。",
                "returnTo": "回到 M3002 足端原记，重新检视合葬与合奏之间的推理台阶。",
                "reopenRef": s0,
                "pacing": {"withheldReveals": []},
                "boundaries": [
                    {
                        "label": "缺声学复原实测",
                        "gap": "原记只写器物位置与尺寸，未测混响。",
                        "neededEvidence": "发掘原位测绘图与声学实验记录",
                        "refs": [s0],
                    }
                ],
                "steps": [
                    {
                        "title": "M3002 与 H3001 的位置分野",
                        "pivot": "足端原位与扰坑碎陶不能混为一谈",
                        "lead": "以纯正文细读原记位置",
                        "sections": [self.sec_ids[0]],
                        "pages": [],
                        "refs": [s0, n0],
                        "figures": [],
                        "form": "comparison",
                        "design": "纯正文单栏阅读即可说清，无需附加图台。",
                    },
                    {
                        "title": "M3296 的 C14 年代刻度",
                        "pivot": "2.65 厘米小铜铃不凭空放大意义",
                        "lead": "直接延续正文说明年代与尺度",
                        "sections": [self.sec_ids[0]],
                        "pages": [],
                        "refs": [s1, n0],
                        "figures": [],
                        "form": "timeline",
                        "design": "省略蓝图，保持安静连续阅读。",
                    },
                    {
                        "title": "场地变大与筝体变大",
                        "pivot": "两处原句指向不同物理对象",
                        "lead": "并读原句辨清空间与乐器",
                        "sections": [self.sec_ids[-1]],
                        "pages": [],
                        "refs": [s2, n1],
                        "figures": [],
                        "form": "comparison",
                        "design": "采用轻量 quote_pair 并读两处表述。" if not self.all_prose else "纯正文说明两句差别。",
                    },
                ],
            }
        elif props == {"centralRelation", "proposals", "palette", "typography", "landscape", "exhibitBlueprints"}:
            blueprints = (
                []
                if self.all_prose
                else [
                    {
                        "partIndex": 1,
                        "kind": "none",
                        "focus": "正文已清楚交代位置分野",
                        "designPrompt": "",
                        "layout": "quiet_prose",
                        "exhibitJustification": "单靠正文即可说清，省略图台以免打断阅读。",
                    },
                    # Intentionally omit partIndex=2 from exhibitBlueprints to verify omitted blueprint skips build_exhibit!
                    {
                        "partIndex": 3,
                        "kind": "quote_pair",
                        "focus": "场地尺度与筝体尺度并读",
                        "designPrompt": "并置两处表述突出分叉点",
                        "layout": "split_compare",
                        "exhibitJustification": "并读两处原文能一眼看出所指对象的转换。",
                    },
                ]
            )
            ans = {
                "centralRelation": "让读者先从安静正文看清位置与尺度分野，只在真正需要并读处展开对照。",
                "proposals": [
                    {
                        "id": "p-quiet",
                        "title": "直入正文无全景方案",
                        "metaphor": "以留白和精准并读替代冗余全景",
                        "topology": "none",
                        "palette": PALETTE_A,
                        "typography": "editorial-serif",
                        "exhibitKinds": [] if self.all_prose else ["none", "quote_pair"],
                        "strength": "不被宏观外壳阻拦，直接进入 M3296 与 M3002 的具体材料。",
                        "whyChosenOrRejected": "最贴合短幅精读节奏，予采纳。",
                        "selected": True,
                    },
                    {
                        "id": "p-const",
                        "title": "全篇星图方案",
                        "metaphor": "以多节点星图串联三节",
                        "topology": "constellation",
                        "palette": PALETTE_B,
                        "typography": "archival-plate",
                        "exhibitKinds": ["spatial_constellation"],
                        "strength": "可俯瞰全篇结构",
                        "whyChosenOrRejected": "三节短篇无需前置星图阻挡开场，故淘汰。",
                        "selected": False,
                    },
                ],
                "palette": PALETTE_A,
                "typography": "editorial-serif",
                "landscape": None,
                "exhibitBlueprints": blueprints,
            }
        elif props == {"paragraphs", "quotation", "boundaryNote", "visual", "graph", "challenge"}:
            if "M3002" in name:
                rk, nk = self.srcs[0], self.notes[0]
                p1 = "陶寺 M3002 的发掘记录把铜铃明确记在墓主足端，而陶片则散见于 H3001 扰坑之中。这一空间分离本身就是最直接的一手材料，提醒读者不可未经核对便将不同层位的器物并作同一组合。" * 3
            elif "M3296" in name:
                rk, nk = self.srcs[min(1, len(self.srcs) - 1)], self.notes[0]
                p1 = "陶寺 M3296 出土的小铜铃仅长 2.65 厘米，经 C14 测年归入陶寺晚期。如此细小的物理尺度与明确年代一起界定了讨论起点，避免了用后世宏大礼乐想象倒推早期实物。" * 3
            else:
                rk, nk = self.srcs[-1], self.notes[-1]
                p1 = "第三页把后来观察者将厅堂扩大与筝体扩大相提并论的做法摆上台面，指出空间尺度与乐器形制本属两类不同对象，不能借同一形容词悄悄跨越。" * 3
            p2 = "精读笔记进一步提醒，区分物理观察与功能推论之后，才能判断哪一步推理需要额外证据支撑，而不会把位置邻近当成必然合奏。" * 3
            ans = {
                "paragraphs": [
                    {"text": p1, "refs": [rk], "voice": "source"},
                    {"text": p2, "refs": [nk], "voice": "note"},
                ],
                "quotation": {"ref": rk, "excerpt": self._excerpt(rk), "translation": "原记录核对译文。"},
                "boundaryNote": {"title": "证据界限", "text": "现有文本未附现场声学实测，仅能据位置与尺度立论。", "refs": [rk, nk]},
                "visual": {
                    "form": "comparison",
                    "title": "观察与推论",
                    "instruction": "对照两层材料",
                    "items": [
                        {"id": "i1", "label": "原位记录", "detail": "直接记载", "ref": rk, "figure": ""},
                        {"id": "i2", "label": "精读区分", "detail": "概念划界", "ref": nk, "figure": ""},
                        {"id": "i3", "label": "未证推论", "detail": "待检前提", "ref": rk, "figure": ""},
                    ],
                    "views": [
                        {
                            "label": "原位所见",
                            "result": "先锚定物理位置与尺寸。",
                            "groups": [{"label": "一手", "entries": [{"item": "i1", "reading": "明文所记"}, {"item": "i2", "reading": "暂存"}, {"item": "i3", "reading": "悬置"}]}],
                            "links": [],
                        },
                        {
                            "label": "推论核对",
                            "result": "区分可推与待证。",
                            "groups": [{"label": "基础", "entries": [{"item": "i1", "reading": "依据"}]}, {"label": "审辨", "entries": [{"item": "i2", "reading": "界限"}, {"item": "i3", "reading": "需补证"}]}],
                            "links": [{"from": "i2", "to": "i1", "label": "核对"}],
                        },
                    ],
                },
                "graph": {
                    "root": "c1",
                    "sources": [
                        {"id": "s1", "kind": "材料", "label": "原始位置", "detail": "墓内所记", "refs": [rk]},
                        {"id": "s2", "kind": "精读转述", "label": "尺度区分", "detail": "笔记界定", "refs": [nk]},
                    ],
                    "claims": [{"id": "c1", "label": "位置不等同于合奏", "detail": "须补足功能证据"}],
                    "rules": [{"id": "r1", "label": "位置与尺度互限", "warrant": "缺直接演奏实证", "from": ["s1", "s2"], "to": "c1"}],
                    "boundary": "仅据现存文本，不作过度还原。",
                },
                "challenge": {
                    "hypothesis": "若不同层位器物分属不同仪式环节，则不宜合并推演。",
                    "rival": "也可能反映多次追祭后的混合扰动。",
                    "observation": "核对扰坑土层与器物断口是否跨层拼合。",
                    "transfer": "若另一遗址出现同坑异层器组，应先核查什么？",
                    "response": "应先区分原位随葬与后期扰动层位。",
                },
            }
        elif props == {"kind", "title", "instruction", "epistemicNote", "payloadJson"}:
            kind = schema["properties"]["kind"]["enum"][0]
            assert kind == "quote_pair", f"Unexpected exhibit kind built: {kind}"
            rk = self.srcs[-1]
            nk = self.notes[-1]
            payload = {
                "pairs": [
                    {
                        "id": "qp1",
                        "focusWord": "变大",
                        "contrast": "“厅堂变大”说的是建筑空间，“筝体变大”说的是乐器形制，二者不能直接画等号。",
                        "left": {
                            "label": "原文表述",
                            "excerpt": self._excerpt(rk),
                            "ref": rk,
                            "epistemicKind": "source",
                        },
                        "right": {
                            "label": "精读辨析",
                            "excerpt": "Hall size and zither size describe two distinct physical scales.",
                            "ref": nk,
                            "epistemicKind": "note",
                        },
                    }
                ]
            }
            ans = {
                "kind": "quote_pair",
                "title": "两处尺度并读",
                "instruction": "",
                "epistemicNote": "左侧摘自原文第 3 页，右侧来自精读笔记，用于区分对象所指。",
                "payloadJson": json.dumps(payload, ensure_ascii=False),
            }
        elif props == {"opening", "throughline", "returnTo", "links", "experiment"}:
            s0, s1, s2 = self.srcs[0], self.srcs[min(1, len(self.srcs) - 1)], self.srcs[-1]
            ans = {
                "opening": "从 M3296 骨盆旁的 2.65 厘米小铜铃与 M3002 足端器组出发，先看位置再谈推论。",
                "throughline": "全篇由陶寺墓内与 H3001 扰坑的位置分野切入，进而辨清厅堂与筝体两套尺度。",
                "returnTo": "回到 M3002 原记，位置证据与功能推论必须始终分层标明。",
                "links": [
                    {
                        "a": 1,
                        "b": 3,
                        "left": s0,
                        "right": s2,
                        "title": "层位分离与尺度分离",
                        "relation": "互照",
                        "reading": "一处是空间层位不可混同，一处是建筑与乐器尺度不可混同。",
                        "ask": "若新增声学实测，哪一前提会先被改写？",
                    }
                ],
                "experiment": {
                    "title": "假想层位与尺度辨别练习",
                    "setup": "假想发掘取得一组新墓葬器物原位图与断口拼合记录（假想情境，非本书实测）。",
                    "refs": [s0, s1],
                    "possibilities": [
                        {"id": "h1", "label": "一次原位组合", "premise": "若器物均位于原墓底且无跨层扰动，则支持同一组合。"},
                        {"id": "h2", "label": "后期扰动混入", "premise": "若碎片仅见于扰坑填土且与墓底器物无拼合，则支持分期混入。"},
                    ],
                    "tests": [
                        {"label": "核查碎片是否可与墓底器物直接拼合", "excludes": [{"id": "h2", "why": "直接原位拼合削弱后期外来混入说"}]},
                        {"label": "核对扰坑开口层位是否晚于墓口", "excludes": [{"id": "h1", "why": "晚期开口打破关系不支持一次原位埋藏"}]},
                    ],
                    "insight": "先区分层位与尺度，再检验功能假说。",
                },
            }
        elif props == {"verdict", "note", "edits"}:
            ans = {"verdict": "pass", "note": "引文、考古编号（M3002/M3296/H3001/C14）与纯正文版式均通过核验。", "edits": []}
        else:
            raise AssertionError(f"Unexpected mock schema in {name}: {props}")

        if kwargs.get("validate"):
            kwargs["validate"](ans)
        return ans, {"ok": True, "tier": tier, "toolTrace": [], "assets": []}


class ReaderFirstV2Tests(TestCase):
    def test_editorial_produce_v2_pure_prose_skips_build_exhibit_and_omits_landscape(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home = tmp / "home"
            palace = fake_home / "palace"
            readings = palace / "readings"
            readings.mkdir(parents=True, exist_ok=True)
            _create_archive(readings, "taosi-demo", "Taosi Sound & Scale", "A. Scholar")

            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", readings),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
                patch.object(c, "CACHE", tmp / "cache" / "studio"),
                patch.object(c.generation, "run", side_effect=AssertionError("codex must not be called")),
            ):
                config.configure(readings=str(readings))
                try:
                    wiki.compile_all()
                    book = c.Book("taosi-demo")

                    # Case A: Mixed (Part 1 kind='none', Part 2 omitted blueprint, Part 3 quote_pair) + landscape=None
                    mock_mixed = _PureProseEditorialMock(book, all_prose=False)
                    with (
                        patch.object(runner, "ask_json", side_effect=mock_mixed.ask_json),
                        patch.object(runner, "explore_readonly", side_effect=mock_mixed.explore_readonly),
                        patch.object(vc, "build_exhibit", wraps=vc.build_exhibit) as spy_build,
                        patch.object(va, "capture_screenshots", return_value=[]),
                    ):
                        ed_mixed = editorial.produce_v2("taosi-demo")

                    # Strictly 0 build_exhibit calls for pure-prose Parts 1 & 2, exactly 1 for Part 3!
                    self.assertEqual(spy_build.call_count, 1)
                    called_bp = spy_build.call_args.args[2]
                    self.assertEqual(called_bp["partIndex"], 3)
                    self.assertEqual(called_bp["kind"], "quote_pair")

                    ct = ed_mixed["content"]
                    self.assertIsNone(ct["landscape"])
                    self.assertIsNone(ct["parts"][0]["exhibit"])
                    self.assertIsNone(ct["parts"][1]["exhibit"])
                    self.assertEqual(ct["parts"][0]["layout"], "quiet_prose")
                    self.assertEqual(ct["parts"][1]["layout"], "quiet_prose")
                    self.assertEqual(ct["parts"][2]["layout"], "split_compare")
                    self.assertEqual(ct["parts"][2]["exhibit"]["kind"], "quote_pair")
                    self.assertEqual(ct["visualAudit"]["verdict"], "pass")
                    c.check_edition(ct, folio.build("taosi-demo"))

                    loaded = c.load("taosi-demo")
                    self.assertIsNotNone(loaded["edition"])
                    self.assertIsInstance(loaded["incomingConcepts"], list)
                    self.assertIsInstance(loaded["advisories"], list)

                    # Case B: All-prose (landscape=None AND exhibitBlueprints=[]) -> 0 build_exhibit calls & skipped audit
                    mock_all_prose = _PureProseEditorialMock(book, all_prose=True)
                    with (
                        patch.object(runner, "ask_json", side_effect=mock_all_prose.ask_json),
                        patch.object(runner, "explore_readonly", side_effect=mock_all_prose.explore_readonly),
                        patch.object(vc, "build_exhibit", wraps=vc.build_exhibit) as spy_zero,
                        patch.object(va, "capture_screenshots", side_effect=AssertionError("must short-circuit without Chrome")),
                    ):
                        ed_prose = editorial.produce_v2("taosi-demo", fresh="all-prose")

                    self.assertEqual(spy_zero.call_count, 0)
                    ct_prose = ed_prose["content"]
                    self.assertIsNone(ct_prose["landscape"])
                    self.assertTrue(all(p["exhibit"] is None for p in ct_prose["parts"]))
                    self.assertEqual(ct_prose["visualAudit"]["method"], "skipped")
                    self.assertEqual(ct_prose["visualAudit"]["verdict"], "pass")
                    c.check_edition(ct_prose, folio.build("taosi-demo"))
                finally:
                    config.reset()

    def test_concepts_compose_pure_prose_skips_build_exhibit_and_writeback_filtering(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home = tmp / "home"
            palace = fake_home / "palace"
            readings = palace / "readings"
            readings.mkdir(parents=True, exist_ok=True)
            _create_archive(readings, "taosi-demo", "Taosi Sound & Scale", "A. Scholar")
            _create_archive(readings, "zither-demo", "Early Zither Notes", "B. Historian")

            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", readings),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
                patch.object(c, "CACHE", tmp / "cache" / "studio"),
                patch.object(concepts, "CONCEPTS_DIR", palace / "concepts"),
                patch.object(concepts, "PERSONAL_CONCEPTS_DIR", palace / "personal" / "concepts"),
                patch.object(concepts, "CONCEPT_CACHE", tmp / "cache" / "concepts"),
                patch.object(c.generation, "run", side_effect=AssertionError("codex must not be called")),
            ):
                config.configure(readings=str(readings))
                try:
                    wiki.compile_all()
                    fa = folio.build("taosi-demo")
                    fb = folio.build("zither-demo")
                    a_src = next(k for k, v in fa["references"].items() if v["kind"] == "source" and "M3002" in v["text"])
                    a_note = next(k for k, v in fa["references"].items() if v["kind"] == "note" and "Distinguishes" in v["text"])

                    def run_concept_case(concept_name, shift_outcome):
                        def find_alias(prompt_text, wid, kind_word, needle):
                            lines = prompt_text.splitlines()
                            for i, ln in enumerate(lines):
                                if ln.startswith("C") and f"[{wid} | {kind_word}" in ln:
                                    body_lines = []
                                    for nxt in lines[i + 1 :]:
                                        if (nxt.startswith("C") and " [" in nxt) or nxt.startswith("=== "):
                                            break
                                        body_lines.append(nxt)
                                    if needle in "\n".join(body_lines):
                                        return ln.split()[0]
                            raise AssertionError(f"Alias not found for {wid}/{kind_word}/{needle}")

                        def mock_explore(prompt, schema, *, read_mounts, tier="deep", **kwargs):
                            ca_src = find_alias(prompt, "taosi-demo", "source", "M3002")
                            ca_note = find_alias(prompt, "taosi-demo", "note", "Distinguishes")
                            cb_src = find_alias(prompt, "zither-demo", "source", "enlarged hall")
                            ans = {
                                "title": f"跨书追踪「{concept_name}」",
                                "question": "两书中的界限概念是否真能改写首书理解？",
                                "opening": "先锚定墓内位置界限，再对照后文空间与乐器之别。",
                                "throughline": "通过比对两部作品的界限操作，诚实判定是否产生实质改写。",
                                "returnTo": "带着比较后的区分回到第一部作品的足端原记。",
                                "shifts": [
                                    {
                                        "id": "sh-1",
                                        "workId": "taosi-demo",
                                        "workTitle": "Taosi Sound & Scale",
                                        "operation": "anchor",
                                        "heading": "墓内足端与扰坑之界",
                                        "detail": "原文将墓底足端铜铃与扰坑陶片分开记载。",
                                        "refs": [ca_src, ca_note],
                                        "tension": "层位边界先于合奏推论",
                                        "quotation": {
                                            "ref": ca_src,
                                            "excerpt": "Tomb M3002 yielded a single bronze bell beside the foot end",
                                            "translation": "M3002 墓主足端出一枚铜铃。",
                                        },
                                        "paragraphs": [{"text": "原文明确区分 M3002 足端与 H3001 扰坑。", "refs": [ca_src], "voice": "source"}],
                                        "boundaryNote": {"title": "层位边界", "text": "未附演奏现场实证。", "refs": [ca_src]},
                                    },
                                    {
                                        "id": "sh-2",
                                        "workId": "zither-demo",
                                        "workTitle": "Early Zither Notes",
                                        "operation": "narrow",
                                        "heading": "空间与器物两套尺度",
                                        "detail": "厅堂扩大与筝体扩大分别描述建筑和乐器。",
                                        "refs": [cb_src],
                                        "tension": "同词不可跨对象复用",
                                        "quotation": {
                                            "ref": cb_src,
                                            "excerpt": "Later observers compared the enlarged hall with the enlarged zither",
                                            "translation": "后世观察者并举厅堂变大与筝体变大。",
                                        },
                                        "paragraphs": [{"text": "原文提醒不可把厅堂尺度混同于器物形制。", "refs": [cb_src], "voice": "source"}],
                                        "boundaryNote": {"title": "跨书边界", "text": "两书对象分属不同场域。", "refs": [cb_src]},
                                    },
                                ],
                                "returnTrip": {
                                    "workId": "taosi-demo",
                                    "workTitle": "Taosi Sound & Scale",
                                    "ref": ca_src,
                                    "excerpt": "Tomb M3002 yielded a single bronze bell beside the foot end",
                                    "sourceRef": ca_src,
                                    "sourceExcerpt": "Tomb M3002 yielded a single bronze bell beside the foot end",
                                    "noteRef": ca_note,
                                    "noteExcerpt": "Distinguishes foot-end burial placement from disturbed pit H3001 fragments.",
                                    "part": 2,
                                    "triggerDetail": "《Early Zither Notes》区分建筑空间与器物本体，防止把位置邻近读成单一合奏。",
                                    "shiftOutcome": shift_outcome,
                                    "reopenedPremises": ["同墓出土即同场演奏"] if shift_outcome != "no_shift" else [],
                                    "beforeReading": "初读只把足端与扰坑看作发掘记录细节。",
                                    "afterReading": "重读后明确把物理空间边界与制度功能推论切分开。" if shift_outcome != "no_shift" else "两处仅词面相近，原理解保持不变。",
                                    "whyChanged": "跨书尺度区分避免了跨越证据层级的推论。" if shift_outcome != "no_shift" else "仅表面同词，到此诚实止步。",
                                },
                                "boundaries": [
                                    {
                                        "label": "跨书不能直接互证",
                                        "gap": "两书对象年代与语境不同",
                                        "neededEvidence": "各自原境补充材料",
                                        "refs": [ca_src, cb_src],
                                    }
                                ],
                            }
                            if kwargs.get("validate"):
                                kwargs["validate"](ans)
                            return ans, {"ok": True, "tier": tier, "toolTrace": [], "assets": []}

                        def mock_ask(prompt, schema, *, tier="deep", **kwargs):
                            props = set(schema.get("properties", {}).keys())
                            if props == {"scopeDecision", "selectedWorks", "excludedWorks"}:
                                ans = {
                                    "scopeDecision": "cross-work",
                                    "selectedWorks": [
                                        {"workId": "taosi-demo", "title": "Taosi Sound & Scale", "role": "origin", "reason": "起点"},
                                        {"workId": "zither-demo", "title": "Early Zither Notes", "role": "contrast", "reason": "对照"},
                                    ],
                                    "excludedWorks": [],
                                }
                            elif props == {"centralRelation", "proposals", "palette", "typography", "landscape", "exhibitBlueprints"}:
                                ans = {
                                    "centralRelation": "纯正文追踪两书界限操作，不强配多余图台。",
                                    "proposals": [
                                        {
                                            "id": "p-none",
                                            "title": "纯文本静读",
                                            "metaphor": "直呈两处原句与边界",
                                            "topology": "none",
                                            "palette": PALETTE_A,
                                            "typography": "poetic-spacious",
                                            "exhibitKinds": ["none"],
                                            "strength": "克制直接",
                                            "whyChosenOrRejected": "短幅跨书追踪无需冗余全景，予采纳。",
                                            "selected": True,
                                        },
                                        {
                                            "id": "p-const",
                                            "title": "跨书星图",
                                            "metaphor": "多点连线",
                                            "topology": "constellation",
                                            "palette": PALETTE_B,
                                            "typography": "editorial-serif",
                                            "exhibitKinds": ["concept_drift"],
                                            "strength": "全局可见",
                                            "whyChosenOrRejected": "两幕短追踪配星图过重，故淘汰。",
                                            "selected": False,
                                        },
                                    ],
                                    "palette": PALETTE_A,
                                    "typography": "poetic-spacious",
                                    "landscape": None,
                                    "exhibitBlueprints": [
                                        {"partIndex": 1, "kind": "none", "focus": "纯正文", "designPrompt": "", "layout": "quiet_prose"}
                                        # partIndex 2 intentionally omitted!
                                    ],
                                }
                            elif props == {"verdict", "note", "edits"}:
                                ans = {"verdict": "pass", "note": "跨书纯正文终审通过。", "edits": []}
                            else:
                                raise AssertionError(f"Unexpected concept ask schema: {props}")
                            if kwargs.get("validate"):
                                kwargs["validate"](ans)
                            return ans, {"ok": True, "tier": tier, "toolTrace": [], "assets": []}

                        with (
                            patch.object(runner, "ask_json", side_effect=mock_ask),
                            patch.object(runner, "explore_readonly", side_effect=mock_explore),
                            patch.object(vc, "build_exhibit", wraps=vc.build_exhibit) as spy_build,
                            patch.object(va, "capture_screenshots", side_effect=AssertionError("must short-circuit")),
                        ):
                            res = concepts.compose_concept(concept_name)
                        self.assertEqual(spy_build.call_count, 0)
                        return res

                    res_reframed = run_concept_case("尺度界限", "reframed")
                    res_no_shift = run_concept_case("表面同词", "no_shift")

                    # Both pass check_concept (honest no_shift is explicitly allowed!)
                    concepts.check_concept(res_reframed["content"], {"taosi-demo": fa, "zither-demo": fb})
                    concepts.check_concept(res_no_shift["content"], {"taosi-demo": fa, "zither-demo": fb})
                    self.assertIsNone(res_reframed["content"]["landscape"])
                    self.assertTrue(all(sh["exhibit"] is None for sh in res_reframed["content"]["shifts"]))
                    self.assertEqual(res_reframed["content"]["visualAudit"]["method"], "skipped")
                    self.assertEqual(res_reframed["content"]["visualAudit"]["verdict"], "pass")

                    # incoming_concepts_for_work includes reframed and EXCLUDES no_shift!
                    incoming = concepts.incoming_concepts_for_work("taosi-demo", fa)
                    self.assertEqual(len(incoming), 1)
                    entry = incoming[0]
                    self.assertEqual(entry["concept"], "尺度界限")
                    self.assertEqual(entry["part"], 2)
                    self.assertEqual(entry["sourceRef"], a_src)
                    self.assertEqual(entry["noteRef"], a_note)
                    self.assertEqual(entry["shiftOutcome"], "reframed")
                    self.assertEqual(entry["reopenedPremises"], ["同墓出土即同场演奏"])
                    self.assertIn("Early Zither Notes", entry["triggerDetail"])

                    # Objective hard check: sourceRef pointing to a note ref when work has source text MUST fail!
                    bad_mix = deepcopy(res_reframed["content"])
                    bad_mix["returnTrip"]["sourceRef"] = f"taosi-demo:{a_note}"
                    with self.assertRaisesRegex(ValueError, "sourceRef"):
                        concepts.check_concept(bad_mix, {"taosi-demo": fa, "zither-demo": fb})

                    # Objective hard check: foreground concept alias leak (C5 / CF1) MUST fail!
                    bad_leak = deepcopy(res_reframed["content"])
                    bad_leak["returnTo"] = "回到 C5 处核对原句。"
                    with self.assertRaisesRegex(ValueError, "占位符"):
                        concepts.check_concept(bad_leak, {"taosi-demo": fa, "zither-demo": fb})
                finally:
                    config.reset()

    def test_placeholder_leaks_and_real_archaeological_ids(self):
        # Must catch internal aliases, raw hashes, and unresolved templates
        self.assertEqual(vc.find_placeholder_leaks("请以 F2 为固定底图对照 R12 核查"), ["F2", "R12"])
        self.assertEqual(vc.find_placeholder_leaks("参见 sb2f74c83dbf9 与 n6204b89b2475"), ["sb2f74c83dbf9", "n6204b89b2475"])
        self.assertEqual(vc.find_placeholder_leaks("这里还有未替换的 {{gap_title}} 模板"), ["{{gap_title}}"])
        self.assertEqual(vc.find_placeholder_leaks("参考 C5 与 CF2 核对", include_concept_aliases=True), ["CF2", "C5"])

        # Must NEVER false-positive on real archaeological tomb/pit/radiocarbon IDs or safe hyphenated fixture ids
        safe_text = "陶寺 M3002、M3296 墓主足端器组与 H3001 扰坑陶片经 C14 测年校正，另对照 M13 与 H15 记录。"
        self.assertEqual(vc.find_placeholder_leaks(safe_text), [])
        self.assertEqual(vc.find_placeholder_leaks(safe_text, include_concept_aliases=True), [])
        self.assertEqual(vc.find_placeholder_leaks("依据 r-folio-01 与 f-plate-01 整理"), [])

        # Foreground scanner skips valid negative_space_plate {{g1}} gap markers while catching stray {{bad}}
        ns_ok = {
            "title": "标题",
            "parts": [
                {
                    "title": "第一节",
                    "exhibit": {
                        "kind": "negative_space_plate",
                        "title": "残句留白",
                        "instruction": "对照留白",
                        "epistemicNote": "保留原貌。",
                        "data": {
                            "lines": [{"id": "l1", "text": "首句有{{g1}}留白。", "gaps": [{"id": "g1", "placeholder": "缺字", "reveal": "补字"}]}],
                            "states": [{"id": "s0", "label": "原貌", "revealedGapIds": [], "caption": "原貌"}],
                        },
                        "sandbox": None,
                    },
                }
            ],
        }
        vc.check_foreground_placeholders(ns_ok)

        ns_bad = deepcopy(ns_ok)
        ns_bad["parts"][0]["exhibit"]["title"] = "以 F2 为固定底图"
        with self.assertRaisesRegex(ValueError, "F2"):
            vc.check_foreground_placeholders(ns_bad)

    def test_lightweight_exhibits_landscape_placement_soft_advisories_and_narrow_audit(self):
        refs = ["r1", "r2"]
        figs = ["f1"]

        # landscape placement & afterPart
        land = {
            "topology": "constellation",
            "title": "全篇关系",
            "subtitle": "导览",
            "centralTension": "尺度与位置之辩",
            "placement": "on_divergence",
            "afterPart": 2,
            "nodes": [
                {"id": "n1", "label": "甲", "sublabel": "一", "x": 20, "y": 30, "weight": 4, "tone": "origin", "targetPart": 1, "refs": ["r1"], "figure": "", "epistemicKind": "source"},
                {"id": "n2", "label": "乙", "sublabel": "二", "x": 80, "y": 70, "weight": 5, "tone": "tension", "targetPart": 2, "refs": ["r2"], "figure": "", "epistemicKind": "editor"},
            ],
            "edges": [{"from": "n1", "to": "n2", "label": "转折", "style": "tension"}],
            "tracks": [],
            "strata": [],
            "voidSpans": [],
            "sandbox": None,
        }
        vc.check_landscape(land, 3, refs, figs)
        bad_place = {**land, "placement": "floating_popup"}
        with self.assertRaises(ValueError):
            vc.check_landscape(bad_place, 3, refs, figs)
        bad_after = {**land, "afterPart": 9}
        with self.assertRaises(ValueError):
            vc.check_landscape(bad_after, 3, refs, figs)

        # Lightweight exhibits: quote_pair & plate_focus allow empty instruction + optional prompt
        qp = {
            "kind": "quote_pair",
            "title": "两处原句并读",
            "prompt": "留心同一词在左右两处分别指向什么对象。",
            "instruction": "",
            "epistemicNote": "左右引文均标出处。",
            "data": {
                "pairs": [
                    {
                        "id": "p1",
                        "focusWord": "大",
                        "contrast": "空间尺度与乐器尺度分开。",
                        "left": {"label": "厅堂句", "excerpt": "enlarged hall", "ref": "r1", "epistemicKind": "source"},
                        "right": {"label": "乐器句", "excerpt": "enlarged zither", "ref": "r2", "epistemicKind": "note"},
                    }
                ]
            },
            "sandbox": None,
        }
        pf = {
            "kind": "plate_focus",
            "title": "图 30 局部对读",
            "prompt": "先看墓主足端，再核对扰坑位置。",
            "instruction": "",
            "epistemicNote": "红框仅辅助定位，仍须对照原图注。",
            "data": {
                "figure": "f1",
                "caption": "陶寺 M3002 平面图",
                "callouts": [
                    {"id": "c1", "label": "足端双鼓", "detail": "原位位于墓主足端。", "ref": "r1", "epistemicKind": "source", "box": [0.1, 0.2, 0.3, 0.25]}
                ],
            },
            "sandbox": None,
        }
        vc.check_exhibit(qp, refs, figs)
        vc.check_exhibit(pf, refs, figs)
        vc.check_exhibit(None, refs, figs)

        # Preview HTML renders both lightweight kinds with responsive mobile media query
        h_qp = va.render_preview_html(qp, palette=PALETTE_A, kind="exhibit")
        h_pf = va.render_preview_html(pf, palette=PALETTE_A, kind="exhibit")
        self.assertIn("quote-pair-grid", h_qp)
        self.assertIn("@media (max-width:640px)", h_qp)
        self.assertIn("陶寺 M3002 平面图", h_pf)

        # Invalid plate_focus box out of bounds rejected
        bad_pf = deepcopy(pf)
        bad_pf["data"]["callouts"][0]["box"] = [0.8, 0.2, 0.4, 0.2]
        with self.assertRaises(ValueError):
            vc.check_exhibit(bad_pf, refs, figs)

        # Soft advisories: verbose instruction + backstage phrasing NEVER throw, only return advisories
        verbose_content = {
            "landscape": {**land, "placement": None},
            "parts": [
                {
                    "paragraphs": [{"text": "足端双鼓与石磬位于墓主足端，而陶鼓碎片则来自扰坑。"}],
                    "exhibit": {
                        **qp,
                        "instruction": "以原图为固定底图，在第三状态的侧栏并置展示所有状态切换细节并重复说明" + ("内容" * 40),
                        "epistemicNote": "详细说明边界" * 30,
                    },
                }
            ],
        }
        advs = vc.editorial_advisories(verbose_content)
        areas = {a["area"] for a in advs}
        self.assertIn("landscape", areas)
        self.assertIn("exhibit", areas)
        self.assertTrue(any("固定底图" in a["message"] or "第三状态" in a["message"] for a in advs))
        self.assertTrue(any("instruction 偏长" in a["message"] for a in advs))

        # Embedded craft check in visual_audit flags 100vh collapse and <12px / overflow-y advisories
        bad_sb_ex = {
            "kind": "custom_sandbox",
            "title": "沙盒",
            "instruction": "观察状态",
            "epistemicNote": "示意。",
            "data": {"states": [{"id": "s1", "label": "态一", "caption": "说明"}]},
            "sandbox": {
                "html": '<div style="height:100vh;overflow-y:auto;font-size:10px">x</div>',
                "css": "",
                "js": "",
                "bindings": {"refs": ["r1"], "figures": []},
                "states": [{"id": "s1", "label": "态一", "caption": "说明"}],
            },
        }
        geom = va._geometry_audit({"palette": PALETTE_A, "landscape": None}, [bad_sb_ex])
        self.assertEqual(geom["verdict"], "revise")
        self.assertIn("100vh", geom["checks"]["overlapClipping"])
        self.assertTrue(any("overflow-y" in a["message"] for a in geom["advisories"]))
        self.assertTrue(any("12px" in a["message"] for a in geom["advisories"]))

    def test_balanced_sample_lines_does_not_let_contradictions_dominate(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home = tmp / "home"
            palace = fake_home / "palace"
            readings = palace / "readings"
            readings.mkdir(parents=True, exist_ok=True)
            _create_archive(readings, "taosi-demo", "Taosi Sound & Scale", "A. Scholar", include_big_contradictions=True)

            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", readings),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
            ):
                config.configure(readings=str(readings))
                try:
                    wiki.compile_all()
                    book = c.Book("taosi-demo")
                    sample, _ = editorial._balanced_sample_lines(book, limit=8000)
                    self.assertIn("Core synthesis", sample)
                    self.assertIn("M3002", sample)
                    # Synthesis & primary source appear BEFORE contradictions in the sample
                    syn_pos = sample.find("Core synthesis")
                    contra_pos = sample.find("Table 15 lists")
                    self.assertGreaterEqual(syn_pos, 0)
                    if contra_pos >= 0:
                        self.assertLess(syn_pos, contra_pos)
                finally:
                    config.reset()

    def test_incoming_concepts_and_load_on_real_luchai_workspace(self):
        config.reset()
        fl = folio.build("luchai")
        incoming = concepts.incoming_concepts_for_work("luchai", fl)
        self.assertTrue(any(item["slug"] == "concept-7a7e13ca" for item in incoming))
        c_item = next(item for item in incoming if item["slug"] == "concept-7a7e13ca")
        self.assertEqual(c_item["sourceRef"], "sb2f74c83dbf9")
        self.assertEqual(c_item["noteRef"], "n6204b89b2475")
        self.assertIn("青苔", c_item["sourceExcerpt"])
        self.assertIn("边界", c_item["noteExcerpt"])

        loaded = c.load("luchai")
        parts_count = len((loaded.get("edition") or {}).get("content", {}).get("parts") or [])
        self.assertIsInstance(c_item["part"], int)
        self.assertGreaterEqual(c_item["part"], 1)
        if parts_count:
            self.assertLessEqual(c_item["part"], parts_count)
        self.assertIn("incomingConcepts", loaded)
        self.assertIn("advisories", loaded)
        self.assertTrue(any(item["slug"] == "concept-7a7e13ca" for item in loaded["incomingConcepts"]))


if __name__ == "__main__":
    main()
