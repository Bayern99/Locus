"""Hidden acceptance tests for `locus.py k-run check`. Run from a checkout root: python3 /tmp/locus-ablation/hidden_test_krun.py <root>"""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
from unittest import TestCase, main

ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(ROOT / "bench" / "studio"))
from test_kernel import tiny_pdf, PAGES  # noqa: E402

TMP = Path(tempfile.mkdtemp())
SRC = TMP / "src"; SRC.mkdir()
tiny_pdf(SRC / "paper.pdf", PAGES)
ENV = dict(os.environ, LOCUS_SOURCES=str(SRC), LOCUS_READINGS=str(TMP / "none"), LOCUS_PROJECT="")


def cli(*args):
    return subprocess.run([sys.executable, "locus.py", *args], cwd=ROOT, env=ENV, capture_output=True, text=True)


SLUG = next(s["slug"] for s in json.loads(cli("k-index").stdout)["sources"] if s["path"].endswith("paper.pdf"))
GOOD = f"The short slip is 9.9 cm long〔{SLUG}:p2〕。\n"
BAD = f"The short slip is 9.9 cm long〔{SLUG}:p99〕。\n"


def run_dir(files):
    d = Path(tempfile.mkdtemp(dir=TMP))
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8")
    p = cli("k-run", "check", str(d))
    try:
        out = json.loads(p.stdout)
    except ValueError:
        out = None
    return d, p, out


def kinds(out):
    return {(x.get("file"), x.get("kind")) for x in out.get("problems", [])}


class KRun(TestCase):
    def test_1_clean_dir_passes(self):
        _, p, out = run_dir({"10-简表.md": GOOD, "40-底本.md": GOOD})
        self.assertIsNotNone(out, p.stderr)
        self.assertTrue(out["ok"]); self.assertEqual(out["problems"], []); self.assertEqual(p.returncode, 0)

    def test_2_verify_failure_is_reported(self):
        _, p, out = run_dir({"10-简表.md": GOOD, "40-底本.md": BAD})
        self.assertIsNotNone(out, p.stderr)
        self.assertFalse(out["ok"]); self.assertIn(("40-底本.md", "verify"), kinds(out)); self.assertEqual(p.returncode, 1)
        self.assertNotIn(("10-简表.md", "verify"), kinds(out))

    def test_3_narrative_needs_diff_and_semantic_check(self):
        _, p, out = run_dir({"40-底本.md": GOOD, "60-叙事.md": GOOD})
        self.assertIsNotNone(out, p.stderr)
        self.assertIn(("61-diff.json", "missing"), kinds(out)); self.assertIn(("62-语义核对.md", "missing"), kinds(out))

    def test_4_unslop_applies_to_sample(self):
        _, p, out = run_dir({"30-样张.md": "下午——晚上。" + GOOD})
        self.assertIsNotNone(out, p.stderr)
        self.assertIn(("30-样张.md", "unslop"), kinds(out))

    def test_5_stale_reading_copy(self):
        files = {"70-核证版.md": GOOD, "71-阅读版.md": "读。\n",
                 "71-阅读版.notes.json": json.dumps({"draftSha256": "0" * 64})}
        _, p, out = run_dir(files)
        self.assertIsNotNone(out, p.stderr)
        self.assertIn(("71-阅读版.notes.json", "export-stale"), kinds(out))

    def test_7_missing_directory_is_an_error(self):
        p = cli("k-run", "check", str(TMP / "no-such-run"))
        self.assertNotEqual(p.returncode, 0)

    def test_6_fresh_export_passes(self):
        d, _, _ = run_dir({"70-核证版.md": GOOD})
        cli("k-export", str(d / "70-核证版.md"), "--out", str(d / "71-阅读版.md"))
        p = cli("k-run", "check", str(d)); out = json.loads(p.stdout)
        self.assertTrue(out["ok"], out); self.assertEqual(p.returncode, 0)


if __name__ == "__main__":
    main(verbosity=2)
