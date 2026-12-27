import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import catalog, config, folio, kernel


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class FolioTest(TestCase):
    def test_reference_ids_survive_unrelated_note_insertion(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "fixture"
            notes = archive / "sections"
            notes.mkdir(parents=True)
            write_json(archive / "checkpoint.json", {
                "schema_version": 2,
                "source": {"source_id": "stable-fixture", "title": "A work", "format": "markdown"},
                "reading_plan": {"section_order": [{"section_id": "s1", "status": "read",
                                                     "heading_path": "Opening", "source_span": "Opening"}]},
            })
            note = notes / "s1-opening.md"
            note.write_text("A statement with a precise referent.\n\nAn existing translation.\n")
            with mock.patch.object(folio, "archive_dirs", return_value={"fixture": archive}):
                before = folio.build("fixture")
                note.write_text("A note added later.\n\n" + note.read_text())
                after = folio.build("fixture")
            self.assertNotEqual(before["fingerprint"], after["fingerprint"])
            for ref_id, row in before["references"].items():
                retained = after["references"][ref_id]
                self.assertEqual(row["text"], retained["text"])
                self.assertEqual(retained["lines"][0], row["lines"][0] + 2)


class NotebookTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "book"
        root.mkdir()
        self.book = root / "notes.md"
        self.book.write_text("# 导读\n\n## 上 {#a}\n\n同一句。\n\n### 读者判断\n\n还须核对。\n\n"
                             "## 下 {#b}\n\n同一句。\n\n## 待查 {#c}\n\n尚未写完。\n")
        (root / "source.md").write_text("<!-- pdf-page: 1 -->\n原文。")
        write_json(root / "checkpoint.json", {
            "schema_version": 2, "source": {"title": "例", "source_id": "fixture:book"},
            "reading_plan": {"notebook": "notes.md", "section_order": [
                dict(section_id=sid, source_span="PDF p. 1", status=status)
                for sid, status in zip("abcd", ("read", "targeted-read", "in-progress", "read"))]}})
        patch = mock.patch.object(config, "reading_roots", return_value=[root.parent.resolve()])
        patch.start()
        self.addCleanup(patch.stop)

    def test_notebook_keeps_sections_voices_and_absolute_lines(self):
        work = folio.build("book")
        a, b, c, d = work["sections"]
        self.assertEqual(d["status"], "missing-note")
        self.assertEqual(work["coverage"]["read"], 1)
        self.assertNotIn("noteIds", c)
        self.assertNotEqual(a["noteIds"][0], b["noteIds"][0])
        self.assertEqual(work["references"][a["noteIds"][-1]]["layer"], "reader")
        ref = b["noteIds"][0]
        self.assertNotIn("layer", work["references"][ref])
        self.assertEqual(work["references"][ref]["lines"], [13, 13])
        self.book.write_text("引言\n" + self.book.read_text())
        after = folio.build("book")
        self.assertEqual(after["references"][ref]["lines"], [14, 14])
        self.assertNotEqual(work["fingerprint"], after["fingerprint"])

    def test_ambiguous_headings_and_external_notebooks_are_refused(self):
        for title in ("上 {#a}", "错 {#e}", "漏了编号"):
            self.book.write_text("## 上 {#a}\n\n甲\n\n## " + title + "\n\n乙\n")
            with self.assertRaises(ValueError):
                folio.build("book")
        self.book.unlink()
        self.book.symlink_to(self.book.parents[1] / "outside")
        with self.assertRaises(ValueError):
            folio.build("book")

    def test_resume_keeps_the_recorded_question_and_position(self):
        state = self.book.with_name("checkpoint.json")
        plan = json.loads(state.read_text())
        plan.update(progress={"next_section_id": "b"}, rolling_state={"open_question": "哪一页尚未查过？"})
        write_json(state, plan)
        overview = kernel.read("book")
        self.assertEqual(overview["next"], "b")
        self.assertEqual(overview["rollingState"], plan["rolling_state"])
        counts = [len(kernel.read("book", section=s["id"])["refs"]) for s in overview["sections"]]
        self.assertEqual([s["notes"] for s in overview["sections"]], counts)
        self.assertEqual(overview["counts"]["note"], sum(counts))

    def test_pdf_transcript_does_not_stand_in_for_an_original(self):
        state = self.book.with_name("checkpoint.json")
        source = self.book.with_name("source.md")
        plan = json.loads(state.read_text())
        plan["source"].update(format="pdf", path_or_url="source.md", fingerprint_target="source.md",
                              fingerprint_strength="strong", source_id="sha256:" + catalog.hash_file(source))
        write_json(state, plan)
        self.assertEqual(kernel.read("book", page=1)["sourceStatus"], "text-only")
        self.assertFalse(catalog.Archive(self.book.parent).descriptor()["sourcePresent"])
        with self.assertRaisesRegex(ValueError, "原件"):
            kernel.read("book", page=1, image=True)
        source.write_text("另一个版本。")
        with self.assertRaisesRegex(ValueError, "指纹"):
            kernel.read("book")

    def test_targeted_section_does_not_mark_the_next_page_read(self):
        state = self.book.with_name("checkpoint.json")
        plan = json.loads(state.read_text())
        row = plan["reading_plan"]["section_order"][1]
        row.update(source_span="PDF pp. 2-3", boundary="只核对第二页")
        self.book.with_name("source.md").write_text("<!-- pdf-page: 2 -->\n甲\n<!-- pdf-page: 3 -->\n乙")

        def pages():
            write_json(state, plan)
            return {r["page"]: r["read"] for r in folio.build("book")["references"].values()
                    if r["kind"] == "source"}

        self.assertEqual(pages(), {2: False, 3: False})
        row["read_pages"] = [2]
        self.assertEqual(pages(), {2: True, 3: False})
        self.book.write_text("## 下 {#b}\n\n### 读者判断\n")
        self.assertEqual(pages(), {2: False, 3: False})
        self.book.write_text("## 下 {#b}\n\n核过这一处。\n")
        row["read_pages"] = [4]
        with self.assertRaisesRegex(ValueError, "read_pages"):
            pages()


if __name__ == "__main__":
    main()
