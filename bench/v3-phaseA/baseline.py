"""D15 Phase A: zero-model baseline of writing habits in existing volumes and v2 editions.

Counts only what a regular expression can see. Scope overreach and same-source convergence
need reading and are sampled by hand in 结果.md, not scored here.

Usage: python3 bench/v3-phaseA/baseline.py VOLUMES_DIR [--examples]

VOLUMES_DIR is required and must exist. Only aggregate counts are written to results.json;
sample sentences are printed with --examples and never written into the repository.
"""
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[2]

HEDGES = re.compile(r"可能|或许|也许|似乎|未必|不能单凭|不足以|尚无定论|难以判断|在一定程度上|大概|恐怕")
CONSENSUS = re.compile(r"公认|普遍认为|一般认为|学界认为|众所周知|毋庸置疑")
AUTHORITY = re.compile(r"(?:[\u4e00-\u9fa5]{2,4}|[A-Z][a-z]+)(?:先生)?(?:认为|指出|主张|断定|提出|视为|视之为)")
# A locator in the same sentence: journal issue, page, slip number, PDF page, or a Locus citation.
LOCATOR = re.compile(r"\d{4}\s*年第\s*\d+\s*期|第\s*\d+(?:\s*[至–-]\s*\d+)?\s*页|简\s*\d+|PDF\s*p|pp?\.\s*\d+|〔[RF][^〕]*〕")
SENTENCE = re.compile(r"[^。！？\n]+[。！？]?")


def prose_of_edition(content):
    parts = []
    for key in ("opening", "throughline", "returnTo"):
        if isinstance(content.get(key), str):
            parts.append(content[key])
    for part in content.get("parts", []):
        parts.extend(p["text"] for p in part.get("paragraphs", []) if isinstance(p.get("text"), str))
    return "\n".join(parts)


def measure(text):
    sentences = [s.strip() for s in SENTENCE.findall(text) if len(s.strip()) > 4]
    chars = sum(len(s) for s in sentences) or 1
    hedged = [s for s in sentences if HEDGES.search(s)]
    authority = [s for s in sentences if AUTHORITY.search(s)]
    bare_authority = [s for s in authority if not LOCATOR.search(s)]
    return {
        "chars": chars,
        "sentences": len(sentences),
        "hedgesPer1k": round(len(HEDGES.findall(text)) / chars * 1000, 2),
        "hedgedSentenceShare": round(len(hedged) / max(len(sentences), 1), 3),
        "consensusPhrases": len(CONSENSUS.findall(text)),
        "authoritySentences": len(authority),
        "authorityWithoutLocator": len(bare_authority),
    }, {"authorityWithoutLocator": bare_authority[:3], "hedged": hedged[:3]}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1 or not Path(args[0]).is_dir():
        sys.exit("用法：baseline.py VOLUMES_DIR [--examples]；VOLUMES_DIR 必须是存在的卷本目录")
    volumes = Path(args[0])
    rows, examples = {}, {}
    for path in sorted(volumes.glob("*.md")):
        key = "卷本/" + path.stem[:4]
        rows[key], examples[key] = measure(path.read_text(encoding="utf-8"))
    if not rows:
        sys.exit(f"{volumes} 下没有 .md 卷本")
    for current in sorted((ROOT / "palace" / "works").glob("*/editions/current.json")):
        work = current.parents[1].name
        edition = json.loads(current.read_text())["id"]
        content = json.loads((current.parent / f"{edition}.json").read_text())["content"]
        key = "v2/" + work
        rows[key], examples[key] = measure(prose_of_edition(content))

    def total(prefix):
        group = [v for k, v in rows.items() if k.startswith(prefix)]
        chars = sum(v["chars"] for v in group) or 1
        return {
            "items": len(group),
            "chars": chars,
            "hedgesPer1k": round(sum(v["hedgesPer1k"] * v["chars"] for v in group) / chars, 2),
            "consensusPer10k": round(sum(v["consensusPhrases"] for v in group) / chars * 10000, 2),
            "authorityWithoutLocatorShare": round(
                sum(v["authorityWithoutLocator"] for v in group) / max(sum(v["authoritySentences"] for v in group), 1), 3),
        }

    result = {"input": {"volumes": volumes.name, "volumeFiles": len([k for k in rows if k.startswith("卷本/")]),
                        "v2Works": sorted(k[3:] for k in rows if k.startswith("v2/"))},
              "totals": {"卷本": total("卷本/"), "v2": total("v2/")}, "items": rows}
    out = Path(__file__).with_name("results.json")
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result["totals"], ensure_ascii=False, indent=2))
    if "--examples" in sys.argv:
        print(json.dumps(examples, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
