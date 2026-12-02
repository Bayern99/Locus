"""Run once in fresh restricted Codex processes before unsealing. Never load reveal files."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import sys
import secrets
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from engine.catalog import read_json, hash_file
from engine.inquiries import snapshot
from engine.releases import write_json
from engine.transfer import predict

def run(task):
    key, case, d, use = task
    answer, stats = predict(d,case,use)
    write_json(HERE/"calls"/(key+".json"), stats)
    if answer is None:
        raise ValueError(stats["error"])
    name = HERE/"predictions"/(key+".json")
    write_json(name, answer)
    return key, hash_file(name)

def main():
    seal=read_json(HERE/"freeze.json")
    tasks=[]
    for key,ident in (("A","ensemble"),("B","tradition")):
        d=snapshot(ident,seal["methods"][ident])["reading"]
        path=HERE/"cases"/("cut-"+key+".json")
        assert hash_file(path)==seal["cases"][path.name]
        case=read_json(path)
        labels=list("xy")
        secrets.SystemRandom().shuffle(labels)
        for label,use in zip(labels,[True,False]):
            tasks.append((key+label,case,d,use))
    for name,h in seal["code"].items():
        assert hash_file(HERE.parents[1]/name)==h
    allocation=HERE/"allocation.json"
    if allocation.exists():
        raise ValueError("已有预测分组。复现须使用新的副本。")
    write_json(allocation,{t[0]:("method" if t[3] else "prior") for t in tasks})
    with ThreadPoolExecutor(2) as pool:
        records=dict(pool.map(run,tasks))
    write_json(HERE/"predictions-seal.json",dict(utc=datetime.now(timezone.utc).isoformat(),
               answers=records,allocation=hash_file(allocation)))
    print("sealed",records)

if __name__=="__main__":
    main()

