"""Repository rules that used to live only in AGENTS.md prose. Each one is a check now."""
from pathlib import Path
import re
import subprocess
import sys
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# Browser storage keys hold people's own records; renaming one loses them.
STORAGE_PREFIXES = ("reading-palace/1/", "edition:", "palace-reference:", "palace-studio-notes-",
                    "palace/reason-trial/", "inquiry/")
APP_ID = "deep-reading-palace-v1"
PRIVATE = re.compile(r"(^|/)(locus\.local\.json|palace/personal/|\.cache/|deep-reading/)|\.(pdf|epub|zip)$", re.I)


def tracked():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


class RepoRulesTest(TestCase):
    def test_private_and_raw_material_is_never_tracked(self):
        bad = [p for p in tracked() if PRIVATE.search(p)]
        self.assertEqual(bad, [], "local config, personal records, caches, archives and original PDFs stay out of Git")

    def test_app_id_is_unchanged(self):
        from engine import service
        self.assertEqual(service.APP_ID, APP_ID)

    def test_storage_keys_keep_their_prefixes(self):
        literal = re.compile(r"localStorage\.(?:getItem|setItem|removeItem)\(\s*([`'\"])([^`'\"]*)\1")
        found = []
        for path in list((ROOT / "reader").glob("*.js")) + list((ROOT / "web").glob("*.js")):
            for m in literal.finditer(path.read_text(encoding="utf-8")):
                key = m[2].split("${", 1)[0]
                if key:
                    found.append((path.name, key))
        odd = [(f, k) for f, k in found if not k.startswith(STORAGE_PREFIXES)]
        self.assertEqual(odd, [], "a new or renamed storage key would orphan existing records")
        code = "".join(p.read_text(encoding="utf-8") for p in list((ROOT / "reader").glob("*.js"))
                       + list((ROOT / "web").glob("*.js")) + list((ROOT / "reader").glob("*.html")))
        missing = [k for k in STORAGE_PREFIXES if k not in code]
        self.assertEqual(missing, [], "every key prefix must stay readable, at least by the export page")


if __name__ == "__main__":
    main()
