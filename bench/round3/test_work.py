"""Regression cases for live-work boundaries and carried-forward interpretation."""

from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine.material import include_caption
from engine.synthesis import prepare
from engine.work_reader import work_data


class WorkTest(unittest.TestCase):
    def test_page_split(self):
        w = work_data("music-political-authority-early-china-japan", page=92)
        located = [u for g in w["chapters"] for u in g["units"]
                   if any(lo <= 92 <= hi for lo,hi in u["pages"])]
        self.assertEqual(["ch03-s02", "ch03-s03"], [u["id"] for u in located])
        self.assertIn("Existing Approaches", w["text"])
        self.assertTrue(any(c["lines"] and 92 in c["pages"] for c in w["checks"]))

    def test_caption_does_not_displace_exact_object(self):
        trail = {"section":"ch03-s06"}
        hits = [(20,109,trail),(19,111,trail),(13,106,trail),(12,110,trail)]
        text = {110:"Figure 30: burial",106:"M3015"}
        self.assertEqual([row[1] for row in include_caption(hits, 3, text, ["m3015"])],
                         [109,111,106])

    def test_reconsidering_height_keeps_old_comparison(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp)/"taosi-setting"
            shutil.copytree(ROOT / "topics" / "taosi-setting", dest)
            _, work = prepare(dest, [], [], ["r-f21dc4a3e1-p110"], None)
            p = work["packet"]
            old = next(row for row in p["previous"] if row["id"] == "size")
            self.assertIn("84.14"," ".join(old["explanation"]))
            self.assertIn("变形"," ".join(old["conditions"]))
            self.assertNotIn(110,{u["page"] for u in p["units"]})


if __name__ == "__main__":
    unittest.main()
