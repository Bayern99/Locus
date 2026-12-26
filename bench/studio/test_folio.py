"""Archive source fidelity checks (folio stable IDs and fingerprints)."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engine import folio
from engine.releases import write_json


class FolioTest(TestCase):
    def test_existing_archives_preserve_close_reading_and_atlas_pages(self):
        for work_id, total in (("music", 42), ("memory", 105)):
            with self.subTest(work=work_id):
                work = folio.build(work_id)
                self.assertEqual(work["sourceStatus"], "verified-original")
                self.assertEqual(len(work["sections"]), total)
                self.assertTrue(all(section.get("noteIds") for section in work["sections"]))
                self.assertTrue(any(r["kind"] == "synthesis" for r in work["references"].values()))

    def test_note_only_v1_distinguishes_notes_from_source(self):
        work = folio.build("explorable-interactive-media")
        kinds = {ref["kind"] for ref in work["references"].values()}
        self.assertEqual(work["sourceStatus"], "notes-only")
        self.assertNotIn("source", kinds)
        self.assertIn("note", kinds)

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


if __name__ == "__main__":
    main()
