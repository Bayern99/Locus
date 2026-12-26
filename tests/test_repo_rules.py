from pathlib import Path
import re
import subprocess
import sys
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ALLOWED = re.compile(r"^(engine/[^/]+\.py|tests/.+|\.agents/skills/locus/(?:SKILL|references/(?:reading|kernel|workflow))\.md|locus\.py|README(?:\.en)?\.md|AGENTS\.md|CHANGELOG\.md"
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

    def test_single_locus_entry_links_to_local_guides(self):
        skills = ROOT / ".agents/skills"
        entry = skills / "locus/SKILL.md"
        self.assertEqual([ROOT / f for f in tracked() if f.startswith(".agents/skills/") and f.endswith("/SKILL.md")], [entry])
        guides = [entry.parent / "references" / f"{name}.md" for name in ("reading", "kernel", "workflow")]
        links = entry.read_text(encoding="utf-8")
        for guide in guides:
            self.assertIn(f"]({guide.relative_to(entry.parent).as_posix()})", links)
        for page in [entry, *guides]:
            body = page.read_text(encoding="utf-8")
            self.assertNotIn("/Users/", body, str(page))
            for link in re.findall(r"\]\(([^)]+\.md)\)", body):
                if "://" not in link:
                    target = (page.parent / link).resolve()
                    self.assertTrue(target.is_relative_to(entry.parent.resolve()) and target.is_file(), link)

    def test_version_is_a_date_and_matches_the_changelog(self):
        import locus
        m = re.fullmatch(r"(\d{2})\.(\d{2})(\d{2})\.([1-9]\d*)", locus.VERSION)
        self.assertTrue(m, "版本号写成 YY.MMDD.R，R 从 1 起")
        from datetime import date
        date(2000 + int(m[1]), int(m[2]), int(m[3]))
        first = re.search(r"^## (v\S+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
        self.assertTrue(first, "CHANGELOG.md 要有 ## vYY.MMDD.R 条目")
        self.assertEqual(first[1], "v" + locus.VERSION, "CHANGELOG 最上面一条要和 locus.VERSION 一致")


if __name__ == "__main__":
    main()
