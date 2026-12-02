"""Replay the actual model responses for the continuation; performs no model calls."""
import hashlib
from pathlib import Path
import sys
import tempfile
from threading import Lock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import reasons as r

base = Path(__file__).resolve().parent
follow = r.read_json(base / "follow.json")
rejected = r.read_json(base / "follow-rejected.json")
checked = r.read_json(base / "follow-complete.json")
extra = r.read_json(base / "follow-extension.json")
audit = checked["audit"]
report = dict(findings=audit["findings"], revision=[checked["answer"]], unresolved=audit["unresolved"])
responses = [
    (report, audit["stats"]),
    (checked["contrast"], checked["contrastStats"]),
    ({k: extra[k] for k in ("phrases", "further")}, extra["phraseStats"]),
]


def replay(prompt, model, effort, timeout, schema):
    key = hashlib.sha256(prompt.encode()).hexdigest()
    for answer, receipt in responses:
        if key == receipt["promptSha256"] and receipt["model"] == model:
            return answer.copy(), receipt
    raise ValueError("Changed input to " + model)


with tempfile.TemporaryDirectory() as tmp:
    r.CACHE = Path(tmp)
    r.generation.run = replay
    row = dict(id=checked["work"], release=checked["release"], restart=follow["key"])
    r.write_json(r.CACHE/(follow["key"]+".json"), rejected)
    assert r.status(dict(row, key=follow["key"]))["restart"]
    lock = Lock()
    job = r.start(row, lock)
    assert lock.acquire(timeout=10)
    lock.release()
    result = r.status(dict(row, **job))
    assert result.get("answer") == checked["answer"], result.get("error")
    assert result["contrast"] == checked["contrast"]
    assert result["phrases"] == extra["phrases"]
    assert result["further"] == extra["further"] and "377.12" in result["refs"]
    assert result["selection"] == checked["selection"] and result["parent"] == checked["parent"]
    assert r.read_json(r.CACHE/(follow["key"]+".json")) == rejected
    print("Retry and both parallel outputs matched all three original prompt hashes.")
