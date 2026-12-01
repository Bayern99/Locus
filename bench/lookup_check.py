"""Checks the five frozen follow-up questions. Each call is a new, fully timed process."""
from pathlib import Path
import json
import subprocess
import sys
import time

BASE=Path(__file__).resolve().parent
plan=json.loads((Path(sys.argv[1]) if len(sys.argv)>1 else BASE/"lookup-plan.json").read_text())
rows=[]
for question,target,evidence in plan["tasks"]:
    start=time.perf_counter()
    proc=subprocess.run([sys.executable,str(BASE.parent/"palace.py"),"lookup",plan["topic"],question,"--limit",str(plan["maxPlaces"])],
                        text=True,capture_output=True,check=True)
    elapsed=time.perf_counter()-start
    result=json.loads(proc.stdout)
    selected=[p["id"] for p in result["places"]]
    records={e["id"]:e for e in result["evidence"]}
    key=records.get(evidence,{})
    source_ids={s["id"] for s in result["sources"]}
    closure=all(set(e["dependsOn"])<=records.keys() and e["source"] in source_ids for e in records.values())
    scored=(target in selected and closure and bool(key.get("locator") and key.get("links"))) if target else not selected
    rows.append({"question":question,"target":target,"returned":selected,"expectedRecord":evidence,
                 "allParentsPresent":closure,"bytes":len(proc.stdout.encode()),"passed":scored,"elapsed_ms":round(elapsed*1000,2)})
print(json.dumps({"release":result["release"],"human":False,"rows":rows},ensure_ascii=False,indent=2))
