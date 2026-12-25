"""Locus must work for any topic: no per-work code branches, and note shapes from other fields survive."""
from pathlib import Path
import re
import sys
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine import composition, folio, visual_conception, wiki
import json
import shutil
import subprocess
import tempfile

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "domains"

# Frozen or locked zones keep their history: the study and topic pages are SHA-locked, and the
# v1 inquiry and reason-trial instruments carry study wording for one book. They are not extended.
FROZEN = {
    "engine/service.py",
    "engine/reader.py",  # only the locked "/" topic route defaults to the taosi study release
    "reader/inquiry.js",
    "reader/reason-trial.js",
    "reader/studio-viz.js",
}


def known_work_ids():
    ids = set()
    for base in ("palace/works", "palace/readings", "topics"):
        folder = ROOT / base
        if folder.is_dir():
            ids.update(p.name for p in folder.iterdir() if p.is_dir())
    ids.update(p.stem for p in (ROOT / "atlas").glob("*.json"))
    return sorted(ids)


class NoWorkSpecificBranchesTest(TestCase):
    def test_engine_and_reader_do_not_branch_on_work_ids_or_author_names(self):
        ids = "|".join(re.escape(i) for i in known_work_ids())
        literal = rf"[\"']({ids})[\"']"
        patterns = [
            re.compile(rf"(?:==|!=|===|!==)\s*{literal}"),
            re.compile(rf"{literal}\s*(?:==|!=|===|!==)"),
            re.compile(rf"\.get\(\s*[\"']\w+[\"']\s*,\s*{literal}\s*\)"),
            re.compile(r"李旻|Li Min|Stromberg|斯特龙伯格"),
        ]
        offenders = []
        for path in sorted([*ROOT.glob("engine/*.py"), *ROOT.glob("reader/*.js"), ROOT / "locus.py"]):
            rel = path.relative_to(ROOT).as_posix()
            if rel in FROZEN:
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if any(p.search(line) for p in patterns):
                    offenders.append(f"{rel}:{n}: {line.strip()[:100]}")
        self.assertEqual(offenders, [], "按作品或作者写死的分支：\n" + "\n".join(offenders))


class NoteShapesFromOtherFieldsTest(TestCase):
    def parse(self, slug, name):
        return wiki.parse_section_note((FIXTURES / slug / "sections" / name).read_text(encoding="utf-8"), name)

    def test_technical_note_keeps_narrative_reader_notes_blockquotes_and_unknown_headings(self):
        note = self.parse("fx-technical", "s01.md")
        self.assertIn("window distortion", note["narrative"])
        self.assertIn("chapel", note["readerNotes"])
        self.assertTrue(any(q.get("form") == "blockquote" and "T ln N" in q["quote"] for q in note["quotations"]))
        self.assertEqual([o["heading"] for o in note["other"]], ["Measurement notes"])
        self.assertIn("1.0 s earlier", note["other"][0]["text"])

    def test_drawing_note_in_chinese_keeps_narrative_and_dimensions(self):
        note = self.parse("fx-drawing", "d01.md")
        self.assertIn("轴向模态", note["narrative"])
        self.assertIn("9.3 Hz", note["readerNotes"])
        self.assertEqual([o["heading"] for o in note["other"]], ["尺寸读数"])

    def test_humanities_note_separates_reader_analysis_from_the_work(self):
        note = self.parse("fx-humanities", "ch01-s01.md")
        self.assertIn("礼器形制", note["narrative"])
        self.assertIn("两家", note["readerNotes"])
        self.assertNotIn("两家", note["narrative"])
        self.assertEqual([o["heading"] for o in note["other"]], ["页级覆盖"])


class FolioAcrossDomainsTest(TestCase):
    def build(self, slug):
        with mock.patch.object(folio, "archive_dirs", return_value={slug: FIXTURES / slug}):
            folio._build.cache_clear()
            return folio.build(slug)

    def test_every_fixture_builds_with_line_locators_and_tagged_note_passages(self):
        for slug in ("fx-technical", "fx-drawing", "fx-humanities"):
            with self.subTest(fixture=slug):
                work = self.build(slug)
                self.assertEqual(work["sourceStatus"], "text-only")
                refs = list(work["references"].values())
                sources = [r for r in refs if r["kind"] == "source"]
                self.assertTrue(sources and all(r["locator"].startswith("原文 L") for r in sources))
                notes = [r for r in refs if r["kind"] == "note"]
                bare = [r for r in notes if r.get("headingOnly")]
                self.assertTrue(bare, "bare headings are tagged")
                self.assertTrue(all(re.match(r"^\s{0,3}#{1,6}\s", r["text"]) and "\n" not in r["text"] for r in bare))
                readers = [r for r in notes if r.get("layer") == "reader"]
                self.assertTrue(readers, "the reader's own analysis is tagged as the reader layer")

    def test_annotations_do_not_change_the_fingerprint(self):
        work = self.build("fx-technical")
        stripped = folio._fingerprint_view(work)
        self.assertTrue(all(not set(folio.DERIVED_KEYS) & set(r) for r in stripped["references"].values()))
        self.assertTrue(any(set(folio.DERIVED_KEYS) & set(r) for r in work["references"].values()))

    def test_composer_skips_bare_headings_and_labels_reader_layer(self):
        slug = "fx-humanities"
        work = self.build(slug)
        with mock.patch.object(composition.folio, "build", return_value=work):
            book = composition.Book(slug)
        notes = book.notes()
        self.assertTrue(notes)
        self.assertTrue(all(not book.refs[r].get("headingOnly") for r in notes))
        reader = [r for r in notes if book.refs[r].get("layer") == "reader"]
        self.assertTrue(reader)
        self.assertIn(" reader ", book.line(reader[0]).splitlines()[0])


class ReaderLayerIsNeverRaisedTest(TestCase):
    def build(self, slug):
        with mock.patch.object(folio, "archive_dirs", return_value={slug: FIXTURES / slug}):
            folio._build.cache_clear()
            return folio.build(slug)

    def test_subheadings_inside_reader_analysis_stay_reader_and_mixed_passages_are_marked(self):
        refs = [r for r in self.build("fx-humanities")["references"].values()
                if r["kind"] == "note" and "ch01-s02" in r["sectionIds"]]
        guess = next(r for r in refs if "我推测其用途不同" in r["text"])
        self.assertEqual(guess.get("layer"), "reader")
        self.assertEqual(guess.get("mixedLayers"), ["note", "reader"])
        sub = next(r for r in refs if r["text"].strip() == "### 创作构想")
        self.assertTrue(sub.get("headingOnly"))
        self.assertEqual(sub.get("layer"), "reader")
        narrative = next(r for r in refs if "作者把礼器与日用器分开讨论" in r["text"])
        self.assertNotIn("layer", narrative)

    def test_code_fences_do_not_reset_heading_context(self):
        refs = [r for r in self.build("fx-technical")["references"].values()
                if r["kind"] == "note" and "s03" in r["sectionIds"]]
        after = next(r for r in refs if "our own choice" in r["text"])
        self.assertEqual(after.get("layer"), "reader")
        code = next(r for r in refs if "log(sweep)" in r["text"])
        self.assertEqual(code.get("layer"), "reader")
        self.assertFalse(code.get("headingOnly"))
        note = wiki.parse_section_note((FIXTURES / "fx-technical" / "sections" / "s03.md").read_text(), "s03")
        self.assertEqual(note["narrative"], "")
        self.assertIn("our own choice", note["readerNotes"])

    def test_rival_readings_are_checked_for_raised_layers(self):
        source = (ROOT / "engine" / "composition.py").read_text(encoding="utf-8")
        self.assertIn('f["references"], "rivalReadings"', source)

    def test_real_exhibits_do_not_show_reader_analysis_as_source(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        script = Path(__file__).resolve().parent / "js" / "render_layers.mjs"
        out = subprocess.run([node, str(script), str(ROOT / "reader" / "exhibits.js")],
                             capture_output=True, text=True, check=True)
        shown = json.loads(out.stdout)
        self.assertEqual(shown["assemblageAnchorReader"][0], "reader")
        self.assertEqual(shown["negativeGapReader"], ["reader"])
        self.assertEqual(shown["assemblageAnchorSource"], ["source"])

    def test_backend_rejects_items_that_raise_their_own_layer(self):
        references = {"s1": {"kind": "source"}, "n1": {"kind": "note"}, "r1": {"kind": "note", "layer": "reader"}}
        visual_conception.check_layer_claims({"a": {"epistemicKind": "source", "refs": ["s1", "n1"]}}, references)
        visual_conception.check_layer_claims({"a": {"voice": "editor", "refs": ["r1"]}}, references)
        with self.assertRaisesRegex(ValueError, "没有原文"):
            visual_conception.check_layer_claims({"a": {"epistemicKind": "source", "ref": "n1"}}, references)
        with self.assertRaisesRegex(ValueError, "读者自己的分析"):
            visual_conception.check_layer_claims({"p": [{"voice": "note", "refs": ["r1"]}]}, references)

    def test_frontend_shows_the_cited_layer_not_the_claimed_one(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        source = (ROOT / "reader" / "epistemic.js").read_text(encoding="utf-8")
        self.assertIn("const layer = ref.layer || normalizeLayer(ref.kind);", source)
        self.assertNotIn("epistemicKind: p.ref.kind", source)
        with tempfile.TemporaryDirectory() as folder:
            module = Path(folder) / "epistemic.mjs"
            module.write_text(source, encoding="utf-8")
            script = """
import { claimedLayer } from %s;
const refs = { s1: { kind: "source" }, n1: { kind: "note" }, r1: { kind: "note", layer: "reader" } };
const resolver = { resolveRef: (t) => (refs[t] ? { ref: refs[t] } : null) };
console.log(JSON.stringify([
  claimedLayer("source", ["n1"], resolver),
  claimedLayer("source", ["r1"], resolver),
  claimedLayer("note", ["r1"], resolver),
  claimedLayer("source", ["s1", "n1"], resolver),
  claimedLayer("editor", ["r1"], resolver),
  claimedLayer("source", ["n1"], null),
]));
""" % json.dumps(module.as_uri())
            out = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(out.stdout), ["note", "reader", "reader", "source", "editor", "source"])


class DiagramGenerationIsGatedTest(TestCase):
    def test_backend_refuses_unregistered_works_before_any_generation(self):
        from engine import atlas, diagrams
        with mock.patch.object(atlas, "current", return_value={"id": "music", "book": "x"}), \
                mock.patch.object(diagrams, "call", side_effect=AssertionError("model must not be called")):
            with self.assertRaisesRegex(ValueError, "未登记图读"):
                diagrams.start({"id": "music", "release": "r", "section": "ch01-s01"}, mock.Mock())
        self.assertIn("diagram", atlas.features("memory"))
        self.assertNotIn("diagram", atlas.features("music"))


class RelabelTest(TestCase):
    def test_lowers_unsupported_labels_and_leaves_everything_else(self):
        from engine import relabel
        content = {"parts": [{"paragraphs": [{"text": "t", "voice": "source", "refs": ["n1"]},
                                             {"text": "u", "voice": "source", "refs": ["s1", "n1"]}]}],
                   "landscape": {"nodes": [{"label": "a", "epistemicKind": "note", "refs": ["r1"]}]}}
        references = {"s1": {"kind": "source"}, "n1": {"kind": "note"}, "r1": {"kind": "note", "layer": "reader"}}
        changes = []
        relabel._walk(content, references, "c", changes)
        self.assertEqual([(c["from"], c["to"]) for c in changes], [("source", "note"), ("note", "reader")])
        self.assertEqual(content["parts"][0]["paragraphs"][1]["voice"], "source")
        visual_conception.check_layer_claims(content, references)


if __name__ == "__main__":
    main()
