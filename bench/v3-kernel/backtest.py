"""Zero-model backtest: how much of an existing volume can the kernel locate in its source PDFs?

The volume has no 〔work:ref〕 markers, so this does not run k-verify. It asks, sentence by sentence,
what the mechanical levels could check if the volume were marked: does each quoted passage occur
verbatim in one of the given sources, do its numbers occur there, and does a printed-page citation
("第64页") map to a PDF page that holds the quote. Whether the material supports the sentence is
level 3 and is not judged here.

Usage: python3 bench/v3-kernel/backtest.py VOLUME.md SLUG [SLUG ...] [--details OUT.json]

Only aggregate counts go to stdout. Per-sentence details (which quote you wrote, where it was found)
go to --details, outside the repository by default (.cache/), because the volume is the user's text.
"""
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine import kernel  # noqa: E402

PRINTED = re.compile(r"第\s*(\d+)(?:\s*[至–-]\s*(\d+))?\s*页")
# Numbers worth checking: measurements and counts, not years or journal issue numbers.
MEASURE = re.compile(r"(\d+(?:\.\d+)?)\s*(厘米|毫米|米|支|字|个|件|弦|组|次|度)")


def pages_of(slug):
    doc = kernel.source_doc(slug)
    out = []
    for i, (a, b) in enumerate(zip(doc["pages"], doc["raw"]), 1):
        out.append(dict(slug=slug, page=i, printed=i + doc["printed"]["offset"] if doc["printed"] else None,
                        a=kernel._body(a, doc["running"]), b=kernel._body(b, doc["running"])))
    for p in out:
        p["texts"] = [p["a"], p["b"]]  # the two extraction orders are checked separately, never stitched
    # Joined neighbours catch quotes that run across a page break.
    joined = [dict(p, page=f"{p['page']}+{q['page']}", texts=[p["a"] + q["a"], p["b"] + q["b"]])
              for p, q in zip(out, out[1:])]
    return out, joined


def sentences(markdown):
    for line, _, sent in kernel._sentences(markdown):
        yield line, sent.strip()


def run(volume, slugs):
    pages, joined = [], []
    for s in slugs:
        a, b = pages_of(s)
        pages += a
        joined += b
    details, tally = [], Counter()
    for line, sent in sentences(Path(volume).read_text(encoding="utf-8")):
        row = dict(line=line, text=sent, quotes=[], numbers=[], printed=[])
        for q in (next(filter(None, g)) for g in kernel.QUOTE.findall(sent)):
            if len(kernel._norm(q)) <= kernel.TERM_CHARS:
                continue  # one- to three-character terms (音名) are names, not quotations
            found = [(f"{p['slug']}:p{p['page']}", next(filter(None, (kernel.quote_in(q, t) for t in p["texts"])), None))
                     for p in pages + joined]
            hit = [f"{ref}({how})" for ref, how in found if how]
            row["quotes"].append(dict(text=q, foundIn=hit[:3]))
            tally["quotesRelaxed"] += bool(hit) and not any(how == "exact" for _, how in found)
            tally["quotes"] += 1
            tally["quotesFound"] += bool(hit)
        for num, unit in dict.fromkeys(MEASURE.findall(sent)):
            hit = [f"{p['slug']}:p{p['page']}" for p in pages if any(num in t and unit in t for t in p["texts"])]
            row["numbers"].append(dict(text=num + unit, foundIn=hit[:3]))
            tally["numbers"] += 1
            tally["numbersFound"] += bool(hit)
        for lo, hi in PRINTED.findall(sent):
            lo, hi = int(lo), int(hi or lo)
            mapped = [f"{p['slug']}:p{p['page']}" for p in pages if p["printed"] and lo <= p["printed"] <= hi]
            row["printed"].append(dict(cited=f"{lo}" + (f"–{hi}" if hi != lo else ""), mapsTo=mapped))
            tally["printedCitations"] += 1
            tally["printedMapped"] += bool(mapped)
        tally["sentences"] += 1
        checkable = row["quotes"] or row["numbers"]
        tally["sentencesWithCheckable"] += bool(checkable)
        tally["sentencesAllFound"] += bool(checkable) and all(x["foundIn"] for x in row["quotes"] + row["numbers"])
        details.append(row)
    return dict(sources=len(slugs), sourcePages=len(pages), **tally), details


if __name__ == "__main__":
    args = sys.argv[1:]
    out = None
    if "--details" in args:
        i = args.index("--details")
        out = Path(args[i + 1])
        del args[i:i + 2]
    if len(args) < 2:
        raise SystemExit(__doc__)
    summary, details = run(args[0], args[1:])
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(details, ensure_ascii=False, indent=1), encoding="utf-8")
