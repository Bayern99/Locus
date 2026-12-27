import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest import TestCase, main, mock, skipUnless

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import catalog, config, folio, kernel

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "domains"
HAS_POPPLER = shutil.which("pdftotext") and shutil.which("pdftoppm")


def tiny_pdf(path, pages):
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
        page = kernel.read(self.slug, printed=102)["pages"][0]
        self.assertIn("9.9 cm", page["text"])
        self.assertEqual([h["ref"] for h in kernel.read(self.slug, query="9.9 cm")["hits"]], [f"{self.slug}:p2"])
        self.assertEqual(kernel.read(self.slug, ref=page["ref"])["pages"], [page])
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
            ('The paper says "a wholly invented sentence"〔@:p1〕.\n', "not-found"),
            ("“Harmonic order N arrives later”〔@:p2〕.\n", "not-found"),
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
        out = kernel.packet(self.draft("The slip is 9.9 cm long〔@:p2〕. So it fits a sleeve.\n\n〔编者〕64×4/3 = 85.3.\n"))
        self.assertIn("1. The slip is 9.9 cm long.", out)
        self.assertIn("2. So it fits a sleeve.  —— 无出处", out, "unmarked conclusions are reviewed too")
        self.assertIn("声部：editor", out)
        self.assertIn("The short slip is 9.9 cm long.", out)

    def test_packet_keeps_fenced_inputs_line_numbers_and_titles(self):
        out = kernel.packet(self.draft("Two cases〔@:p2〕.\n\n```text\n111111\n116161\n```\n\nSo six〔@:p3〕.\n"))
        self.assertIn("111111\n116161", out, "worked inputs inside a fence reach the reviewer")
        self.assertLess(out.index("Two cases."), out.index("111111"))
        self.assertLess(out.index("111111"), out.index("So six."))
        self.assertIn("第 1 行", out)
        self.assertIn(f"### {self.slug}:p2 · 《paper》 · source", out)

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
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["draft.md", "evidence.json", "meta.json", "report.json", "unslop.json"])
        self.assertEqual((folder / "draft.md").read_bytes(), a)
        self.assertFalse([p for p in folder.parent.iterdir() if p.name.startswith(".tmp")])
        self.assertTrue(kernel.check_saved(folder)["current"])

    def test_changed_material_or_rules_make_saved_checks_stale(self):
        saved = Path(kernel.save(self.draft("The slip is 9.9 cm long〔@:p2〕.\n").encode(), "case2")["saved"])
        with mock.patch.object(kernel, "RULES_VERSION", "r-next"):
            self.assertTrue(kernel.check_saved(saved)["rulesChanged"])
        tiny_pdf(self.src / "paper.pdf", PAGES[:1])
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


@skipUnless(HAS_POPPLER, "needs poppler (pdftotext, pdftoppm)")
class CarbonRound3Test(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.readings, self.sources, self.outside = (self.tmp / n for n in ("readings", "sources", "outside"))
        for d in (self.readings, self.sources, self.outside):
            d.mkdir()
        tiny_pdf(self.sources / "paper.pdf", PAGES)
        real_load = config._load_json
        local = (ROOT / "locus.local.json").resolve()

        def isolated(path):
            if Path(path).resolve() == local:
                return {"projects": [], "readings": [str(self.readings)], "sources": [str(self.sources)]}
            return real_load(path)

        patches = [mock.patch.object(kernel, "CACHE", self.tmp / "cache"),
                   mock.patch.object(kernel, "SAVES", self.tmp / "saves"),
                   mock.patch.object(config, "_load_json", side_effect=isolated),
                   mock.patch.dict(os.environ, {k: "" for k in ("LOCUS_PROJECT", "LOCUS_READINGS", "LOCUS_SOURCES",
                                                               "PALACE_READINGS", "PALACE_SOURCES")})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        folio._build.cache_clear()
        self.addCleanup(folio._build.cache_clear)
        self.slug = next(r["slug"] for r in kernel.index()["sources"] if r["title"] == "paper")

    def test_n1_refused_archive_does_not_widen_roots(self):
        proj, secret = self.outside / "proj", self.outside / "secret"
        (proj / "deep-reading").mkdir(parents=True)
        secret.mkdir()
        shutil.copytree(FIXTURES / "fx-technical", proj / "deep-reading" / "fx-ext")
        (proj / ".locus.json").write_text(json.dumps({"sources": [str(secret)]}), encoding="utf-8")
        tiny_pdf(secret / "leaked.pdf", [["Classified 42", "1"]])
        os.symlink(proj / "deep-reading" / "fx-ext", self.readings / "fx-link")
        idx = kernel.index()
        self.assertTrue(idx.get("refused"))
        self.assertFalse([r for r in idx["sources"] if r["title"] == "leaked"])
        self.assertNotIn(str(secret.resolve()), idx["roots"])

    def test_n2_straight_quotes_in_cjk_and_across_sentences(self):
        cjk = kernel.verify(f'原文写"完全捏造的假引文"〔{self.slug}:p1〕。\n')
        self.assertEqual(cjk["summary"]["verbatim"]["failed"], 1)
        multi = kernel.verify(f'Author: "Invented one. Invented two."〔{self.slug}:p1〕\n')
        self.assertEqual(len(multi["sentences"]), 1)
        self.assertEqual(multi["summary"]["verbatim"]["failed"], 1)
        pair = kernel.verify(f'甲："Sweeps and rooms." 乙随后反驳道："The sweep rises exponentially."〔{self.slug}:p1〕\n')
        quoted = [q["text"] for r in pair["sentences"] for q in r["quotes"]]
        self.assertNotIn(" 乙随后反驳道：", quoted)

    def test_n3_voice_label_opens_the_next_sentence(self):
        res = kernel.verify("原文明确载“完全捏造的假史料引文”。〔编者〕此处存疑。\n")
        self.assertEqual(res["sentences"][0]["quotes"][0]["state"], "no-citation")
        self.assertEqual(res["sentences"][1]["voice"], "editor")
        en = kernel.verify(f"The sweep rises exponentially.〔{self.slug}:p1〕Second claim.\n")
        self.assertEqual([r["cites"] for r in en["sentences"]], [[f"{self.slug}:p1"], []])

    def test_n4_saved_checks_and_packets_cover_neighbouring_material(self):
        tiny_pdf(self.sources / "cross.pdf", [["Sweeps and rooms", "Distortion products separate in time", "101"],
                                               ["from the linear response in every room.", "102"], ["Closing.", "103"]])
        c = next(r["slug"] for r in kernel.index()["sources"] if r["title"] == "cross")
        pkt = kernel.packet(f"“Distortion products separate in time from the linear response”〔{c}:p2〕.\n")
        self.assertIn("Distortion products", pkt.split("## 所引材料")[1])
        arch = self.readings / "fx-tech"
        shutil.copytree(FIXTURES / "fx-technical", arch)
        cp = json.loads((arch / "checkpoint.json").read_text(encoding="utf-8"))
        cp["source"]["fingerprint_strength"] = "weak"
        (arch / "checkpoint.json").write_text(json.dumps(cp), encoding="utf-8")
        (arch / "source.md").write_text("<!-- pdf-page: 1 -->\nParagraph one.\n\nParagraph two holds 9.9 cm datum.\n"
                                         "<!-- pdf-page: 2 -->\nPage two.\n", encoding="utf-8")
        folio._build.cache_clear()
        k1 = next(k for k, r in folio.build("fx-tech")["references"].items() if r["kind"] == "source")
        draft = f"It records “holds 9.9 cm datum”〔fx-tech:{k1}〕.\n"
        saved = kernel.save(draft.encode(), "nearcase")["saved"]
        (arch / "source.md").write_text("<!-- pdf-page: 1 -->\nParagraph one.\n\nParagraph two rewritten.\n"
                                         "<!-- pdf-page: 2 -->\nPage two.\n", encoding="utf-8")
        folio._build.cache_clear()
        self.assertFalse(kernel.check_saved(saved)["current"])

    def test_n5_printed_pages_never_jump_silently(self):
        tiny_pdf(self.sources / "gapped.pdf", [["Alpha", "101"], ["Beta", "102"], ["Gamma", "103"], ["Delta", "104"],
                                                ["Sixth page body", "106"], ["Seventh page body", "107"]])
        g = next(r["slug"] for r in kernel.index()["sources"] if r["title"] == "gapped")
        got = kernel.read(g, printed=106)
        self.assertIn("warning", got)
        self.assertFalse(got["pages"][0]["printedSeen"])
        tiny_pdf(self.sources / "foot.pdf", [["Body one", "第 60 — 63 页。", "71"], ["Body two", "72"],
                                              ["Body three", "73"], ["Body four", "74"]])
        f = next(r["slug"] for r in kernel.index()["sources"] if r["title"] == "foot")
        self.assertEqual(kernel.source_doc(f)["printed"]["offset"], 70)
        with self.assertRaises(ValueError):
            kernel.read(f, printed=63)

    def test_n6_academic_syntax_and_symbols(self):
        dyn = kernel.verify(f"〔清〕王念孙校，The sweep rises〔{self.slug}:p1〕。\n")
        self.assertEqual(dyn["summary"]["issues"], 0)
        self.assertIn("〔清〕", dyn["sentences"][0]["text"])
        comma = kernel.verify("Claim〔legit.book:bad1, legit.book:bad2〕.\n")["sentences"][0]
        self.assertEqual(comma["cites"], ["legit.book:bad1", "legit.book:bad2"])
        ext = kernel.verify("方案写“留出块与拟合块按几何镜像划分”〔analysis-plan.md §2〕。\n")
        self.assertEqual(ext["sentences"][0]["quotes"][0]["state"], "external")
        self.assertIsNone(kernel.quote_in("弦数 1826 不等", "弦数 18–26 不等"))
        self.assertEqual(kernel.quote_in("弦数 18-26 不等", "弦数 18–26 不等"), "loose")
        self.assertIsNone(kernel.quote_in("测音均在 ♭F4", "测音均在 ♯F4"))
        self.assertIsNone(kernel.quote_in("比例 32", "比例 3:2"))


class CarbonRound4Test(CarbonRound3Test):
    def v(self, text):
        return kernel.verify(text.replace("@", self.slug))

    def test_c1_straight_quotes_after_cjk_and_inch_marks(self):
        self.assertEqual(self.v('原文写"完全捏造的第一句。完全捏造的第二句。"〔@:p1〕\n')["summary"]["verbatim"]["failed"], 1)
        flip = self.v('原文写"完全捏造的假引文（甲）"。〔编者〕此处存疑。\n')
        self.assertEqual(flip["sentences"][0]["quotes"][0]["state"], "no-citation")

    def test_c2_voice_markers_never_close_the_previous_sentence(self):
        for text in ("原文载：“完全捏造的假史料引文。”〔编者〕此说无据。\n",
                     "原文明确载“完全捏造的假史料引文”。\n〔编者〕\n此处存疑。\n",
                     "原文明确载“完全捏造的假史料引文”。〔编者；analysis-plan.md §2〕按方案改写。\n"):
            with self.subTest(text=text):
                res = kernel.verify(text)
                self.assertEqual(res["sentences"][0]["quotes"][0]["state"], "no-citation")
                self.assertEqual(res["status"], "mechanical-errors")

    def test_c3_full_width_colon_and_latin_brackets_are_markers(self):
        res = kernel.verify("西周编钟皆具双音结构〔luchai：badref〕。\n")
        self.assertTrue(res["summary"]["issues"])
        self.assertTrue(kernel.verify("一句话〔editor〕。\n")["summary"]["issues"])
        self.assertEqual(kernel.verify("〔清〕王念孙〔补字〕校。\n")["summary"]["issues"], 0)

    def test_c4_external_is_only_project_files(self):
        slash = kernel.verify("原文讨论〔宫/商〕对应关系，并写道“完全捏造的假史料引文”且长 999 厘米。\n")["sentences"][0]
        self.assertEqual(slash["quotes"][0]["state"], "no-citation")
        self.assertIn("hint", slash)
        self.assertTrue(kernel.verify("论文写“完全捏造的假引文”〔paper.pdf：p99〕。\n")["summary"]["issues"])
        self.assertTrue(kernel.verify("Claim〔R1/R2〕.\n")["summary"]["issues"])
        self.assertEqual(kernel.verify("按〔analysis-plan.md §2〕改。\n")["sentences"][0]["external"], ["analysis-plan.md §2"])

    def test_c5_voice_does_not_cross_headings_or_list_items(self):
        head = kernel.verify("〔编者〕以上小结。\n## 二、原文考辨\n论文原文明确记载“完全捏造的假史料引文”。\n")
        self.assertEqual(head["sentences"][1]["quotes"][0]["state"], "no-citation")
        lst = kernel.verify("- 〔假说〕若弦长减半则频率翻倍。\n- 原文载简长 999 厘米且写“完全捏造的假史料引文”。\n")
        self.assertIn("hint", lst["sentences"][1])

    def test_c6_render_stays_in_cache(self):
        cache = self.tmp / "d1" / "d2" / "cache"
        with mock.patch.object(kernel, "CACHE", cache):
            out = kernel._render(self.sources / "paper.pdf", "../../../../pwn", 1)
        self.assertTrue(Path(out).resolve().is_relative_to(cache.resolve()))

    def test_page_image_tracks_the_pdf_when_only_the_transcript_is_fingerprinted(self):
        root = self.readings / "scan"
        root.mkdir()
        source = root / "source.md"
        source.write_text("<!-- pdf-page: 1 -->\nSame text.")
        pdf = self.sources / "paper.pdf"
        meta = dict(format="pdf", title="Scan", path_or_url=str(pdf), fingerprint_target="source.md",
                    fingerprint_strength="strong", source_id="sha256:" + catalog.hash_file(source))
        (root / "checkpoint.json").write_text(json.dumps(
            dict(schema_version=2, source=meta, reading_plan=dict(section_order=[]))))
        first = kernel.read("scan", page=1, image=True)
        self.assertEqual(first["sourceStatus"], "unverified")
        for page in (0, -1, 99):
            with self.subTest(page=page), self.assertRaisesRegex(ValueError, str(page)):
                kernel.read("scan", page=page, image=True)
        original = Path(first["image"]).read_bytes()
        tiny_pdf(pdf, [["A different scan."]])
        self.assertNotEqual(Path(kernel.read("scan", page=1, image=True)["image"]).read_bytes(), original)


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
        self.assertEqual(kernel.read("fx-humanities", ref=row["ref"])["refs"], [row])
        with self.assertRaises(ValueError):
            kernel.read("fx-humanities", ref=f"other:{src}")

    def test_repeated_citation_is_not_a_missing_source(self):
        ref = "fx-humanities:" + self.pick(lambda r: r["kind"] == "source")
        text = f"见原书〔{ref}〕及同一段〔{ref}〕。"
        report = kernel.verify(text)
        self.assertEqual(report["summary"]["located"], {"ok": 1, "failed": 0})
        self.assertEqual(report["status"], "mechanical-ok-support-unreviewed")
        bad = kernel.verify(text + "另见〔fx-humanities:missing〕。")
        self.assertEqual(bad["summary"]["located"], {"ok": 1, "failed": 1})
        self.assertEqual(bad["status"], "mechanical-errors")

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
