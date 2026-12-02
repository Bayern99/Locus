"""The same post-evidence prompt for each anonymous answer."""
from predict import HERE,ThreadPoolExecutor,read_json,hash_file,write_json,datetime,timezone
from engine.catalog import canonical
from engine.generation import run, _object

def assess(key):
    ident=key[0]
    previous=read_json(HERE/"predictions"/(key+".json"))
    cut=read_json(HERE/"cases"/("cut-"+ident+".json"))
    new=read_json(HERE/"cases"/("reveal-"+ident+".json"))
    packet=dict(cut=cut,previous=previous,
                evidence=new["evidence"],question=new["question"])
    prompt=("按 question 逐项用中文回答。previous 是你未见后续材料时的原答。"
            "只能根据给出的两轮材料，原答也可能有误。禁止使用工具。\n"+canonical(packet).decode())
    answer,stats=run(prompt,"gpt-6.2-astra","medium",420,_object(answer={"type":"string"}))
    write_json(HERE/"calls"/("revised-"+key+".json"),stats)
    if answer is None:
        raise ValueError(stats["error"])
    output=HERE/"revisions"/(key+".json")
    write_json(output,answer)
    return key,hash_file(output)

if __name__=="__main__":
    original=read_json(HERE/"predictions-seal.json")["answers"]
    for k,h in original.items():
        assert hash_file(HERE/"predictions"/(k+".json"))==h
    for k,h in read_json(HERE/"freeze.json")["cases"].items():
        if k.startswith(("cut-","reveal-")):
            assert hash_file(HERE/"cases"/k)==h
    (HERE/"revisions").mkdir(exist_ok=False)
    with ThreadPoolExecutor(2) as pool:
        result=dict(pool.map(assess,original))
    write_json(HERE/"revision-seal.json",dict(utc=datetime.now(timezone.utc).isoformat(),
              answers=result,code=hash_file(HERE/"revise.py")))
    print("sealed",result)

