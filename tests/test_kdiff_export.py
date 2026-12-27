from pathlib import Path
import sys
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import kdiff, kernel, kexport

TITLES = {"s0123456789": "张克宾《卦位图》", "s9876543210": "谭惟《乐音体系》"}
BASE = """方建军把简三录作商角、商羽、羽角、穆。前两简已有八组，穆因此是第十二组。〔s0123456789:p4〕

上表后两行据其表11、12的百分比反推：56个稀数，其中四九32个（Bréard and Cook 2020，原文表11）。

曾侯乙编钟测音范围是64.8至2329.1赫兹（Zeng and Zhai 2024，原文）。〔编者〕从64.8赫兹起算，连续七次翻倍达到8294.4赫兹。

张克宾指出乾坤另用月朝月夕。〔s0123456789:p6〕
"""


class DiffTest(TestCase):
    def setUp(self):
        p = mock.patch.object(kernel, "work_titles", return_value=TITLES)
        p.start()
        self.addCleanup(p.stop)

    def kinds(self, new, **kw):
        return {(r["kind"], r["line"]) for r in kdiff.diff(BASE, new, **kw)["risks"]}

    def test_identical_text_has_no_high_risk(self):
        res = kdiff.diff(BASE, BASE)
        self.assertEqual([r for r in res["risks"] if r["level"] == "high"], [])

    def test_summary_does_not_borrow_source_words_from_similar_detail(self):
        lead = "甲架位于第 12 格，乙架位于第 16 格，间隔是 4 格。〔log:s1〕"
        text = lead + "\n\n## 详读\n\n" + lead.replace("间隔", "换算后的间隔")
        same = kdiff.diff(text, text)
        self.assertEqual(same["pairs"][0]["oldLines"], [1])
        self.assertFalse(same["risks"])
        changed = kdiff.diff(text, text.replace("换算后的", "测得的"))
        self.assertIn("source-word-lost", changed["summary"]["risks"])
        old = lead.replace("间隔", "换算后的间隔") + "\n\n" + lead
        edited = kdiff.diff(old, old.replace("换算后的", "换算后的两架"))
        self.assertEqual(edited["pairs"][1]["oldLines"], [3])

    def test_unchanged_attribution_still_prompts_review_but_is_not_new_drift(self):
        old = "谭惟的测音记录见前表。〔s0123456789:p4〕"
        res = kdiff.diff(old, old, retired=["前表"])
        self.assertEqual({r["kind"]: r["level"] for r in res["risks"]},
                         {"name-vs-cite": "check", "retired": "high"})
        new = kdiff.diff(old.replace("谭惟", "张克宾"), old)
        self.assertIn(("name-vs-cite", "high"), [(r["kind"], r["level"]) for r in new["risks"]])

    def test_the_three_drifts_found_in_review_are_listed(self):
        new = """方建军把简三录作商角、商羽、羽角、穆。如果不跨简并组，穆会被提前一组，穆才是第十二组。〔s0123456789:p4〕

他们收得56个稀数，其中四九32个（Bréard and Cook 2020，原文表11）。

曾侯乙编钟测音范围是64.8至2329.1赫兹。从64.8赫兹起算，连续七次翻倍达到8294.4赫兹（Zeng and Zhai 2024，原文）。

王家嘴的瑟可以检验双栏提示谱。〔s0123456789:p6〕
"""
        got = self.kinds(new, retired=["双栏"])
        self.assertIn(("causal-added", 1), got)
        self.assertIn(("source-word-lost", 3), got)
        self.assertIn(("cite-pairing", 5), got)
        self.assertIn(("retired", 7), got)

    def test_named_scholar_who_is_not_the_cited_author_is_flagged(self):
        new = BASE.replace("张克宾指出", "谭惟指出")
        self.assertIn(("name-vs-cite", 7), self.kinds(new))

    def test_paragraph_map_pairs_paragraphs_and_is_not_read_as_prose(self):
        new = ("开头一段换了说法，数字是56个，其中四九32个（Bréard and Cook 2020，原文表11）。\n\n"
               "## 段落对应\n\n- 开头一段换了说法 → 底本.md:3\n")
        res = kdiff.diff(BASE, new)
        self.assertEqual(res["summary"]["mappedParagraphs"], 1)
        self.assertEqual(res["pairs"][0]["oldLines"], [3], "the writer's map decides the pairing")
        self.assertFalse([r for r in res["risks"] if r["kind"] == "number-new"], "map line numbers are not numbers")
        self.assertIn(("source-word-lost", 1), {(r["kind"], r["line"]) for r in res["risks"]})

    def test_fraction_parts_count_as_known_numbers(self):
        res = kdiff.diff("比例是27/311。\n", "分母是311，分子是27。\n")
        self.assertEqual([r for r in res["risks"] if r["kind"] == "number-new"], [])


class ExportTest(TestCase):
    def test_merged_note_keeps_the_sentence_ending_inside_quotes(self):
        md = "水涨了。〔s0123456789:p1〕他写道，“白线已经没入水里。”〔s0123456789:p1〕"
        _, notes = kexport.export(md, titles=TITLES)
        self.assertEqual([o["sentence"] for o in notes["notes"][0]["occurrences"]],
                         ["水涨了。", "他写道，“白线已经没入水里。”"])

    def test_notes_run_in_order_and_keep_every_occurrence(self):
        md = ("甲〔s0123456789:p1〕。乙〔s0123456789:p1〕。丙（West 1994，原文第162页）。丁〔s9876543210:p2；s9876543210:p3〕。\n\n"
              "```text\n〔s0123456789:p9〕\n```\n\n## 外部文献\n\n- West 1994.\n")
        reading, notes = kexport.export(md, titles=TITLES)
        self.assertEqual([n["n"] for n in notes["notes"]], [1, 2, 3])
        self.assertIn("甲。乙[^1]。丙[^2]。丁[^3]。", reading)
        self.assertEqual(len(notes["notes"][0]["occurrences"]), 2, "merged notes still record both sentences")
        self.assertEqual(notes["notes"][0]["occurrences"][0]["sentence"], "甲")
        self.assertIn("[^1]: 张克宾《卦位图》，第1页。", reading)
        self.assertIn("[^3]: 谭惟《乐音体系》，第2、3页。", reading)
        self.assertIn("〔s0123456789:p9〕", reading, "fenced blocks are left as they are")
        self.assertLess(reading.index("## 注释"), reading.index("## 外部文献"))
        self.assertEqual(notes["leftover"], [])


if __name__ == "__main__":
    main()
