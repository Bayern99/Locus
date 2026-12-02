"""Verify the held task, exact inputs in both runs, and each quotation in proposed revisions."""
import hashlib
import json
from pathlib import Path
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
sys.path.insert(0, str(APP))
from engine.catalog import Archive, archive_dirs, hash_file, pages_for, read_json


def verify():
    for filename in ("sealed.json", "before-seal.json"):
        for path, expected in read_json(HERE / filename)["sha256"].items():
            assert hash_file(HERE/path) == expected, path
    seal = read_json(HERE/"unseal.json")
    assert seal["implementation"] == hash_file(HERE.parent/"freeze.json")
    assert seal["tasks"] == hash_file(HERE/"sealed.json")
    assert seal["preChangeRun"] == hash_file(HERE/"before-seal.json")
    task = read_json(HERE/"held.json")
    topic = APP / "topics" / task["id"]
    inputs = {}
    for source, checks in read_json(HERE/"inputs.json").items():
        book = Archive(archive_dirs()[source])
        assert hash_file(book.original()) == checks["pdf"]
        for note, expected in checks["section_notes_sha256"].items():
            assert hash_file(book.root/note) == expected
        pages = pages_for(book.root/"source.md")
        for n, expected in checks["pages_sha256"].items():
            page = pages[int(n)]
            assert hashlib.sha256(page.encode()).hexdigest() == expected
            inputs[(source,int(n))] = " ".join(unicodedata.normalize("NFKC", page).split())

    results = {}
    old_dir = HERE.parent / "assisted" / "held"
    for stage, pid in (("initial", "6d54f337e7454b"), ("addition", "b40807540d7645"), ("diagnostic", "24ac2348418e44")):
        new_dir = topic / "proposals" / pid
        old_stage = "initial" if stage=="initial" else "addition"
        old = read_json(old_dir/(old_stage+"-input.json"))
        new = read_json(new_dir/"input.json")["packet"]
        expected = {k:v for k,v in inputs.items() if stage!="initial" or k[0] in task["initial"]}
        for packet in (old, new):
            assert packet["question"] == task["question"]
            assert {(e["source"], e["page"]):e["text"] for e in packet["units"]} == expected
        candidate = read_json(new_dir/"candidate.json")
        if stage=="diagnostic":
            anchors = new["approvedReadings"]
            actual = {e["id"]:e["observation"] for e in candidate["evidence"]}
            raw = {e["ref"]:e["observation"] for e in read_json(new_dir/"attempts/1.json")["answer"]["records"]}
            assert all(actual[k] == raw[k] == v for k, v in anchors.items())
        quoted = 0
        for e in candidate["evidence"]:
            text = expected[e["source"],e["pages"][0]]
            assert len(e["excerpts"]) == len(e["offsets"])
            for passage,(start,end) in zip(e["excerpts"],e["offsets"]):
                assert text[start:end] == passage
                quoted += 1
        results[stage] = {"inputPages":len(expected), "alignedQuotedSpans":quoted,
                          "basisLinks":sum(len(x["reasoning"]["basis"]) for x in candidate["places"]),
                          "candidateSha256":hash_file(new_dir/"candidate.json")}
    return results


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
