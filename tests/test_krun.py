"""k-run check is the workflow's mechanical rule; k-save keeps only reading copies k-export made."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from unittest import TestCase, main, mock, skipUnless

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import catalog, config, kernel, kexport, krun  # noqa: E402
from test_kernel import HAS_POPPLER, PAGES, tiny_pdf  # noqa: E402


@skipUnless(HAS_POPPLER, "needs poppler")
class KRunTest(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        src = self.tmp / "src"
        src.mkdir()
        tiny_pdf(src / "paper.pdf", PAGES)
        for p in (mock.patch.object(kernel, "CACHE", self.tmp / "cache"),
                  mock.patch.object(kernel, "SAVES", self.tmp / "saves"),
                  mock.patch.object(catalog, "archive_dirs", return_value={}),
                  mock.patch.object(config, "reading_roots", return_value=[self.tmp / "readings"]),
                  mock.patch.object(config, "source_roots", return_value=[src])):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp)
        slug = kernel.index()["sources"][0]["slug"]
        self.good = f"The short slip is 9.9 cm long〔{slug}:p2〕。\n"
        self.bad = f"The short slip is 9.9 cm long〔{slug}:p99〕。\n"

    def run_dir(self, files):
        d = Path(tempfile.mkdtemp(dir=self.tmp))
        for name, text in files.items():
            (d / name).write_text(text, encoding="utf-8")
        return d, krun.check(d)

    def kinds(self, res):
        return {(p["file"], p["kind"]) for p in res["problems"]}

    def export(self, d):
        reading, notes = kexport.export((d / "70-核证版.md").read_text(encoding="utf-8"), titles={})
        (d / "71-阅读版.md").write_text(reading, encoding="utf-8")
        (d / "71-阅读版.notes.json").write_text(json.dumps(notes), encoding="utf-8")

    def test_light_run_with_two_stages_passes(self):
        _, res = self.run_dir({"10-简表.md": self.good, "40-底本.md": self.good})
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["stages"], ["10-简表.md", "40-底本.md"])

    def test_missing_directory_fails(self):
        res = krun.check(self.tmp / "nope")
        self.assertFalse(res["ok"])
        self.assertEqual(res["problems"][0]["kind"], "missing")

    def test_verify_failure_names_the_stage(self):
        _, res = self.run_dir({"10-简表.md": self.good, "40-底本.md": self.bad})
        self.assertEqual(self.kinds(res), {("40-底本.md", "verify")})

    def test_narrative_requires_base_diff_and_semantic_check(self):
        _, res = self.run_dir({"60-叙事.md": self.good})
        self.assertEqual(self.kinds(res), {("40-底本.md", "missing"), ("61-diff.json", "missing"),
                                           ("62-语义核对.md", "missing")})

    def test_sample_needs_unslop_and_final_copy_needs_zero_warnings(self):
        _, res = self.run_dir({"30-样张.md": "下午——晚上。" + self.good})
        self.assertIn(("30-样张.md", "unslop"), self.kinds(res))
        with mock.patch.object(krun.unslop, "check", return_value=dict(ok=True, errors=[], warnings=[{"rule": "U16"}])):
            d, _ = self.run_dir({"70-核证版.md": self.good})
            self.export(d)
            res = krun.check(d)
        self.assertEqual(self.kinds(res), {("70-核证版.md", "unslop")})

    def test_reading_copy_must_come_from_current_draft(self):
        d, _ = self.run_dir({"70-核证版.md": self.good})
        self.export(d)
        self.assertTrue(krun.check(d)["ok"])
        (d / "70-核证版.md").write_text(self.good + "Another line〔%s〕。\n" % self.good.split("〔")[1].split("〕")[0],
                                        encoding="utf-8")
        self.assertEqual(self.kinds(krun.check(d)), {("71-阅读版.notes.json", "export-stale")})

    def test_save_refuses_a_reading_copy_not_made_by_k_export(self):
        d, _ = self.run_dir({"70-核证版.md": self.good, "71-阅读版.md": "读。\n"})
        draft = (d / "70-核证版.md").read_bytes()
        with self.assertRaisesRegex(ValueError, "k-export"):
            kernel.save(draft, "case", reading=d / "71-阅读版.md")
        self.export(d)
        saved = Path(kernel.save(draft, "case", reading=d / "71-阅读版.md")["saved"])
        self.assertTrue((saved / "reading.md").is_file())
        notes = json.loads((saved / "reading.notes.json").read_text())
        self.assertEqual(notes["draftSha256"], hashlib.sha256(draft).hexdigest())


if __name__ == "__main__":
    main()
