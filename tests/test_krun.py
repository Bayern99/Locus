import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
from unittest import TestCase, main, mock, skipUnless

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import catalog, config, kernel, kdiff, kexport, khtml, krun
from test_kernel import HAS_POPPLER, PAGES, tiny_pdf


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
        reading, notes = kexport.export((d / "70-核证版.md").read_text(encoding="utf-8"))
        (d / "71-阅读版.md").write_text(reading, encoding="utf-8")
        (d / "71-阅读版.notes.json").write_text(json.dumps(notes), encoding="utf-8")

    def test_empty_and_whitespace_cannot_pass(self):
        for files in ({}, {"10-简表.md": "  \n"}, {"10-简表.md": "# 摸底\n"}):
            with self.subTest(files=files):
                self.assertFalse(self.run_dir(files)[1]["ok"])

    def test_a_reference_alone_is_not_an_edition(self):
        only = self.good[self.good.index("〔"):]
        d, _ = self.run_dir({krun.DRAFT: only})
        self.export(d)
        self.assertIn((krun.DRAFT, "empty"), self.kinds(krun.check(d)))
        with self.assertRaises(ValueError):
            kernel.save(only.encode(), "bare")

    def test_real_address_with_fabricated_quote_is_blocked(self):
        lie = self.good.replace("9.9 cm", "“The slip broke in half”")
        self.assertFalse(self.run_dir({"40-底本.md": lie})[1]["ok"])
        with self.assertRaises(ValueError):
            kernel.save(lie.encode(), "wrong")

    def test_cli_mechanical_errors_cannot_return_success_or_emit_html(self):
        import locus
        d, _ = self.run_dir({krun.DRAFT: '“没有出处的引句”。'})
        draft, html = str(d / krun.DRAFT), d / "index.html"
        with mock.patch.object(sys, "argv", ["locus", "k-verify", draft, "--brief"]), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out, self.assertRaises(SystemExit) as exc:
            locus.main()
        self.assertEqual(exc.exception.code, 1)
        self.assertEqual(json.loads(out.getvalue())["status"], "mechanical-errors")
        args = ["locus", "k-export", draft, "--out", str(d / krun.READING), "--html", str(html)]
        with mock.patch.object(sys, "argv", args), self.assertRaisesRegex(ValueError, "k-verify"):
            locus.main()
        self.assertFalse(html.exists())

    @skipUnless(shutil.which("pandoc"), "edition gate needs Pandoc")
    def test_edition_does_not_pass_as_full_workflow(self):
        d, _ = self.run_dir({krun.DRAFT: self.good})
        self.export(d)
        self.assertTrue(krun.check(d)["ok"])
        self.assertFalse(krun.check(d, require="edition")["ok"])
        (d / "index.html").write_text(khtml.render((d / krun.READING).read_text(), d))
        self.assertTrue(krun.check(d, require="edition")["ok"])
        self.assertFalse(krun.check(d, require="workflow")["ok"])
        materials = {"10-简表.md": "记录简长。" + self.good,
                     "20-破题.md": "简长能否确定用途？",
                     "21-对照.md": "另找同长而用途不同的简。",
                     "30-样张.md": "从这一枚短简读起。",
                     krun.BASE: self.good, krun.STORY: self.good,
                     "50-复核.md": "第二页支持长度，不能单凭长度确定用途。" + self.good}
        for name, text in materials.items():
            (d / name).write_text(text)
        (d / "log.md").write_text("\n".join(name + " 合成试验" for name in krun.GATES))
        (d / krun.DIFF).write_text(json.dumps(kdiff.diff(self.good, self.good)))
        (d / krun.REVIEW).write_text("40-底本.md:1 与 60-叙事.md:1 所列简长相同。")
        self.assertTrue(krun.check(d, require="workflow")["ok"])
        (d / "50-复核.md").write_text(self.good)
        (d / krun.REVIEW).write_text("<!-- 40-底本.md:1 60-叙事.md:1 -->\n。")
        copied = self.kinds(krun.check(d, require="workflow"))
        self.assertIn(("50-复核.md", "review"), copied)
        self.assertIn((krun.REVIEW, "review"), copied)
        (d / "50-复核.md").write_text("已经全部核实。")
        (d / krun.REVIEW).write_text("40-底本.md:1 与 60-叙事.md:999 相同。")
        res = krun.check(d, require="workflow")
        self.assertEqual(self.kinds(res), {("50-复核.md", "review"), (krun.REVIEW, "review")})

    def test_reading_and_map_cannot_vouch_for_each_other(self):
        for change in ("reading", "hash", "sentence", "empty", "non-object"):
            with self.subTest(change=change):
                d, _ = self.run_dir({krun.DRAFT: self.good})
                self.export(d)
                f = d / "71-阅读版.md"
                m = json.loads((d / krun.NOTES).read_text())
                if change in ("reading", "hash"):
                    f.write_text("换掉正文。")
                    if change == "hash":
                        m["readingSha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
                elif change == "sentence":
                    m["notes"][0]["occurrences"][0]["sentence"] = "另一句话"
                elif change == "empty":
                    m = {"draftSha256": m["draftSha256"]}
                else:
                    m = []
                (d / krun.NOTES).write_text(json.dumps(m))
                self.assertFalse(krun.check(d)["ok"])
                with self.assertRaises(ValueError):
                    kernel.save(self.good.encode(), "swap", reading=f)

    def test_unchanged_text_with_replaced_html_fails(self):
        d, _ = self.run_dir({krun.DRAFT: self.good})
        self.export(d)
        (d / "index.html").write_text("<p>旧版</p>")
        self.assertFalse(krun.check(d)["ok"])

    @skipUnless(shutil.which("pandoc"), "edition gate needs Pandoc")
    def test_edition_detects_changed_image_at_same_path(self):
        d, _ = self.run_dir({krun.DRAFT: self.good + "\n![刻度](scale.png)\n"})
        image = d / "scale.png"
        slug = kernel.index()["sources"][0]["slug"]
        shutil.copyfile(kernel.read(slug, page=1, image=True)["image"], image)
        self.export(d)
        (d / "index.html").write_text(khtml.render((d / krun.READING).read_text(), d))
        self.assertTrue(krun.check(d, require="edition")["ok"])
        shutil.copyfile(kernel.read(slug, page=2, image=True)["image"], image)
        self.assertIn(("index.html", "html-stale"), self.kinds(krun.check(d, require="edition")))

    def test_fake_diff_and_review_are_not_evidence(self):
        for diff, review in (("{}", "已核对"), ("not json", "同意"),
                             (json.dumps(kdiff.diff(self.good, self.good)), " "),
                             (json.dumps(kdiff.diff("旧稿。", "旧稿。")), "40-底本.md:1 与 60-叙事.md:1 相同。")):
            with self.subTest(diff=diff[:8]):
                _, result = self.run_dir({"40-底本.md": self.good, "60-叙事.md": self.good,
                                          "61-diff.json": diff, "62-语义核对.md": review})
                self.assertFalse(result["ok"])

    def test_unrelated_number_cannot_borrow_the_previous_sentence_evidence(self):
        d, _ = self.run_dir({krun.DRAFT: self.good + "\nThe slip weighs 500 kg.\n",
                             "log.md": "核对完成。"})
        result = krun.check(d, require="workflow")
        self.assertEqual(result["reviewLines"], [3])
        self.assertIn(("log.md", "numbers"), self.kinds(result))
        self.assertEqual(result["support"], "unreviewed")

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
