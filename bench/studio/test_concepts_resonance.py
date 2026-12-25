"""Offline deterministic tests for Cross-Work Concept Travel and Resonance engines."""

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
    resonance,
    runner,
    visual_audit,
    wiki,
)
from engine.releases import write_json


PALETTE = {
    "paper": "#faf7f0",
    "paperAlt": "#f0ebe0",
    "ink": "#1f2a29",
    "inkMuted": "#5f6b67",
    "accent": "#9a3f2d",
    "counter": "#1b5e57",
    "voidTone": "#e4dfd3",
}


def _make_work(readings: Path, wid: str, title: str, creator: str, source_text: str, concept_term: str, concept_note: str):
    arch = readings / wid
    (arch / "sections").mkdir(parents=True, exist_ok=True)
    (arch / "source.md").write_text(source_text, encoding="utf-8")
    (arch / "sections" / "s01-main.md").write_text(
        f"# Section 1 — {title}\n"
        "- Status: read\n"
        "- Source span: PDF p. 1\n\n"
        "## Section précis\n"
        f"- {concept_note}\n\n"
        "## Concepts\n"
        f"- {concept_term}: {concept_note}; locator: PDF p. 1\n",
        encoding="utf-8",
    )
    write_json(
        arch / "checkpoint.json",
        {
            "schema_version": 2,
            "source": {
                "source_id": "sha256:" + ("1" if wid == "work-alpha" else "2") * 64,
                "fingerprint_strength": "weak",
                "title": title,
                "creators": [creator],
                "edition": "2025",
                "format": "markdown",
            },
            "reading_plan": {
                "purpose": "test",
                "scope": "whole",
                "section_order": [
                    {"section_id": "s01", "heading_path": title, "source_span": "PDF p. 1", "status": "read"}
                ],
            },
        },
    )


class ConceptsAndResonanceTests(TestCase):
    def test_slugify_deterministic_and_collision_free(self):
        s1 = concepts.slugify("边界")
        s2 = concepts.slugify("边框")
        self.assertNotEqual(s1, s2)
        self.assertEqual(s1, concepts.slugify("边界"))
        self.assertTrue(catalog.SAFE_ID.fullmatch(s1))
        self.assertEqual(concepts.slugify("Soundscape"), "soundscape")
        mixed = concepts.slugify("礼仪声景 (soundscape)")
        self.assertTrue(mixed.startswith("soundscape-"))
        self.assertTrue(catalog.SAFE_ID.fullmatch(mixed))

    def test_cross_work_concept_pipeline_validation_and_probes(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home = tmp / "home"
            palace = fake_home / "palace"
            readings = palace / "readings"
            readings.mkdir(parents=True, exist_ok=True)
            _make_work(
                readings,
                "work-alpha",
                "River Survey",
                "Author A",
                "<!-- pdf-page: 1 -->\nThe stone dike marked an irrigation boundary rather than a defensive wall.\n",
                "threshold",
                "irrigation threshold between fields and floodplains",
            )
            _make_work(
                readings,
                "work-beta",
                "Harbor Ledger",
                "Author B",
                "<!-- pdf-page: 1 -->\nCustoms registers turned the same stone dike term into a tariff boundary.\n",
                "threshold",
                "fiscal threshold separating taxed cargo from coastal craft",
            )
            _make_work(
                readings,
                "work-gamma",
                "Botanical Glossary",
                "Author C",
                "<!-- pdf-page: 1 -->\nAlpine mosses prefer shaded granite crevices.\n",
                "bryophyte",
                "moss taxonomy",
            )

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
                    fa = folio.build("work-alpha")
                    fb = folio.build("work-beta")
                    a_src = next(k for k, v in fa["references"].items() if v["kind"] == "source")
                    b_src = next(k for k, v in fb["references"].items() if v["kind"] == "source")

                    def extract_c_map(prompt_text):
                        mapping = {}
                        for line in prompt_text.splitlines():
                            if line.startswith("C") and " [" in line:
                                alias = line.split()[0]
                                wid = line.split("[", 1)[1].split("|", 1)[0].strip()
                                mapping.setdefault(wid, []).append(alias)
                        return mapping

                    mounts_seen = []

                    def mock_explore(prompt, schema, *, read_mounts, tier="deep", **kwargs):
                        mounts_seen.append(sorted(read_mounts.keys()))
                        cmap = extract_c_map(prompt)
                        c_a_src = next(
                            a for a in cmap["work-alpha"] if f"{a} [work-alpha | source" in prompt
                        )
                        c_b_src = next(
                            a for a in cmap["work-beta"] if f"{a} [work-beta | source" in prompt
                        )
                        ans = {
                            "title": "跨书追索「边界」：从水利分界到关税闸口",
                            "question": "同一词如何从水利设施边界转向财政征收边界？",
                            "opening": "两部研究看似共用边界之名，实则对应完全不同的空间与制度机制。",
                            "throughline": "通过先锚定《River Survey》的水利原境，再并置《Harbor Ledger》的税关制度，我们重读开篇堤坝原句时不再误读为城防。",
                            "returnTo": "带着港关账簿的制度视野回到堤坝首句，辨析功能与命名。",
                            "shifts": [
                                {
                                    "id": "sh-1",
                                    "workId": "work-alpha",
                                    "workTitle": "River Survey",
                                    "operation": "anchor",
                                    "heading": "堤坝作为水利分水边界",
                                    "detail": "原句明确把石堤限定在灌溉而非城防。",
                                    "refs": [c_a_src],
                                    "tension": "功能尚在农田灌溉之内",
                                    "quotation": {
                                        "ref": c_a_src,
                                        "excerpt": "The stone dike marked an irrigation boundary rather than a defensive wall.",
                                        "translation": "石堤标示灌溉边界而非防御城墙。",
                                    },
                                    "paragraphs": [{"text": "《River Survey》第1页将石堤明确界定为灌溉边界。", "refs": [c_a_src], "voice": "source"}],
                                    "boundaryNote": {"title": "田野边界", "text": "未提任何税卡或城防痕迹。", "refs": [c_a_src]},
                                },
                                {
                                    "id": "sh-2",
                                    "workId": "work-beta",
                                    "workTitle": "Harbor Ledger",
                                    "operation": "reframe",
                                    "heading": "账簿把同一语词改写为关税闸口",
                                    "detail": "港口清册借用石堤词汇划分征税与免税船只。",
                                    "refs": [c_b_src],
                                    "tension": "词汇迁移掩盖了机制转换",
                                    "quotation": {
                                        "ref": c_b_src,
                                        "excerpt": "Customs registers turned the same stone dike term into a tariff boundary.",
                                        "translation": "海关清册将同一石堤术语转为关税边界。",
                                    },
                                    "paragraphs": [{"text": "《Harbor Ledger》第1页显示清册改写了原词的适用对象。", "refs": [c_b_src], "voice": "source"}],
                                    "boundaryNote": {"title": "账簿边界", "text": "清册只记录税率，不证明两地曾有同一建筑工程。", "refs": [c_b_src]},
                                },
                            ],
                            "returnTrip": {
                                "workId": "work-alpha",
                                "workTitle": "River Survey",
                                "ref": c_a_src,
                                "excerpt": "The stone dike marked an irrigation boundary rather than a defensive wall.",
                                "beforeReading": "初读时只把石堤当作排除城防的局部说明。",
                                "afterReading": "对照港关账簿后，更看出水利边界词后来如何被财政登记制度征用，从而警惕反向把税务意味读回水利首句。",
                                "whyChanged": "跨书对比分开了物理工程语境与制度征用语境。",
                            },
                            "boundaries": [
                                {
                                    "label": "跨区同源不可推定",
                                    "gap": "两书未记录工程人员或档案的直接承继关系",
                                    "neededEvidence": "跨区域施工文书或编年对照",
                                    "refs": [c_a_src, c_b_src],
                                }
                            ],
                        }
                        if kwargs.get("validate"):
                            kwargs["validate"](ans)
                        return ans, {"ok": True, "tier": tier, "toolTrace": [{"tool": "read", "path": "works/work-alpha/source.md", "summary": "ok"}], "assets": []}

                    def mock_ask(prompt, schema, *, tier="deep", **kwargs):
                        props = set(schema.get("properties", {}).keys())
                        if props == {"scopeDecision", "selectedWorks", "excludedWorks"}:
                            ans = {
                                "scopeDecision": "cross-work",
                                "selectedWorks": [
                                    {"workId": "work-alpha", "title": "River Survey", "role": "origin", "reason": "建立水利原境"},
                                    {"workId": "work-beta", "title": "Harbor Ledger", "role": "contrast", "reason": "呈现制度改写"},
                                ],
                                "excludedWorks": [
                                    {"workId": "work-gamma", "title": "Botanical Glossary", "reason": "植物志仅谈苔藓生境，与边界议题无关"}
                                ],
                            }
                        elif props == {"centralRelation", "proposals", "palette", "typography", "landscape", "exhibitBlueprints"}:
                            import re
                            c_tokens = sorted(set(re.findall(r"\bC\d+\b", prompt)))
                            c1 = c_tokens[0]
                            c2 = c_tokens[min(1, len(c_tokens) - 1)]
                            ans = {
                                "centralRelation": "让读者亲眼看到边界一词在两部档案间的语义转轨与回读修正。",
                                "proposals": [
                                    {
                                        "id": "cp1",
                                        "title": "张力星图",
                                        "metaphor": "跨书双锚星图",
                                        "topology": "constellation",
                                        "palette": PALETTE,
                                        "typography": "editorial-serif",
                                        "exhibitKinds": ["concept_drift", "assemblage_swap"],
                                        "strength": "突出往返张力",
                                        "whyChosenOrRejected": "直接呈现从一书到另一书再回读的弧线。",
                                        "selected": True,
                                    },
                                    {
                                        "id": "cp2",
                                        "title": "留白板",
                                        "metaphor": "静默空白",
                                        "topology": "void_stage",
                                        "palette": {**PALETTE, "accent": "#773322"},
                                        "typography": "poetic-spacious",
                                        "exhibitKinds": ["negative_space_plate"],
                                        "strength": "留白充足",
                                        "whyChosenOrRejected": "不如星图能显出回读往返箭头。",
                                        "selected": False,
                                    },
                                ],
                                "palette": PALETTE,
                                "typography": "editorial-serif",
                                "landscape": {
                                    "topology": "constellation",
                                    "title": "边界概念穿行图",
                                    "subtitle": "从水利石堤到关税界线再回读",
                                    "centralTension": "术语不变而所指机制跨越两书（示意图）",
                                    "nodes": [
                                        {"id": "n1", "label": "水利原境", "sublabel": "River Survey", "x": 25, "y": 40, "weight": 5, "tone": "origin", "targetPart": 1, "refs": [c1], "figure": "", "epistemicKind": "source"},
                                        {"id": "n2", "label": "港关转义", "sublabel": "Harbor Ledger", "x": 75, "y": 55, "weight": 4, "tone": "tension", "targetPart": 2, "refs": [c2], "figure": "", "epistemicKind": "source"},
                                    ],
                                    "edges": [{"from": "n1", "to": "n2", "label": "制度转写", "style": "return"}],
                                    "topologySpecJson": "{}",
                                },
                                "exhibitBlueprints": [
                                    {"partIndex": 1, "kind": "concept_drift", "focus": "概念移动站", "designPrompt": "展示从锚定到重框的变化"},
                                    {"partIndex": 2, "kind": "concept_drift", "focus": "跨书语义对比", "designPrompt": "展示两书原句与张力"},
                                ],
                            }
                        elif props == {"kind", "title", "instruction", "epistemicNote", "payloadJson"}:
                            import re
                            c_tokens = sorted(set(re.findall(r"\bC\d+\b", prompt)))
                            c1 = c_tokens[0]
                            c2 = c_tokens[min(1, len(c_tokens) - 1)]
                            ans = {
                                "kind": "concept_drift",
                                "title": "边界演进停靠站",
                                "instruction": "依次点击各停靠站查看概念如何被改写",
                                "epistemicNote": "各站均标出对应作品出处，不将两地制度混为一谈。",
                                "payloadJson": json.dumps(
                                    {
                                        "concept": "边界",
                                        "stops": [
                                            {"id": "st1", "workId": "work-alpha", "workTitle": "River Survey", "operation": "anchor", "meaning": "灌溉堤坝界", "excerpt": "irrigation boundary", "ref": c1, "tension": "非城防", "epistemicKind": "source"},
                                            {"id": "st2", "workId": "work-beta", "workTitle": "Harbor Ledger", "operation": "reframe", "meaning": "港关征税界", "excerpt": "tariff boundary", "ref": c2, "tension": "制度征用", "epistemicKind": "source"},
                                        ],
                                    },
                                    ensure_ascii=False,
                                ),
                            }
                        elif props == {"verdict", "note", "edits"}:
                            if kwargs.get("name") == "跨书概念终审":
                                audit_prompts.append(prompt)
                            ans = {"verdict": "pass", "note": "跨书引文、声部与回读锚点均核验通过。", "edits": []}
                        elif props == {"summary", "before", "after", "changes", "stillHolds"}:
                            ans = {
                                "summary": "围绕读者新问重编跨书概念追踪。",
                                "before": "初版从灌溉石堤出发。",
                                "after": "修订版回应港关税制与原境的分化。",
                                "changes": [{"area": "returnTrip", "before": "仅限物理功能", "after": "对比财政征用", "why": "读者追问触发"}],
                                "stillHolds": ["石堤并非防御城墙的原文限定不变。"],
                            }
                        else:
                            raise AssertionError(f"Unexpected ask schema: {props}")
                        if kwargs.get("validate"):
                            kwargs["validate"](ans)
                        return ans, {"ok": True, "tier": tier, "toolTrace": [], "assets": []}

                    audit_prompts = []
                    with (
                        patch.object(runner, "ask_json", side_effect=mock_ask),
                        patch.object(runner, "explore_readonly", side_effect=mock_explore),
                        patch.object(visual_audit, "capture_screenshots", return_value=[]),
                    ):
                        res = concepts.produce_concept("边界")

                    self.assertEqual(len(audit_prompts), 1)
                    _, _, ev_tail = audit_prompts[0].partition("\n相关原文、笔记与图注\n")
                    self.assertIn(f"work-alpha:{a_src}", ev_tail)
                    self.assertIn(f"work-beta:{b_src}", ev_tail)
                    self.assertIn("The stone dike marked an irrigation boundary", ev_tail)
                    self.assertIn("tariff boundary", ev_tail)

                    ct = res["content"]
                    self.assertEqual(ct["slug"], concepts.slugify("边界"))
                    self.assertEqual(ct["selectionDossier"]["scopeDecision"], "cross-work")
                    self.assertEqual(ct["works"], ["work-alpha", "work-beta"])
                    self.assertEqual(ct["returnTrip"]["workId"], "work-alpha")
                    self.assertEqual(ct["returnTrip"]["ref"], f"work-alpha:{a_src}")
                    self.assertIn(f"work-beta:{b_src}", ct["shifts"][1]["refs"])
                    self.assertTrue(any("works/work-alpha/source.md" in m and "works/work-beta/source.md" in m for m in mounts_seen))
                    concepts.check_concept(ct, {"work-alpha": fa, "work-beta": fb})
                    self.assertEqual(len(concepts.list_concepts()), 1)

                    # Offline detached load_concept when archives are unmounted
                    with patch.object(folio, "build", side_effect=ValueError("unmounted")):
                        loaded = concepts.load_concept(ct["slug"])
                    self.assertEqual(set(loaded["books"].keys()), {"work-alpha", "work-beta"})
                    self.assertEqual(loaded["books"]["work-alpha"]["sourceStatus"], "detached-exemplar")
                    self.assertIn("runtime", loaded)

                    # Validation rejections on corrupted concept
                    bad_ret = deepcopy(ct)
                    bad_ret["returnTrip"]["excerpt"] = "fabricated text missing from work one"
                    with self.assertRaisesRegex(ValueError, "returnTrip.excerpt"):
                        concepts.check_concept(bad_ret, {"work-alpha": fa, "work-beta": fb})

                    bad_work = deepcopy(ct)
                    bad_work["returnTrip"]["workId"] = "work-beta"
                    with self.assertRaisesRegex(ValueError, "第一部作品"):
                        concepts.check_concept(bad_work, {"work-alpha": fa, "work-beta": fb})

                    # Re-authoring concept with whole=True + question -> personal branch with revisionDiff
                    with (
                        patch.object(runner, "ask_json", side_effect=mock_ask),
                        patch.object(runner, "explore_readonly", side_effect=mock_explore),
                        patch.object(visual_audit, "capture_screenshots", return_value=[]),
                    ):
                        branch = concepts.produce_concept("边界", question="如果只看税率记录是否会混淆？", token=res["id"], whole=True)
                    self.assertIn("revisionDiff", branch["content"])
                    self.assertNotEqual(branch["id"], res["id"])
                    self.assertEqual(concepts.open_concept(ct["slug"])["id"], res["id"])

                    # Concept probe_local
                    with (
                        patch.object(
                            runner,
                            "ask_json",
                            return_value=({"answer": "石堤一句未提税率。", "boundary": "仅限该页说明。", "refs": ["R1"], "needsDeep": False, "searchHints": []}, {"ok": True}),
                        ),
                    ):
                        pr = editorial.probe_local(
                            "concept",
                            ct["slug"],
                            question="石堤这句提到税关吗？",
                            edition=res["id"],
                            part=1,
                            ref=f"work-alpha:{a_src}",
                        )
                    self.assertEqual(pr["scope"], "concept")
                    self.assertEqual(len(concepts.load_concept(ct["slug"])["probes"]), 1)
                finally:
                    config.reset()

    def test_resonance_zero_llm_scan_and_deep_check(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home = tmp / "home"
            palace = fake_home / "palace"
            readings = palace / "readings"
            readings.mkdir(parents=True, exist_ok=True)
            _make_work(
                readings,
                "work-one",
                "Canal Records",
                "Author 1",
                "<!-- pdf-page: 1 -->\nGatekeepers logged sluice openings along the stone canal.\n",
                "sluice-control",
                "managing seasonal water release via stone gates",
            )
            _make_work(
                readings,
                "work-two",
                "Mill Accounts",
                "Author 2",
                "<!-- pdf-page: 1 -->\nMillers contested sluice control rules during dry harvests.\n",
                "sluice-control",
                "disputes over seasonal water allocation at mill gates",
            )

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
                    # Compile with zero LLM calls allowed!
                    with (
                        patch.object(runner, "ask_json", side_effect=AssertionError("no LLM during compile")),
                        patch.object(runner, "explore_readonly", side_effect=AssertionError("no LLM during compile")),
                    ):
                        c.compile_all()

                    res_file = palace / "resonance.json"
                    self.assertTrue(res_file.is_file())
                    loaded = resonance.load_resonance(home=fake_home)
                    self.assertEqual(loaded["status"], "local-signal")
                    self.assertGreaterEqual(len(loaded["candidates"]), 1)
                    self.assertEqual(loaded["candidates"][0]["status"], "local-signal")

                    # Deep resonance verification (invite)
                    f2 = folio.build("work-two")
                    f1 = folio.build("work-one")
                    src2 = next(k for k, v in f2["references"].items() if v["kind"] == "source")
                    src1 = next(k for k, v in f1["references"].items() if v["kind"] == "source")

                    def mock_res_explore(prompt, schema, *, read_mounts, **kwargs):
                        n1 = next(ln.split()[0] for ln in prompt.splitlines() if ln.startswith("N") and "[source" in ln)
                        t1 = next(ln.split()[0] for ln in prompt.splitlines() if ln.startswith("T") and "[source" in ln)
                        ans = {
                            "decision": "invite",
                            "title": "磨坊争水记录挑战闸口单向管理说",
                            "summary": "两份文献均涉石闸，但磨坊账簿揭露了闸门开启权的分配冲突。",
                            "reason": "重看《Canal Records》时需纳入磨坊争议所显示的季节权属摩擦。",
                            "targetPart": 1,
                            "newRefs": [n1],
                            "targetRefs": [t1],
                            "boundary": "仅证明两地存在相似水闸冲突机制，不可推论两地为同一水系。",
                            "evidenceQuotes": [
                                {"ref": n1, "excerpt": "Millers contested sluice control rules during dry harvests."},
                                {"ref": t1, "excerpt": "Gatekeepers logged sluice openings along the stone canal."},
                            ],
                        }
                        kwargs["validate"](ans)
                        return ans, {"ok": True, "toolTrace": [{"tool": "read", "path": "works/work-two/source.md", "summary": "ok"}]}

                    def mock_res_audit(prompt, schema, **kwargs):
                        ans = {"verdict": "pass", "note": "引文与边界均核实有效。"}
                        kwargs["validate"](ans)
                        return ans, {"ok": True}

                    with (
                        patch.object(runner, "explore_readonly", side_effect=mock_res_explore),
                        patch.object(runner, "ask_json", side_effect=mock_res_audit),
                    ):
                        checked = resonance.deep_resonance_check("work-two", "work-one", home=fake_home)

                    self.assertEqual(len(checked["verifiedInvitations"]), 1)
                    inv = checked["verifiedInvitations"][0]
                    self.assertEqual(inv["status"], "verified-invitation")
                    self.assertIn(f"work-two:{src2}", inv["newRefs"])
                    self.assertIn(f"work-one:{src1}", inv["targetRefs"])
                    self.assertTrue((palace / "resonance_verified.json").is_file())

                    # Re-check with dismiss audit removes superficial invitation
                    with (
                        patch.object(runner, "explore_readonly", side_effect=mock_res_explore),
                        patch.object(
                            runner,
                            "ask_json",
                            side_effect=lambda p, s, **kw: ({"verdict": "dismiss", "note": "仅词面相同，驳回邀请。"}, {"ok": True}),
                        ),
                    ):
                        dismissed = resonance.deep_resonance_check("work-two", "work-one", home=fake_home)
                    self.assertEqual(dismissed["verifiedInvitations"], [])
                    self.assertEqual(dismissed["checkedPairs"][0]["decision"], "dismiss")
                finally:
                    config.reset()

    def test_single_work_deep_concept_scope(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home = tmp / "home"
            palace = fake_home / "palace"
            readings = palace / "readings"
            readings.mkdir(parents=True, exist_ok=True)
            _make_work(
                readings,
                "solo-work",
                "Stone Inscriptions",
                "Solo Author",
                "<!-- pdf-page: 1 -->\nEarly stelae omit donor titles while later faces add civic offices.\n",
                "omission",
                "deliberate omission of titles on early faces",
            )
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
                    fs = folio.build("solo-work")
                    src_id = next(k for k, v in fs["references"].items() if v["kind"] == "source")

                    def mock_explore(prompt, schema, *, read_mounts, **kwargs):
                        c_src = next(ln.split()[0] for ln in prompt.splitlines() if ln.startswith("C") and "[solo-work | source" in ln)
                        ans = {
                            "title": "单部深挖「缺省」：早期碑面为何隐去头衔",
                            "question": "同一碑刻内部，头衔缺席与补入如何改变读法？",
                            "opening": "全馆仅一书真正围绕头衔缺席展开。",
                            "throughline": "单书深挖显示早期刻石省略头衔而后期加刻官职。",
                            "returnTo": "回到首行刻文重新理解早期省略的克制。",
                            "shifts": [
                                {
                                    "id": "s1",
                                    "workId": "solo-work",
                                    "workTitle": "Stone Inscriptions",
                                    "operation": "anchor",
                                    "heading": "早面省略头衔",
                                    "detail": "原句记早期碑面不书头衔。",
                                    "refs": [c_src],
                                    "tension": "省略非遗漏",
                                    "quotation": {"ref": c_src, "excerpt": "Early stelae omit donor titles while later faces add civic offices.", "translation": ""},
                                    "paragraphs": [{"text": "原文指出早期碑面不列捐造者头衔。", "refs": [c_src], "voice": "source"}],
                                    "boundaryNote": {"title": "原碑边界", "text": "未提捐造者是否另有私印。", "refs": [c_src]},
                                },
                                {
                                    "id": "s2",
                                    "workId": "solo-work",
                                    "workTitle": "Stone Inscriptions",
                                    "operation": "return_reread",
                                    "heading": "后刻加注反照早面",
                                    "detail": "后世加刻官职显出早面省略之选择。",
                                    "refs": [c_src],
                                    "tension": "历时叠加",
                                    "quotation": {"ref": c_src, "excerpt": "later faces add civic offices.", "translation": ""},
                                    "paragraphs": [{"text": "两期对照揭示头衔系统后出。", "refs": [c_src], "voice": "editor"}],
                                    "boundaryNote": {"title": "加刻边界", "text": "未记加刻间隔年数。", "refs": [c_src]},
                                },
                            ],
                            "returnTrip": {
                                "workId": "solo-work",
                                "workTitle": "Stone Inscriptions",
                                "ref": c_src,
                                "excerpt": "Early stelae omit donor titles",
                                "beforeReading": "初看只是描述事实。",
                                "afterReading": "对照后期加刻后，看出早期省略是一种制度差异。",
                                "whyChanged": "识别出两期在官职显隐上的对比。",
                            },
                            "boundaries": [],
                        }
                        kwargs["validate"](ans)
                        return ans, {"ok": True, "toolTrace": [], "assets": []}

                    def mock_ask(prompt, schema, **kwargs):
                        props = set(schema.get("properties", {}).keys())
                        if props == {"scopeDecision", "selectedWorks", "excludedWorks"}:
                            ans = {
                                "scopeDecision": "deep-single",
                                "selectedWorks": [{"workId": "solo-work", "title": "Stone Inscriptions", "role": "solo", "reason": "单书深挖"}],
                                "excludedWorks": [],
                            }
                        elif props == {"centralRelation", "proposals", "palette", "typography", "landscape", "exhibitBlueprints"}:
                            import re
                            c1 = sorted(set(re.findall(r"\bC\d+\b", prompt)))[0]
                            ans = {
                                "centralRelation": "呈现早晚两期在头衔显隐上的差异。",
                                "proposals": [
                                    {"id": "p1", "title": "留白", "metaphor": "碑面留空", "topology": "void_stage", "palette": PALETTE, "typography": "archival-plate", "exhibitKinds": ["negative_space_plate"], "strength": "凸显省略", "whyChosenOrRejected": "紧扣省略主题", "selected": True},
                                    {"id": "p2", "title": "星图", "metaphor": "关系网", "topology": "constellation", "palette": {**PALETTE, "accent": "#446688"}, "typography": "editorial-serif", "exhibitKinds": ["concept_drift"], "strength": "均衡", "whyChosenOrRejected": "不如留白舞台切题", "selected": False},
                                ],
                                "palette": PALETTE,
                                "typography": "archival-plate",
                                "landscape": {
                                    "topology": "void_stage",
                                    "title": "省略与加刻",
                                    "subtitle": "碑面留白",
                                    "centralTension": "早面缺头衔（示意）",
                                    "nodes": [{"id": "n1", "label": "早面", "sublabel": "无头衔", "x": 30, "y": 40, "weight": 4, "tone": "boundary", "targetPart": 1, "refs": [c1], "figure": "", "epistemicKind": "source"}],
                                    "edges": [],
                                    "topologySpecJson": json.dumps({"voidSpans": [{"id": "v1", "label": "头衔缺席区", "gapText": "早期未书官职", "boundaryNote": "不可补填", "x": 35, "y": 30, "w": 30, "h": 30, "targetPart": 1, "refs": [c1], "epistemicKind": "source"}]}, ensure_ascii=False),
                                },
                                "exhibitBlueprints": [
                                    {"partIndex": 1, "kind": "concept_drift", "focus": "首期锚定", "designPrompt": "展示早面"},
                                    {"partIndex": 2, "kind": "concept_drift", "focus": "回读", "designPrompt": "展示回读"},
                                ],
                            }
                        elif props == {"kind", "title", "instruction", "epistemicNote", "payloadJson"}:
                            import re
                            c1 = sorted(set(re.findall(r"\bC\d+\b", prompt)))[0]
                            ans = {
                                "kind": "concept_drift",
                                "title": "概念漂移",
                                "instruction": "切换查看",
                                "epistemicNote": "仅限本碑",
                                "payloadJson": json.dumps({"concept": "缺省", "stops": [{"id": "a", "workId": "solo-work", "workTitle": "Stone Inscriptions", "operation": "anchor", "meaning": "早面省略", "excerpt": "omit donor titles", "ref": c1, "tension": "非遗漏", "epistemicKind": "source"}, {"id": "b", "workId": "solo-work", "workTitle": "Stone Inscriptions", "operation": "return_reread", "meaning": "加刻反照", "excerpt": "add civic offices", "ref": c1, "tension": "对照", "epistemicKind": "editor"}]}, ensure_ascii=False),
                            }
                        elif props == {"verdict", "note", "edits"}:
                            ans = {"verdict": "pass", "note": "核查通过", "edits": []}
                        else:
                            raise AssertionError(props)
                        kwargs["validate"](ans)
                        return ans, {"ok": True, "toolTrace": [], "assets": []}

                    with (
                        patch.object(runner, "ask_json", side_effect=mock_ask),
                        patch.object(runner, "explore_readonly", side_effect=mock_explore),
                        patch.object(visual_audit, "capture_screenshots", return_value=[]),
                    ):
                        solo = concepts.produce_concept("缺省")
                    self.assertEqual(solo["content"]["selectionDossier"]["scopeDecision"], "deep-single")
                    self.assertEqual(solo["content"]["returnTrip"]["ref"], f"solo-work:{src_id}")
                    concepts.check_concept(solo["content"], {"solo-work": fs})

                    # Test concepts.start + status + composition.status job lookup
                    import threading
                    lock = threading.Lock()
                    with (
                        patch.object(runner, "ask_json", side_effect=mock_ask),
                        patch.object(runner, "explore_readonly", side_effect=mock_explore),
                        patch.object(visual_audit, "capture_screenshots", return_value=[]),
                    ):
                        job = concepts.start({"concept": "缺省"}, lock)
                        # Wait briefly for background thread completion
                        for _ in range(100):
                            st = c.status(job["job"])
                            if st["state"] != "running":
                                break
                            import time
                            time.sleep(0.02)
                        self.assertEqual(c.status(job["job"])["state"], "ready")
                finally:
                    config.reset()

    def test_cross_work_figure_sampling_and_stop_word_filtering(self):
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            fake_home = tmp / "home"
            palace = fake_home / "palace"
            readings = palace / "readings"
            readings.mkdir(parents=True, exist_ok=True)
            _make_work(
                readings,
                "work-one",
                "Catalog One",
                "Author One",
                "<!-- pdf-page: 1 -->\n这是一个重要研究问题，一次测绘显示刻度标尺。\n",
                "标尺",
                "一个概念在一次测绘中界定刻度标尺",
            )
            _make_work(
                readings,
                "work-two",
                "Catalog Two",
                "Author Two",
                "<!-- pdf-page: 1 -->\n另一种研究方法记录了刻度标尺的转移。\n",
                "标尺",
                "一种制度在一次勘察里重划刻度标尺",
            )
            config.reset()
            with (
                patch.object(catalog, "HOME", fake_home),
                patch.object(wiki, "PALACE_ROOT", palace),
                patch.object(wiki, "WORKS_DIR", palace / "works"),
                patch.object(wiki, "READINGS_DIR", readings),
                patch.object(wiki, "CORPUS_PATH", palace / "corpus.json"),
                patch.object(c, "CACHE", tmp / "cache" / "studio"),
            ):
                config.configure(readings=str(readings))
                try:
                    wiki.compile_all()
                    f1 = folio.build("work-one")
                    f2 = folio.build("work-two")
                    f1["figures"] = {
                        f"fig-{i}": {"locator": f"PDF p. {i}", "text": f"work-one figure plate {i}", "url": "", "workUrl": ""}
                        for i in range(1, 51)
                    }
                    f2["figures"] = {
                        f"fig-{i}": {"locator": f"PDF p. {i}", "text": f"work-two figure plate {i}", "url": "", "workUrl": ""}
                        for i in range(1, 5)
                    }
                    c_to_canon, _, cf_to_canon, _, material = concepts._prepare_cross_material(
                        {"work-one": f1, "work-two": f2}, "标尺", ""
                    )
                    self.assertTrue(c_to_canon)
                    cf_lines = [ln for ln in material.splitlines() if ln.startswith("CF")]
                    self.assertTrue(any("[work-one |" in ln for ln in cf_lines))
                    self.assertTrue(any("[work-two |" in ln for ln in cf_lines))
                    self.assertTrue(any(v.startswith("work-two:") for v in cf_to_canon.values()))

                    res = resonance.scan_local_resonance(home=fake_home)
                    self.assertEqual(res["status"], "local-signal")
                    self.assertTrue(res["candidates"])
                    shared = set(res["candidates"][0]["sharedTerms"])
                    self.assertIn("标尺", shared)
                    for generic in ("一个", "一次", "一种", "重要", "研究", "作者", "问题"):
                        self.assertNotIn(generic, shared)
                finally:
                    config.reset()


if __name__ == "__main__":
    main()
