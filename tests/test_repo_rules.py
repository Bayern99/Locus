"""Repository rules that used to live only in AGENTS.md prose. Each one is a check now."""
from pathlib import Path
import re
import subprocess
import sys
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# The repository holds the kernel, its Skills and its tests. Reading data, quoted source text and
# generated outputs live in the research projects that Locus mounts, never here.
ALLOWED = re.compile(r"^(engine/[^/]+\.py|tests/.+|\.agents/skills/[^/]+/SKILL\.md|locus\.py|README\.md|AGENTS\.md|CHANGELOG\.md"
                     r"|\.gitignore|locus\.example\.json)$")
PRIVATE = re.compile(r"(^|/)(locus\.local\.json|palace/personal/|\.cache/|deep-reading/)|\.(pdf|epub|zip)$", re.I)


def tracked():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


class RepoRulesTest(TestCase):
    def test_private_and_raw_material_is_never_tracked(self):
        bad = [p for p in tracked() if PRIVATE.search(p)]
        self.assertEqual(bad, [], "local config, personal records, caches, archives and original PDFs stay out of Git")

    def test_only_kernel_skills_and_tests_are_tracked(self):
        extra = [p for p in tracked() if not ALLOWED.match(p)]
        self.assertEqual(extra, [], "data, quoted source text and outputs belong in mounted research projects")

    def test_version_is_a_date_and_matches_the_changelog(self):
        import locus
        m = re.fullmatch(r"(\d{2})\.(\d{2})(\d{2})\.([1-9]\d*)", locus.VERSION)
        self.assertTrue(m, "版本号写成 YY.MMDD.R，R 从 1 起")
        from datetime import date
        date(2000 + int(m[1]), int(m[2]), int(m[3]))  # raises if the date does not exist
        first = re.search(r"^## (v\S+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
        self.assertTrue(first, "CHANGELOG.md 要有 ## vYY.MMDD.R 条目")
        self.assertEqual(first[1], "v" + locus.VERSION, "CHANGELOG 最上面一条要和 locus.VERSION 一致")


if __name__ == "__main__":
    main()
