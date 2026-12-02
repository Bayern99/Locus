"""Score two frozen selectors in separate processes using the same questions and page budget."""

from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

selector = """
import sys, json, time
from engine.catalog import Archive,archive_dirs
from engine.material import discover
tasks=json.load(sys.stdin); rows=[]
for item in tasks:
    start=time.perf_counter()
    name=item['archive']
    a=Archive(archive_dirs()[name])
    selected=discover(dict(item,places=[]),{'id':name},a,5)
    elapsed=time.perf_counter()-start
    missing=sorted(set(item['pages'])-{s['page'] for s in selected})
    rows.append(dict(title=item['title'],book=name,key=item['pages'],selected=selected,
                     missing=missing,seconds=round(elapsed,3)))
print(json.dumps(rows,ensure_ascii=False))
"""


def check():
    manifest = json.loads((HERE / "selection-freeze.json").read_text())
    cases = HERE / "cases/retrieval.json"
    assert hashlib.sha256(cases.read_bytes()).hexdigest() == manifest["retrievalSeal"]
    new = json.loads(cases.read_text())
    known = []
    for spec in ["dev.json", "cases/held.json"]:
        task = json.loads((HERE / spec).read_text())
        for book, pages in {**task["initial"], **task["addition"]}.items():
            known.append(
                dict(
                    title=task["title"],
                    question=task["question"],
                    archive=book,
                    pages=pages,
                )
            )
    input_text = json.dumps(new + known)
    env = dict(os.environ, PALACE_READINGS=str(ROOT.parent / "deep-reading"))
    record = {}
    with tempfile.TemporaryDirectory() as d:
        zipfile.ZipFile(HERE / "frozen-core.zip").extractall(d)
        for arm, cwd in [("early", d), ("final", ROOT)]:
            result = subprocess.run(
                [sys.executable, "-c", selector],
                input=input_text,
                cwd=cwd,
                env=env,
                text=True,
                capture_output=True,
                check=True,
            )
            rows = json.loads(result.stdout)
            record[arm] = {"heldOut": rows[: len(new)], "development": rows[len(new) :]}
    return record


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False, indent=2))
