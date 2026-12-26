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
                     "这可能是瑟谱。", "```\n这一发现至关重要——\n```", "> 引文里的至关重要不算。"):
            with self.subTest(text=text):
                self.assertEqual(rules(text), [])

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
        saved = Path(kernel.save(bad, "gate", waiver="引用的是原作者的话")["saved"])
        self.assertEqual(kernel.catalog.read_json(saved / "unslop.json")["waiver"], "引用的是原作者的话")
        clean = Path(kernel.save("简长 9.9 厘米。\n".encode(), "gate")["saved"])
        self.assertTrue(kernel.catalog.read_json(clean / "unslop.json")["ok"])


if __name__ == "__main__":
    main()
