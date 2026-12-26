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
ALLOWED = re.compile(r"^(engine/[^/]+\.py|tests/.+|\.agents/skills/[^/]+/SKILL\.md|locus\.py|README\.md|AGENTS\.md"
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


if __name__ == "__main__":
    main()
