"""Zero-model kernel contracts: source-only intake, three-level verify, mask, atomic save, staleness, path safety."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest import TestCase, main, mock, skipUnless

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine import catalog, config, folio, kernel

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "domains"
HAS_POPPLER = shutil.which("pdftotext") and shutil.which("pdftoppm")


def tiny_pdf(path, pages):
    """Write a valid text PDF, one string list per page (Helvetica, ASCII only)."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for lines in pages:
        body = "BT /F1 12 Tf 72 720 Td 16 TL " + " ".join(f"({l}) Tj T*" for l in lines) + " ET"
        objs.append(f"<< /Length {len(body)} >>\nstream\n{body}\nendstream")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
                    f"/Contents {len(objs)} 0 R >>")
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{obj}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    Path(path).write_bytes(out)


PAGES = [
    ["Sweeps and rooms", "The sweep rises exponentially from f1 to f2.", "101"],
    ["Harmonic order N arrives earlier by T ln N / ln(f2/f1).", "The short slip is 9.9 cm long.", "102"],
    ["Distortion products separate in time", "from the linear response.", "103"],
    ["A closing note on measurement windows.", "104"],
]


@skipUnless(HAS_POPPLER, "needs poppler (pdftotext, pdftoppm)")
class SourceOnlyKernelTest(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "sources"
        self.src.mkdir()
        tiny_pdf(self.src / "paper.pdf", PAGES)
        patches = [mock.patch.object(kernel, "CACHE", self.tmp / "cache"),
                   mock.patch.object(kernel, "SAVES", self.tmp / "saves"),
                   mock.patch.object(catalog, "archive_dirs", return_value={}),
                   # Isolate from this machine's real mounts (locus.local.json, .locus.json, env).
                   mock.patch.object(config, "reading_roots", return_value=[self.tmp / "readings"]),
                   mock.patch.object(config, "source_roots", return_value=[self.src])]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp)
        self.slug = kernel.index()["sources"][0]["slug"]

    def draft(self, body):
        return body.replace("@", self.slug)

    def test_index_reads_pages_and_infers_printed_numbers(self):
        doc = kernel.read(self.slug)
        self.assertEqual(doc["pageCount"], 4)
        self.assertEqual(doc["printed"]["offset"], 100)
        self.assertIn("9.9 cm", kernel.read(self.slug, printed=102)["pages"][0]["text"])
        self.assertEqual([h["ref"] for h in kernel.read(self.slug, query="9.9 cm")["hits"]], [f"{self.slug}:p2"])
        self.assertTrue(Path(kernel.read(self.slug, page=2, image=True)["image"]).is_file())

    def test_three_levels_stay_separate(self):
        res = kernel.verify(self.draft(
            "It says “The sweep rises exponentially”〔@:p1〕. It also says “the sweep falls”〔@:p1〕.\n\n"
            "Bad page〔@:p9〕. Old alias〔R3〕. The slip is 12 cm〔@:p2〕. Unsourced 40 Hz claim.\n"))
        s = res["summary"]
        self.assertEqual(res["status"], "mechanical-errors")
        self.assertEqual((s["verbatim"]["ok"], s["verbatim"]["failed"]), (1, 1))
        self.assertEqual(s["located"]["failed"], 1)
        self.assertEqual(s["support"]["unreviewed"], s["cited"])
        self.assertNotIn("全部通过", res["status"] + str(s))
        hints = [r.get("hint", "") for r in res["sentences"]]
        self.assertIn("所引材料中找不到这些数字：12", hints)
        self.assertIn("含数字但无出处标记", hints)
        self.assertTrue(any("R3" in i for r in res["sentences"] for i in r["issues"]))

    def test_project_files_terms_and_own_wording_are_not_errors(self):
        res = kernel.verify(self.draft(
            "Keep the split〔analysis-plan.md §1；Points-v2.csv〕. A “hard” split is tempting〔@:p1〕.\n\n"
            "〔编者〕Add the line “the holdout is a mirror of the fit set” to §1.\n"))
        self.assertEqual(res["status"], "mechanical-ok-support-unreviewed")
        self.assertEqual(res["sentences"][0]["external"], ["analysis-plan.md §1", "Points-v2.csv"])
        self.assertEqual(res["summary"]["verbatim"]["ownWording"], 1)
        self.assertEqual(res["summary"]["verbatim"]["checked"], 1, "a 4-character term is not a quotation")

    def test_uncited_quotes_are_errors_outside_own_voices(self):
        res = kernel.verify("The paper says “a wholly invented sentence”.\n")
        self.assertEqual((res["status"], res["summary"]["verbatim"]["failed"]), ("mechanical-errors", 1))

    def test_carbon_counterexamples_r4(self):
        cases = [
            # straight quotes are quotations too
            ('The paper says "a wholly invented sentence"〔@:p1〕.\n', "not-found"),
            # a changed number, sign or relation is never loosened away
            ("“Harmonic order N arrives later”〔@:p2〕.\n", "not-found"),
            # pieces may not be stitched in reverse order across pages
            ("“Distortion products separate……The sweep rises exponentially”〔@:p2〕.\n", "not-found"),
        ]
        for text, state in cases:
            with self.subTest(text=text):
                q = kernel.verify(self.draft(text))["sentences"][0]["quotes"][0]
                self.assertEqual(q["state"], state)
        self.assertIsNone(kernel.quote_in("“+35 dB and error > 15 dB”", "-3.5 dB and error < 1.5 dB"))
        self.assertIsNone(kernel.quote_in("该方法（完全适用于低频）在混响室有效", "该方法（不适用于低频）在混响室有效"))

    def test_marker_after_full_stop_stays_with_its_sentence(self):
        rows = kernel.verify(self.draft("原文写“完全捏造的假引文”且长 999 厘米。〔@:p1〕因此方案不变。\n"))["sentences"]
        self.assertEqual([r["cites"] for r in rows], [[f"{self.slug}:p1"], []])
        self.assertEqual(rows[0]["quotes"][0]["state"], "not-found")

    def test_dotted_archive_ids_are_addresses_not_files(self):
        row = kernel.verify("Claim〔legit.book:badref〕.\n")["sentences"][0]
        self.assertEqual(row["cites"], ["legit.book:badref"])
        self.assertTrue(row["issues"])

    def test_duplicate_pdfs_are_one_work_and_printed_pages_check_each_page(self):
        shutil.copy(self.src / "paper.pdf", self.src / "copy.pdf")
        rows = kernel.index()["sources"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]["copies"]), 1)
        page = kernel.read(self.slug, printed=103)["pages"][0]
        self.assertEqual((page["page"], page["printedSeen"]), (3, True))

    def test_packet_lists_sentences_and_cited_text(self):
        out = kernel.packet(self.draft("The slip is 9.9 cm long〔@:p2〕.\n"))
        self.assertIn("1. The slip is 9.9 cm long.", out)
        self.assertIn("The short slip is 9.9 cm long.", out)

    def test_clean_draft_is_never_reported_as_fully_passed(self):
        res = kernel.verify(self.draft("The slip is 9.9 cm long〔@:p2〕。\n"))
        self.assertEqual(res["status"], "mechanical-ok-support-unreviewed")
        self.assertIn("尚未复核", res["notice"])

    def test_quote_across_a_page_break_is_found(self):
        res = kernel.verify(self.draft("“Distortion products separate in time from the linear response”〔@:p3〕.\n"))
        self.assertEqual(res["summary"]["verbatim"]["ok"], 1)

    def test_mask_reports_dependants_and_leaves_judgement_to_people(self):
        text = self.draft("Claim A〔@:p1〕. Claim B〔@:p1；@:p2〕. Follow-up without marker.\n\nOther〔@:p3〕.\n")
        m = kernel.verify(text, mask=[f"{self.slug}:p1"])["mask"]
        self.assertEqual([r["text"] for r in m["orphaned"]], ["Claim A."])
        self.assertEqual(m["stillCited"][0]["remaining"], [f"{self.slug}:p2"])
        self.assertEqual([r["text"] for r in m["unmarkedAfter"]], ["Follow-up without marker."])
        self.assertIn("需人判断", m["notice"])

    def test_save_is_atomic_idempotent_and_never_overwrites(self):
        a = self.draft("The slip is 9.9 cm long〔@:p2〕.\n").encode()
        first = kernel.save(a, "case1", host="test-host")
        again = kernel.save(a, "case1")
        other = kernel.save(a + b"More.\n", "case1")
        self.assertTrue(first["created"])
        self.assertFalse(again["created"])
        self.assertEqual(first["saved"], again["saved"])
        self.assertNotEqual(first["saved"], other["saved"])
        folder = Path(first["saved"])
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["draft.md", "evidence.json", "meta.json", "report.json"])
        self.assertEqual((folder / "draft.md").read_bytes(), a)
        self.assertFalse([p for p in folder.parent.iterdir() if p.name.startswith(".tmp")])
        self.assertTrue(kernel.check_saved(folder)["current"])

    def test_changed_material_or_rules_make_saved_checks_stale(self):
        saved = Path(kernel.save(self.draft("The slip is 9.9 cm long〔@:p2〕.\n").encode(), "case2")["saved"])
        with mock.patch.object(kernel, "RULES_VERSION", "r-next"):
            self.assertTrue(kernel.check_saved(saved)["rulesChanged"])
        tiny_pdf(self.src / "paper.pdf", PAGES[:1])  # the original changes: its address no longer resolves
        report = kernel.check_saved(saved)
        self.assertFalse(report["current"])
        self.assertEqual(len(report["stale"]), 1)

    def test_paths_outside_approved_roots_are_refused(self):
        outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, outside)
        tiny_pdf(outside / "secret.pdf", PAGES[:1])
        os.symlink(outside / "secret.pdf", self.src / "link.pdf")
        with self.assertRaises(ValueError):
            kernel.safe_path(outside / "secret.pdf")
        self.assertEqual(len(kernel.index()["sources"]), 1, "a symlink out of the root is not indexed")
        with self.assertRaises(ValueError):
            kernel.check_saved(outside)


class ArchivePathSafetyTest(TestCase):
    def test_symlinked_archive_or_note_outside_the_archive_is_refused(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        root, outside = tmp / "readings", tmp / "outside"
        shutil.copytree(FIXTURES / "fx-technical", root / "fx-technical")
        shutil.copytree(FIXTURES / "fx-technical", outside / "fx-elsewhere")
        (outside / "secret.md").write_text("secret")
        os.symlink(outside / "fx-elsewhere", root / "fx-linked")
        os.symlink(outside / "secret.md", root / "fx-technical" / "sections" / "s09.md")
        with mock.patch.object(config, "reading_roots", return_value=[root.resolve()]):
            with self.assertRaises(ValueError):
                kernel.check_archive((root / "fx-linked").resolve())
            with self.assertRaises(ValueError):
                kernel.check_archive(root / "fx-technical")
            os.unlink(root / "fx-technical" / "sections" / "s09.md")
            self.assertEqual(kernel.check_archive(root / "fx-technical"), (root / "fx-technical").resolve())


class QuoteMatchingTest(TestCase):
    def test_relaxations_are_named_never_silent(self):
        page = "前文“ 浊文王之\n\n( 逝) 宫” ;\n■厀（次）之下■厀（次）上【简 6】\n废一于堂, 废一于室, 音律同矣。夫或改调一弦"
        self.assertEqual(kernel.quote_in("废一于堂，废一于室", page), "exact")
        self.assertEqual(kernel.quote_in("废一于堂……夫或改调一弦", page), "gaps")
        self.assertEqual(kernel.quote_in("厀（次）之下、厀（次）上", page), "loose")
        self.assertEqual(kernel.quote_in("浊文王之逝宫", page), "loose")
        self.assertIsNone(kernel.quote_in("声气身体拓扑学", page))
        self.assertIsNone(kernel.quote_in("夫或改调一弦……废一于堂", page), "segments must keep their order")

    def test_running_heads_do_not_break_a_quote_across_pages(self):
        head = "黄钟（武汉音乐学院学报）2023 年第 4 期"
        pages = [f"{head}\n正文{i}\n{70 + i}" for i in range(4)] + [f"此字乃表示“高一", f"{head}74古代音差”，从弦律"]
        running = kernel._running_lines(pages)
        joined = kernel._body(pages[4], running) + kernel._body(pages[5], running)
        self.assertEqual(kernel.quote_in("高一古代音差", joined), "exact")


class ArchiveKernelTest(TestCase):
    def setUp(self):
        dirs = {"fx-humanities": FIXTURES / "fx-humanities"}
        patches = [mock.patch.object(t, "archive_dirs", return_value=dirs) for t in (catalog, folio)]
        patches.append(mock.patch.object(config, "reading_roots", return_value=[FIXTURES.resolve()]))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        folio._build.cache_clear()
        self.addCleanup(folio._build.cache_clear)
        self.work = folio.build("fx-humanities")

    def pick(self, test):
        return next(k for k, r in self.work["references"].items() if test(r))

    def test_archive_refs_use_folio_ids_and_layers(self):
        src = self.pick(lambda r: r["kind"] == "source")
        row = kernel.read("fx-humanities", ref=src)["refs"][0]
        self.assertEqual((row["ref"], row["layer"]), (f"fx-humanities:{src}", "source"))

    def test_quote_found_only_in_notes_is_not_the_authors_words(self):
        key = self.pick(lambda r: r["kind"] == "note" and not r.get("headingOnly") and r.get("layer") != "reader"
                        and len(r["text"]) > 20)
        phrase = next(line.strip("-* ") for line in self.work["references"][key]["text"].splitlines()
                      if len(line.strip("-* ")) > 8)[:12]
        res = kernel.verify(f"作者写道“{phrase}”〔fx-humanities:{key}〕。\n")
        row = res["sentences"][0]
        self.assertEqual(row["quotes"][0]["state"], "verbatim")
        self.assertTrue(any("不能当作原作者原话" in i for i in row["issues"]))
        noted = kernel.verify(f"〔笔记〕精读记下“{phrase}”〔fx-humanities:{key}〕。\n")["sentences"][0]
        self.assertFalse(noted["issues"])


if __name__ == "__main__":
    main()
