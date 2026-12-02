"""Cross-check decoded paths against independent Poppler renders of the cited book pages."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.service import live, original_for


def verify(inputs, port):
    pages = {}
    count = 0
    for name in inputs:
        probe = json.loads(name.read_text())
        assert probe["completed"], name
        topic = probe["topic"]
        for rev, run in probe["runs"].items():
            data, _ = live(topic, rev)
            items = {e["id"]:e for e in data["evidence"]}
            places = {p["id"]:p for p in data["places"]}
            for row in run["measurements"]:
                place = places[row["place"]]
                selected = [items[x["ref"]] for x in place["reasoning"]["basis"]]
                expected = sorted((e["id"],f"/page/{topic}/{e['source']}/{n}") for e in selected for n in e["pages"])
                actual = sorted((e["ref"],e["path"]) for e in row["pages"])
                assert actual == expected, (row["place"],expected,actual)
                count += len(actual)
                for ref, path in actual:
                    src = items[ref]["source"]
                    num = path.rsplit("/",1)[-1]
                    file, sha = original_for(topic,src,rev)
                    page_key = (sha,num)
                    if page_key not in pages:
                        cmd = ["pdftoppm","-f",num,"-l",num,"-scale-to","1700","-jpeg","-jpegopt","quality=87","-singlefile",str(file)]
                        fresh = subprocess.check_output(cmd)
                        pages[page_key] = {"source":src,"physicalPage":int(num),"bookSHA256":sha,
                                           "jpegSHA256":hashlib.sha256(fresh).hexdigest(),"checkedURLs":[]}
                    proof = pages[page_key]
                    url = path + "?release=" + rev
                    if url not in proof["checkedURLs"]:
                        with urlopen(f"http://127.0.0.1:{port}{url}", timeout=15) as res:
                            assert hashlib.sha256(res.read()).hexdigest() == proof["jpegSHA256"], url
                        proof["checkedURLs"].append(url)
    return {"matchedBrowserDecodes":count,"matchedPages":len(pages),"pages":list(pages.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs",type=Path,nargs="+")
    parser.add_argument("--port",type=int,default=8427)
    args = parser.parse_args()
    print(json.dumps(verify(args.inputs,args.port),ensure_ascii=False,indent=2))
