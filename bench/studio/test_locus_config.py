"""Tests for Locus multi-project config, env isolation, branding, and detached-exemplar fallback."""
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import threading
from http.server import ThreadingHTTPServer
from unittest import TestCase, main, mock
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engine import catalog, composition, config, monograph, notebook, reader, releases, wiki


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
            (fake_home / "palace" / "readings").mkdir(parents=True)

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
            (fake_home / "palace" / "readings").mkdir(parents=True)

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

                topics_dir = root / "custom-topics"
                with mock.patch.dict("os.environ", {"LOCUS_TOPICS": str(topics_dir)}):
                    self.assertEqual(releases.topic_root(), topics_dir.resolve())

    def test_detached_exemplar_load_and_wiki_fallback(self):
        with TemporaryDirectory() as empty_dir, mock.patch.dict(
            "os.environ", {"LOCUS_READINGS": empty_dir, "PALACE_READINGS": ""}, clear=False
        ):
            dirs = catalog.archive_dirs()
            self.assertNotIn("social-memory-state-formation", dirs)
            self.assertNotIn("music-political-authority-early-china-japan", dirs)
            self.assertIn("luchai", dirs)

            for work_id in ("memory", "music"):
                with self.subTest(work=work_id):
                    view = composition.load(work_id)
                    self.assertEqual(view["book"]["sourceStatus"], "detached-exemplar")
                    self.assertIs(view["stale"], False)
                    self.assertIsNotNone(view["edition"])
                    self.assertEqual(view["book"]["fingerprint"], view["edition"]["content"]["fingerprint"])
                    self.assertTrue(view["book"]["sections"])
                    self.assertTrue(view["book"]["chapters"])
                    self.assertTrue(view["book"]["references"])
                    self.assertTrue(view["lenses"])
                    self.assertTrue(view["companions"])
                    nb = notebook.build(view["book"], view["edition"])
                    self.assertTrue(nb["entries"])
                    mono = monograph.open_monograph(work_id)
                    self.assertEqual(mono["id"], work_id)

            # Synthesize minimal work dict when wiki.json is absent on disk (fresh clone state).
            works_copy = Path(empty_dir) / "works"
            shutil.copytree(
                catalog.HOME / "palace" / "works" / "memory",
                works_copy / "memory",
                ignore=shutil.ignore_patterns("wiki.json"),
            )
            with mock.patch.object(wiki, "WORKS_DIR", works_copy):
                synthesized = wiki.load_work("memory")
                self.assertEqual(synthesized["id"], "memory")
                self.assertEqual(synthesized["sourceStatus"], "detached-exemplar")
                self.assertTrue(synthesized["arguments"])

    def test_reader_branding_health_and_detached_http_endpoints(self):
        topic = {
            "id": "taosi",
            "title": "陶寺",
            "question": "问题",
            "sources": [],
            "places": [],
            "evidence": [],
            "changes": [],
        }
        html = reader.ordinary(topic, "v1", True)
        self.assertIn("<title>Locus</title>", html)
        self.assertIn('aria-label="Locus，返回当前专题"', html)
        self.assertIn("<span>Locus</span>", html)
        self.assertNotIn("<title>记忆宫殿</title>", html)
        self.assertIn("<title>记忆宫殿</title>", (catalog.HOME / "web" / "index.html").read_text(encoding="utf-8"))

        with TemporaryDirectory() as empty_dir, mock.patch.dict(
            "os.environ", {"LOCUS_READINGS": empty_dir, "PALACE_READINGS": ""}, clear=False
        ):
            server = ThreadingHTTPServer(("127.0.0.1", 0), reader.Reader)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urllib.request.urlopen(base + "/health", timeout=2) as resp:
                    health = json.load(resp)
                    self.assertEqual(health["product"], "Locus")
                with urllib.request.urlopen(base + "/api/studio/edition?id=memory", timeout=2) as resp:
                    edition_payload = json.load(resp)
                    self.assertEqual(edition_payload["book"]["sourceStatus"], "detached-exemplar")
                    self.assertFalse(edition_payload["stale"])
                with urllib.request.urlopen(base + "/api/studio/monograph?id=memory", timeout=2) as resp:
                    mono_payload = json.load(resp)
                    self.assertEqual(mono_payload["id"], "memory")
                with urllib.request.urlopen(base + "/api/studio/notebook?id=memory", timeout=2) as resp:
                    nb_payload = json.load(resp)
                    self.assertEqual(nb_payload["work"], "memory")
            finally:
                server.shutdown()
                server.server_close()

    def test_find_locus_server_pids_filters_only_locus_and_palace_serve(self):
        import os
        import locus

        self_pid = os.getpid()
        sample = "\n".join(
            [
                f" 20866 /opt/homebrew/bin/Python /Users/researcher/projects/memory-palace/palace.py serve --port 8427",
                f" 96729 /opt/homebrew/bin/Python /Users/researcher/Locus/locus.py serve --port 8431",
                f" {self_pid} /opt/homebrew/bin/Python /Users/researcher/Locus/locus.py serve --port 8427",
                " 55100 grep -E (locus|palace)\\.py serve",
                " 55101 python3 -m unittest bench/studio/test_locus_config.py",
                " 55102 /usr/bin/python3 /Users/researcher/Locus/locus.py compile",
            ]
        )
        self.assertEqual(locus._find_locus_server_pids(sample), [20866, 96729])
        self.assertEqual(locus._find_locus_server_pids(sample, port=8427), [20866])
        self.assertEqual(locus._find_locus_server_pids(sample, port=8431), [96729])


if __name__ == "__main__":
    main()
