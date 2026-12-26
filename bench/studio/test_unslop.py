"""The unslop gate: mechanical AI-writing tells block k-save unless a reason is given."""
from pathlib import Path
import shutil
import sys
import tempfile
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine import kernel, unslop  # noqa: E402


def rules(text, level="errors"):
    return [e["rule"] for e in unslop.check(text)[level]]


class UnslopCheckTest(TestCase):
    def test_errors(self):
        cases = {
            "这一发现至关重要。": "U7", "This is a crucial step.": "U7", "它扮演着关键角色。": "U8",
            "这是转折——也是起点。": "U13", "It works — mostly.": "U13", "完成了 ✅": "U18",
            "希望这对你有帮助。": "U20", "好问题。答案如下。": "U22", "值得注意的是，简长 9.9 厘米。": "U23",
            "这是我们的抓手。": "U26", "We leverage the index.": "U31", "学界认为这是乐谱。": "U5",
            "这可能或许是瑟谱。": "U24",
        }
        for text, rule in cases.items():
            with self.subTest(text=text):
                self.assertIn(rule, rules(text))

    def test_allowed_writing_passes(self):
        for text in ("宫—角是小六度。", "见第 3–5 页，弦数 18–26。", "学界认为这是乐谱〔s9b4d654660:p3〕。",
                     "这可能是瑟谱。", "```\n这一发现至关重要——\n```",
                     # Neon round-1 false positives
                     "见第 3 – 5 页。", "公元前 555 — 前 552 年间。", "参见《易学——一种解释》。", "其数为 8 × 8 - 8 = 56。",
                     "贝多芬第九交响曲与山水画卷。", "Hal Foster cites the Old Testament.", "In May 2001, Robert May noted this.",
                     "张朋的研究表明，该分组并非公认。", "刘彬举出两种可能，李尚信认为实占记录也可能偏斜。",
                     "这一推算不可能成立，简文也未必支持。", "| 项目 | - |\n|---|---|",
                     "原文说“这一发现至关重要，影响深远”〔s9b4d654660:p3〕。", "〔清〕王念孙校。"):
            with self.subTest(text=text):
                self.assertEqual(rules(text), [])

    def test_neon_round1_misses_and_bypasses_are_caught(self):
        for text in ("值得一提的是，这篇文献深刻揭示了战国礼乐的深层次逻辑，生动诠释了古人的智慧。",
                     "该发现构筑了东西方对话的桥梁，为学科发展注入了新的活力。",
                     "不少学者指出，这种制度一脉相承。",
                     "『这一发现至关重要』", "这一发现“至关重要”。", "〔编者〕“这一发现至关重要。”",
                     "> 这一发现至关重要。", "〔这一发现至关重要〕",
                     "简长9.9厘米〔sd7f5ff0f05:p6〕。学界普遍认为这是古代乐谱。",
                     "这可能是瑟谱，\n也或许是琴谱。"):
            with self.subTest(text=text):
                self.assertTrue(rules(text), "should be an error")
        self.assertIn("U9", rules("这并非简单的算术记录，而是宇宙观；与其说是乐谱，不如说是宣言。", "warnings"))
        self.assertIn("U16", rules("- **结论**：结论是这样。", "warnings"))

    def test_neon_round2_cases(self):
        blocked = {
            "| 备忘\n这一发现至关重要。": "U7", "| 结论 | 这一发现至关重要 |": "U7",
            "It works -- mostly.": "U13", "It works - mostly.": "U13", "共有 3 — 这是前所未见的。": "U13",
            "《这一发现至关重要，希望这对你有帮助》。": "U20", "现有的研究表明，这是古代乐谱。": "U5",
            "越来越多的研究表明，这是古代乐谱。": "U5", "这是转折──也是起点。": "U13",
            "学界普遍认为这是古代乐谱〔注:无〕。": "U5", "这一过程向纵深发展。": "U7",
            "从宏大的宇宙到细微的墨点，无不闪烁着思想光芒。": "U7",
        }
        for text, rule in blocked.items():
            with self.subTest(text=text):
                self.assertIn(rule, rules(text))
        for text in ("原文说：“这一发现至关重要，影响深远。”〔sd7f5ff0f05:p6〕",
                     "原文说“前句。这一发现至关重要”〔sd7f5ff0f05:p6〕。",
                     "李尚信指出：“这一发现至关重要，影响深远”（李尚信 2021，第 5 页）。",
                     "# 音律可能来源\n这一推算未必成立。", "测音均在 ♭B 与 ♯F。", "计算 f2 - f1。",
                     "李学勤也谨慎地保留了另一种可能，即若调整排列，上卦或许同样遵循《初经》。",
                     "“向”读作“飨”，可能指食尸夺勇，也可能指全尸献祭。"):
            with self.subTest(text=text):
                self.assertEqual(rules(text), [])

    def test_neon_round3_cases(self):
        for text in ("1990年—2000年间。", "公元前 555—公元前 552 年。", "1990—至今。", "见 A–1 号简。",
                     "| 项目 | — |", "| 项目 | – |",
                     "李尚信指出：“这一发现至关重要，影响深远。”（李尚信 2021，第 5 页）后人沿用。"):
            with self.subTest(text=text):
                self.assertEqual(rules(text), [])
        for text, rule in {"共 3 -- 4 种。": "U13", "这是转折 — 也是起点。": "U13",
                           "原文载“甲。”〔谭惟 第3页〕学界认为这是乐谱。": "U5"}.items():
            with self.subTest(text=text):
                self.assertIn(rule, rules(text))
        long = "（这一发现至关重要，" + "甲" * 40 + "，第 5 页）"
        self.assertIn("U7", rules(long), "a long parenthesis is not a citation")

    def test_reading_copy_citations_stay_with_their_sentence(self):
        text = "简长9.9厘米。〔贾连翔 第6页〕下一句没有出处。"
        sents = unslop._sentences(text)
        self.assertEqual(sents[0], "简长9.9厘米。〔贾连翔 第6页〕")

    def test_warnings(self):
        self.assertIn("U9", rules("这不是数学，而是归类。", "warnings"))
        self.assertIn("U16", rules("**结论：**结论是这样。", "warnings"))
        self.assertIn("U5", rules("学界认为这是乐谱〔s9b4d654660:p3〕。", "warnings"))


class SaveGateTest(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        p = mock.patch.object(kernel, "SAVES", self.tmp / "saves")
        p.start()
        self.addCleanup(p.stop)

    def test_save_refuses_slop_and_records_a_waiver(self):
        bad = "这一发现至关重要。\n".encode()
        with self.assertRaises(ValueError) as ctx:
            kernel.save(bad, "gate")
        self.assertIn("unslop", str(ctx.exception))
        for empty in ("   ", "\u3000", ".", "\u200b", "ok"):
            with self.subTest(waiver=empty), self.assertRaises(ValueError):
                kernel.save(bad, "gate", waiver=empty)
        first = kernel.save(bad, "gate", waiver="书名里的原词")
        self.assertEqual((first["unslopOk"], first["waiver"]), (False, "书名里的原词"))
        second = kernel.save(bad, "gate", waiver="另一个正式理由")
        self.assertTrue(second["created"], "a new reason is a new archive, never silently dropped")
        saved = Path(first["saved"])
        self.assertEqual(kernel.catalog.read_json(saved / "unslop.json")["waiver"], "书名里的原词")
        clean = kernel.save("简长 9.9 厘米。\n".encode(), "gate", before="简长足足有 9.9 厘米——非常短！\n".encode())
        self.assertEqual((clean["unslopOk"], clean["waiver"]), (True, None))
        self.assertTrue((Path(clean["saved"]) / "before.md").is_file())
        with mock.patch.object(unslop, "GATE_VERSION", "u-next"):
            self.assertTrue(kernel.check_saved(clean["saved"])["gateChanged"])


if __name__ == "__main__":
    main()
