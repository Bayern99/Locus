"""Archive intake and source fidelity checks for Studio."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engine import atlas, catalog, folio, wiki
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
                reading = wiki.compile_curated_atlas_work(work_id)
                self.assertEqual(len(reading["sections"]), total)
                self.assertTrue(all(section["narrative"] for section in reading["sections"]))
                self.assertEqual(reading["coverage"], {"read": total})
                self.assertEqual(reading["atlas"]["edges"], atlas.load(work_id)["work"]["edges"])
                for argument in reading["arguments"]:
                    for ref in argument["refs"].values():
                        self.assertIn("doc=source.md", ref["workUrl"])
                        self.assertTrue(ref["q"].strip())

    def test_note_only_v1_distinguishes_notes_from_source(self):
        work = folio.build("explorable-interactive-media")
        kinds = {ref["kind"] for ref in work["references"].values()}
        self.assertEqual(work["sourceStatus"], "notes-only")
        self.assertNotIn("source", kinds)
        self.assertIn("note", kinds)
        reading = wiki.compile_archive(folio.archive_for(work["id"]).root)
        self.assertEqual(reading["arguments"], [])
        self.assertEqual(reading["explorables"], [])

    def test_ingest_leaves_index_unread_and_protects_original(self):
        markdown = "# Counts\n\nThe monitor registered 8 visits.\n\n```md\n## code sample\n```\n\n## Reassessment\n\nIt counted repeat visits."
        with TemporaryDirectory() as folder:
            root = Path(folder)
            fake_home = root / "project"
            palace_root = fake_home / "palace"
            readings = palace_root / "readings"
            with (
                mock.patch.dict("os.environ", {"PALACE_READINGS": str(root / "external")}),
                mock.patch.object(catalog, "HOME", fake_home),
                mock.patch.object(wiki, "PALACE_ROOT", palace_root),
                mock.patch.object(wiki, "WORKS_DIR", palace_root / "works"),
                mock.patch.object(wiki, "READINGS_DIR", readings),
                mock.patch.object(wiki, "CORPUS_PATH", palace_root / "corpus.json"),
            ):
                record = wiki.ingest_markdown("walks", "Counts", "", markdown)
                self.assertEqual(record["coverage"], {"unread": 2})
                self.assertEqual(record["claims"], [])
                self.assertEqual(record["arguments"], [])
                self.assertEqual(record["evidence"], [])
                work = folio.build("walks")
                self.assertEqual([s["title"] for s in work["sections"]], ["Counts", "Reassessment"])
                self.assertTrue(all(not ref["read"] for ref in work["references"].values()))
                self.assertTrue(any(ref["sectionIds"] == ["s02"] and ref["text"] == "It counted repeat visits."
                                    for ref in work["references"].values()))
                with self.assertRaisesRegex(ValueError, "已使用"):
                    wiki.ingest_markdown("walks", "Counts", "", "overwritten")
                self.assertEqual((readings / "walks" / "source.md").read_text(), markdown)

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
