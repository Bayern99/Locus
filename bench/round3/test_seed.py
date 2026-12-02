"""Exercise the local candidate handoff on developed material only."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine import inquiries, inquiry_seed as tool
from engine.catalog import read_json

PAPER = "music-political-authority-early-china-japan"
BOOK = "social-memory-state-formation"


class SeedTest(unittest.TestCase):
    def test_two_readings_of_the_same_record(self):
        packet = tool.prepare("check", topic="taosi-setting", pages=[PAPER+":110", BOOK+":138"])
        self.assertTrue({109, 110, 111} <= {u["page"] for u in packet["units"] if u["book"] == PAPER})
        uses = {(u["topic"], u["id"]) for u in packet["priorUses"]}
        self.assertTrue({("taosi","foot"), ("taosi-setting","feet")} <= uses)
        self.assertTrue(any(s["doc"] == "argument-map.md" for s in packet["notes"]))

    def test_single_work_and_out_of_scope(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(inquiries, "ROOT", Path(tmp)):
            root = Path(tmp)/"one-work"
            root.mkdir()
            draft = root / "draft.json"
            draft.write_text("已经有人在编辑的草稿")
            work = tool.seed("one-work", book=PAPER, pages=[PAPER+":97"])
            package = read_json(Path(work["work"]) / "input.json")["packet"]
            self.assertEqual(set(package["books"]), {PAPER})
            self.assertIn(98, work["pages"][PAPER])
            self.assertTrue(package["checks"][PAPER])
            # Reusing a structurally valid inquiry cannot smuggle other pages into this pack.
            prior = read_json(ROOT/"inquiries"/"tradition"/"draft.json")
            prior.pop("trial", None)
            prior.update(id=package["id"], question=package["question"], topics=package["topics"])
            result = tool.supply(work["work"], prior)
            self.assertEqual(result["status"], "needs-correction")
            self.assertIn("工作包外",result["error"])
            self.assertEqual(draft.read_text(), "已经有人在编辑的草稿")
            self.assertFalse((root / "current").exists())


if __name__ == "__main__":
    unittest.main()
