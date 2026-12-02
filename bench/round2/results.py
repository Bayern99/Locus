"""Summarize raw matched model calls and verify both source-selection freezes."""
from pathlib import Path
from hashlib import sha256
import json
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

def load(path):
    return json.loads(path.read_text())

def verify():
    first=load(HERE/"freeze.json")
    last=load(HERE/"selection-freeze.json")
    with zipfile.ZipFile(HERE/'frozen-core.zip') as f:
        for filename,expected in first["files"].items():
            original=f.read(filename) if filename in f.namelist() else (ROOT/filename).read_bytes()
            assert sha256(original).hexdigest()==expected,filename
    for filename,expected in last["files"].items():
        assert sha256((ROOT/filename).read_bytes()).hexdigest()==expected,filename
    assert sha256((HERE/'cases/sealed.json').read_bytes()).hexdigest()==first["holdoutSeal"]
    assert sha256((HERE/'cases/retrieval.json').read_bytes()).hexdigest()==last["retrievalSeal"]

def cost(telemetries):
    keys=['input_tokens','cached_input_tokens','output_tokens']
    return dict(seconds=round(sum(t["elapsedSeconds"] for t in telemetries),3),
                **{k:sum(t["usage"][k] for t in telemetries) for k in keys},
                money=None,models=sorted({t['model'] for t in telemetries}),effort=sorted({t['effort'] for t in telemetries}))

def compare(case,topic,proposals):
    steps={}
    old=[]
    new=[]
    for stage,ident in proposals.items():
        path=ROOT/'topics'/topic/'proposals'/ident
        original=load(HERE/'assisted'/case/(stage+'-telemetry.json'))
        run=load(path/'attempts/1.json')
        assert original['ok'] and run['telemetry']['ok']
        old.append(original)
        new.append(run['telemetry'])
        old_topic=load(HERE/'assisted'/case/(stage+'-topic.json'))
        steps[stage]=dict(before=original["elapsedSeconds"],after=run['telemetry']['elapsedSeconds'],
                          beforeGate=original['frozenCheck']['passed'],afterGate=run.get('acceptedByChecks',False),
                          firstError=run.get('error'),beforeLandmarks=[p['landmark'] for p in old_topic['places']],
                          afterLandmarks=[p['landmark'] for p in run['answer']['claims']])
    return dict(steps=steps,before=cost(old),after=cost(new),matchedTimeRatio=round(cost(old)['seconds']/cost(new)['seconds'],3))

def results():
    verify()
    dev=compare('dev','taosi-setting',dict(initial="7830f36ad39743",addition="91f29af7d17d44",withdrawal="6c9ee913b0264d"))
    held=compare('held','held-bells',dict(initial="6d54f337e7454b",addition="b40807540d7645"))
    repair=load(ROOT/"topics/held-bells/proposals/24ac2348418e44/attempts/1.json")
    followup=cost([repair['telemetry']])
    rank=load(HERE/'ranking.json')
    unseen={arm:{"hit":sum(len(x["key"])-len(x["missing"]) for x in r["heldOut"]),
                 "all":sum(len(x["key"]) for x in r["heldOut"]),
                 "completeQuestions":sum(not x["missing"] for x in r["heldOut"])}
            for arm,r in rank.items()}
    return {"humanLearning":None,"dev":dev,"held":held,"postHocReviewPropagation":followup,
            "allBellCallsSeconds":round(held['after']['seconds']+followup['seconds'],3),"extraRetrievalHeldOut":unseen}

if __name__=="__main__":
    print(json.dumps(results(),ensure_ascii=False,indent=2))
