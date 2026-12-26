"""Tests for Locus multi-project config, env isolation, branding, and detached-exemplar fallback."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import catalog, config


def _write_checkpoint(archive_dir, *, title="Sample", path_or_url="source.md", fmt="markdown"):
    archive_dir.mkdir(parents=True, exist_ok=True)
    (archive_dir / "checkpoint.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "source": {
                    "source_id": "sha256:" + "0" * 64,
                    "title": title,
                    "format": fmt,
                    "path_or_url": path_or_url,
                },
                "reading_plan": {
                    "section_order": [
                        {"section_id": "s01", "status": "read", "heading_path": "Intro", "source_span": "L1-L2"}
                    ]
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


class LocusConfigTest(TestCase):
    def setUp(self):
        config.reset()
        self.addCleanup(config.reset)

    def test_project_discovery_ignores_home_parent_deep_reading(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            fake_home = root / "Locus"
            fake_home.mkdir()

            # Unrelated OCR directory at HOME.parent / "deep-reading" must never be auto-scanned.
            unrelated = root / "deep-reading"
            _write_checkpoint(unrelated / "decoy-ocr", title="Decoy OCR")

            proj_a = root / "proj-a"
            proj_a.mkdir()
            (proj_a / ".locus.json").write_text(
                json.dumps({"name": "proj-a", "readings": ["custom-readings"], "sources": ["custom-sources"]}),
                encoding="utf-8",
            )
            _write_checkpoint(proj_a / "custom-readings" / "book-a", title="Book A", path_or_url="book-a.pdf", fmt="pdf")
            (proj_a / "custom-sources").mkdir()
            (proj_a / "custom-sources" / "book-a.pdf").write_bytes(b"%PDF-1.4\n")

            proj_b = root / "proj-b"
            proj_b.mkdir()
            _write_checkpoint(
                proj_b / "deep-reading" / "book-b",
                title="Book B",
                path_or_url="research/book-b.pdf",
                fmt="pdf",
            )
            (proj_b / "research").mkdir()
            (proj_b / "research" / "book-b.pdf").write_bytes(b"%PDF-1.4\n")

            reg_a = config.register_project(proj_a, fake_home)
            reg_a_dup = config.register_project(proj_a, fake_home)
            reg_b = config.register_project(proj_b, fake_home, init_manifest=True)

            self.assertFalse(reg_a["manifestCreated"])
            self.assertTrue(reg_b["manifestCreated"])
            self.assertTrue((proj_b / ".locus.json").is_file())
            local_data = json.loads((fake_home / "locus.local.json").read_text(encoding="utf-8"))
            self.assertEqual(len(local_data["projects"]), 2)
            self.assertEqual(reg_a_dup["project"], reg_a["project"])

            clean_env = {
                k: v
                for k, v in os.environ.items()
                if not k.startswith(("LOCUS_", "PALACE_"))
            }
            with mock.patch.dict("os.environ", clean_env, clear=True), mock.patch.object(catalog, "HOME", fake_home):
                roots = catalog.roots()
                self.assertNotIn(unrelated.resolve(), roots)
                self.assertIn((proj_a / "custom-readings").resolve(), roots)
                self.assertIn((proj_b / "deep-reading").resolve(), roots)

                dirs = catalog.archive_dirs()
                self.assertNotIn("decoy-ocr", dirs)
                self.assertIn("book-a", dirs)
                self.assertIn("book-b", dirs)

                self.assertEqual(
                    catalog.Archive(dirs["book-a"]).original(),
                    (proj_a / "custom-sources" / "book-a.pdf").resolve(),
                )
                self.assertEqual(
                    catalog.Archive(dirs["book-b"]).original(),
                    (proj_b / "research" / "book-b.pdf").resolve(),
                )

                # Non-existent absolute path_or_url from another machine must resolve via source_roots.
                _write_checkpoint(
                    proj_b / "deep-reading" / "book-c",
                    title="Book C",
                    path_or_url="/nonexistent/host/research/sample.pdf",
                    fmt="pdf",
                )
                (proj_b / "research" / "sample.pdf").write_bytes(b"%PDF-1.4\n")
                dirs = catalog.archive_dirs()
                self.assertEqual(
                    catalog.Archive(dirs["book-c"]).original(),
                    (proj_b / "research" / "sample.pdf").resolve(),
                )

                status = config.project_status(fake_home)
                self.assertEqual(status["archivesCount"], 3)
                self.assertEqual(len(status["projects"]), 2)
                self.assertEqual(status["localConfig"], str((fake_home / "locus.local.json").resolve()))

    def test_locus_readings_and_cli_overrides_isolate_roots(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            fake_home = root / "Locus"
            fake_home.mkdir()

            proj_local = root / "proj-local"
            proj_local.mkdir()
            _write_checkpoint(proj_local / "deep-reading" / "local-book", title="Local")
            config.register_project(proj_local, fake_home)

            isolated = root / "isolated"
            _write_checkpoint(isolated / "env-book", title="Env")

            cli_dir = root / "cli-dir"
            _write_checkpoint(cli_dir / "cli-book", title="CLI")

            env_patch = {
                k: v
                for k, v in os.environ.items()
                if not k.startswith(("LOCUS_", "PALACE_"))
            }
            env_patch["LOCUS_READINGS"] = str(isolated)
            env_patch["PALACE_MODEL"] = "legacy-model"
            env_patch["LOCUS_MODEL"] = "locus-model"

            with mock.patch.dict("os.environ", env_patch, clear=True), mock.patch.object(catalog, "HOME", fake_home):
                self.assertEqual(config.env("LOCUS_MODEL", "PALACE_MODEL", "default"), "locus-model")
                dirs = catalog.archive_dirs()
                self.assertEqual(set(dirs), {"env-book"})

                config.configure(readings=[str(cli_dir)])
                cli_dirs = catalog.archive_dirs()
                self.assertEqual(set(cli_dirs), {"cli-book"})

                config.reset()
                self.assertEqual(set(catalog.archive_dirs()), {"env-book"})


if __name__ == "__main__":
    main()
