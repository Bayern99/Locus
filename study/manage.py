#!/usr/bin/env python3
"""Local-only enrollment, preregistration integrity, masked scoring and analysis."""
import argparse
import csv
import hashlib
import json
import random
import secrets
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

STUDY = Path(__file__).resolve().parent
ROOT = STUDY.parent
PROTOCOL = "taosi-study-v1"
CONDITIONS = ("baseline", "text", "visual")
COHORTS = ("lookup", "criterion", "fixed")
FIELDS = [f"d{i}" for i in range(1, 7)] + ["error1", "error2"]
LOCK = STUDY / "lock.json"
BOOT = 2000

def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))

def write(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8")

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def table(path, rows, fields=None):
    rows = list(rows)
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def get_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def fresh(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=False)
    return path

def stamp_hash(rel, files):
    encoded = json.dumps({"protocol": PROTOCOL,"teachingRelease":rel,"files":files}, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()

def frozen_files(release):
    if not release or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in release):
        raise ValueError("不是有效的发布指纹。")
    files = [STUDY / name for name in ("PROTOCOL.md","DESIGN.md","index.html","app.js","style.css","manage.py","analyse.py")]
    files += sorted((STUDY/"private").glob("*")) + sorted((STUDY/"items").glob("*.json"))
    served = {".js",".css",".html",".woff2",".png",".jpg",".svg",".webp",".ico"}
    files += sorted(p for p in (ROOT/"web").rglob("*") if p.is_file() and p.suffix in served)
    files += [ROOT/"engine"/name for name in ("service.py","baseline.html")]
    published = ROOT/"topics"/"taosi"/"releases"/release
    baseline_index=ROOT/"topics"/"taosi"/"baselines"/(release+".json")
    files += [published/"topic.json",published/"manifest.json",baseline_index]
    for book in read(baseline_index)["books"].values():
        sha=book["notesSHA256"]
        if len(sha)!=64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("基线资料包指纹无效。")
        pack=baseline_index.parent/(sha+".zip")
        if digest(pack)!=sha: raise ValueError("基线资料包内容已有变动："+pack.name)
        files.append(pack)
    return {str(p.relative_to(ROOT)):digest(p) for p in files}

def verify(show=True):
    entry = read(LOCK)
    checked = frozen_files(entry["teachingRelease"])
    missing = [k for k in set(entry["files"])|set(checked) if checked.get(k) != entry["files"].get(k)]
    if missing or stamp_hash(entry["teachingRelease"],checked) != entry["digest"]:
        raise ValueError("冻结文件已有差异，结束旧轮或恢复旧版本后再开测：" + ", ".join(sorted(missing)))
    if show: print("已核对", len(checked), "份文件；学习发布", entry["teachingRelease"], "；测试版本", entry["digest"])
    return entry

def freeze(args):
    if not args.teaching_release or len(args.teaching_release)>128:
        raise ValueError("请提供已发布的教学版本指纹。")
    files=frozen_files(args.teaching_release)
    entry={"protocol":PROTOCOL,"teachingRelease":args.teaching_release,"files":files,
           "digest":stamp_hash(args.teaching_release,files),"frozenAtUtc":datetime.now(timezone.utc).isoformat()}
    if LOCK.exists():
        old=read(LOCK)
        if old["digest"]==entry["digest"]:
            return verify()
        if not args.archive:
            raise ValueError("冻结已存在。如要开启新轮，先指定 --archive 以保留整个旧版本快照。应先在旧版采集结束时归档，勿将已改文件标成旧快照。")
        archive=Path(args.archive)
        retained=archive/"study"/"lock.json"
        if not retained.is_file() or read(retained).get("digest")!=old["digest"]:
            raise ValueError("--archive 须为可复验的旧 memory-palace 目录副本。")
        for rel,h in old["files"].items():
            if not (archive/rel).is_file() or digest(archive/rel)!=h:
                raise ValueError("旧版快照校验失败："+rel)
    write(LOCK,entry);verify()

def allocate(args):
    lock=verify(False)
    if not 1 <= args.blocks <= 1000: raise ValueError("blocks 必须为 1 到 1000 之间的正整数。")
    out=fresh(args.out); (out/"tickets").mkdir()
    seed=args.seed if args.seed is not None else secrets.randbits(128)
    rng=random.Random(seed); rows=[]
    for cohort in COHORTS:
        for band in ("初识","熟悉"):
            for b in range(1,args.blocks+1):
                slots=[(arm,order) for arm in CONDITIONS for order in "AB"]
                rng.shuffle(slots)
                for i,(arm,order) in enumerate(slots):
                    participant="P-"+secrets.token_hex(5)
                    t=dict(protocol=PROTOCOL,freeze=lock["digest"],participant=participant,kind="formal",
                           cohort=cohort,condition=arm,order=order,priorBand=band,block=b)
                    write(out/"tickets"/(participant+".json"),t)
                    rows.append({"sequence":(b-1)*6+i+1,**t})
    table(out/"roster-private.csv",rows)
    write(out/"allocation-private.json",{"seed":str(seed),"blocksPerStratum":args.blocks,"freeze":lock["digest"]})
    print("已生成",len(rows),"张票；请在每个队列与先验层按 sequence 发票。")

def schedule(t):
    order=t["order"]; flip=lambda a,b:[a,b] if order=="A" else [b,a]
    if t["cohort"]=="lookup": return flip("lookup-a","lookup-b")
    if t["cohort"]=="diagnostic": return ["demo"]
    ids=flip("fixed-a","fixed-b") if t["cohort"]=="fixed" else (["c1","c2","c3"] if order=="A" else ["c3","c2","c1"])
    return ids+["recall-"+order.lower(),"delay-"+order.lower(),"field-"+order.lower()]

def check_export(r,version,teaching):
    t=r["ticket"]
    if r.get("freeze")!=version or r.get("teachingRelease")!=teaching:
        raise ValueError("请按冻结版本和教学发布分别处理原件。")
    if t.get("protocol")!=PROTOCOL or t.get("cohort") not in (*COHORTS,"diagnostic") or t.get("condition") not in CONDITIONS or t.get("order") not in ("A","B"):
        raise ValueError("会话的分配记录无效。")
    if not t.get("participant") or not r.get("id"): raise ValueError("会话匿名标识缺失。")
    if t["kind"]=="formal" and (t.get("freeze")!=version or t.get("priorBand") not in ("初识","熟悉") or not isinstance(t.get("block"),int)):
        raise ValueError("正式票缺少版本或分层区组。")
    events=r["events"]; attempts=r["attempts"]
    if [e.get("seq") for e in events]!=list(range(1,len(events)+1)):raise ValueError("原始事件序号不连续。请保留原件并核查导出。")
    ids=schedule(t)
    if t["cohort"]=="fixed":ids=["learn-fixed",*ids]
    if t["cohort"]=="criterion":ids=[part for n,q in enumerate(ids[:3],1) for part in (f"learn-{n}",q)]+ids[3:]
    if [a.get("id") for a in attempts]!=ids[:len(attempts)]:
        raise ValueError("作答次序与分配不符。请核对分叉或损坏的原件。")
    for a in attempts:
        if a.get("outcome") not in ("submitted","budget-ended","timeout","failed"):
            raise ValueError("未知的作答状态。")
        if not all(isinstance(a.get(k),(float,int)) for k in ("start","end","elapsedMs","wallMs")):
            raise ValueError("作答的时间记录不全。")
        if not 0<=a["elapsedMs"]<=a["wallMs"] or a["wallMs"]!=max(0,a["end"]-a["start"]):
            raise ValueError("作答记录的时间不一致。")
        if any(not isinstance(mark,(float,int)) or not a["start"]<=mark<=a["end"] for mark in a.get("marks",[])):
            raise ValueError("查找结束标记不在该题计时范围内。")

def load_runs(folder,include_personal):
    by_id={}; excluded=Counter()
    lock=read(LOCK);version=lock["digest"]
    for p in sorted(Path(folder).glob("*.json")):
        r=read(p)
        if not isinstance(r,dict) or r.get("schema")!="taosi-run-v1": continue
        check_export(r,version,lock["teachingRelease"])
        if r["ticket"]["kind"] not in (("formal","personal") if include_personal else ("formal",)):
            excluded[r["ticket"]["kind"]]+=1;continue
        rid=r["id"]
        if rid in by_id:
            old=by_id[rid]
            for key in ("freeze","ticket","prior","createdAt"):
                if old[key]!=r[key]: raise ValueError("同次运行元数据冲突："+rid)
            l=min(len(old["attempts"]),len(r["attempts"]))
            if old["attempts"][:l]!=r["attempts"][:l]:raise ValueError("同次运行的作答发生分叉："+rid)
            m=min(len(old["events"]),len(r["events"]))
            if old["events"][:m]!=r["events"][:m]:raise ValueError("同次运行事件发生分叉："+rid)
            if (len(old["attempts"]),len(old["events"]),old["updatedAt"])>(len(r["attempts"]),len(r["events"]),r["updatedAt"]):continue
        by_id[rid]=r
    if not by_id: raise ValueError("没有可盲评的正式运行；个人复盘显式加 --include-personal。")
    participants=[r["ticket"]["participant"] for r in by_id.values()]
    if len(set(participants))!=len(participants):raise ValueError("同一分配票有多份不同运行。请保留原记录并先人工登记重复原因。")
    return list(by_id.values()),excluded

def blind(args):
    verify(False)
    runs,excluded=load_runs(args.raw,args.include_personal)
    out=fresh(args.out); packet=out/"for-review"; private=out/"private";packet.mkdir();private.mkdir()
    keys=read(STUDY/"private"/"keys.json"); assignments={}; raw=[]; rows=[]; prompts={}; eligible={}
    for r in runs:
        raw.append(r)
        done={a["id"]:a for a in r["attempts"]}
        for item_id in schedule(r["ticket"]):
            a=done.get(item_id)
            if not a or not a.get("answer","").strip():continue
            blind_id=secrets.token_hex(7)
            assignments[blind_id]={"run":r["id"],"item":item_id}
            item=read(STUDY/"items"/(item_id+".json"))
            prompts[item_id]={k:item[k] for k in ("title","material","question")}
            eligible[item_id]=keys[item_id]
            rows.append({"blind_id":blind_id,"form":item_id,"response":a["answer"]})
    secrets.SystemRandom().shuffle(rows)
    table(packet/"answers.csv",rows,["blind_id","form","response"])
    table(packet/"ratings-template.csv",({"blind_id":r["blind_id"],**dict.fromkeys(FIELDS,""),"reason":""} for r in rows),["blind_id",*FIELDS,"reason"])
    write(packet/"questions.json",prompts);write(packet/"anchors.json",eligible)
    shutil.copy(STUDY/"private"/"REVIEW.md",packet/"审阅说明.md")
    write(private/"map.json",assignments);write(private/"runs.json",raw)
    write(private/"snapshot.json",{"freeze":read(LOCK)["digest"],"exportedUtc":datetime.now(timezone.utc).isoformat(),
          "included":len(raw),"excludedExportsByType":dict(excluded),"status":"待两名独立盲评"})
    print("记录",len(raw),"份；盲评答案",len(rows),"条。只分发",packet)

def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest="cmd",required=True)
    f=s.add_parser("freeze");f.add_argument("--teaching-release",required=True);f.add_argument("--archive");f.set_defaults(func=freeze)
    v=s.add_parser("verify");v.set_defaults(func=lambda a:verify())
    a=s.add_parser("allocate");a.add_argument("out");a.add_argument("--blocks",type=int,default=1);a.add_argument("--seed",type=int);a.set_defaults(func=allocate)
    b=s.add_parser("blind");b.add_argument("raw");b.add_argument("out");b.add_argument("--include-personal",action="store_true");b.set_defaults(func=blind)
    from analyse import analyse
    c=s.add_parser("analyse");c.add_argument("packet");c.add_argument("raterA");c.add_argument("raterB");c.add_argument("out");c.set_defaults(func=analyse)
    args=p.parse_args();args.func(args)
if __name__=="__main__":
    try: main()
    except (ValueError,KeyError,TypeError,OSError) as e:sys.exit(str(e))
