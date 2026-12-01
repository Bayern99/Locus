"""Compute prespecified participant-level outcomes after two independent reviews."""
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import random
import statistics
from manage import (BOOT, COHORTS, CONDITIONS, FIELDS, fresh, get_csv, read,
                    schedule, table, verify, write)

def ratings(path, required):
    out={}
    for row in get_csv(path):
        k=row["blind_id"]
        if k in out: raise ValueError("评分件有重复行："+k)
        if any(row[x] not in {"0","1"} for x in FIELDS): raise ValueError("缺 0/1 逐项评分："+k)
        if not row.get("reason","").strip():raise ValueError("请说明该题评分依据："+k)
        out[k]=[int(row[x]) for x in FIELDS]
    if set(out)!=set(required):raise ValueError("评分件与当前盲包的编号不一致。")
    return out

def mean(xs):
    return statistics.fmean(xs) if xs and all(x is not None for x in xs) else None

def metricset(r, scores, cutoff):
    t=r["ticket"]
    result={"participant":t["participant"],"kind":t["kind"],"cohort":t["cohort"],"arm":t["condition"],
            "prior":t.get("priorBand",r.get("prior",{}).get("priorBand")),"block":t.get("block"),"order":t["order"]}
    done={a["id"]:a for a in r["attempts"]}
    timing=[]; failures=[]
    def exam(i):
        a=done.get(i,{})
        v=scores.get((r["id"],i),[0]*8)
        valid=a.get("outcome")=="submitted" and bool(a.get("answer","").strip())
        if i.startswith(("fixed-","delay-","field-")) or i in ("c1","c2","c3"):
            valid=valid and a.get("seen")=="否"
        if not i.startswith("lookup"):
            valid=valid and a.get("aid")=="否" and not any(n["action"] in ("revisit","hint","agent") for n in a.get("notes",[]))
        if not valid: failures.append({"item":i,"outcome":a.get("outcome","missing"),"seen":a.get("seen"),"aid":a.get("aid"),"reason":a.get("reason","")})
        timing.append({"item":i,"outcome":a.get("outcome","missing"),"activeSec":a.get("elapsedMs",0)/1000,
                       "wallSec":a.get("wallMs",0)/1000,"rawPoints":sum(v[:6]),"recordedErrors":sum(v[6:]),"valid":bool(valid)})
        return a,v,valid
    def reached(v): return sum(v[:6])>=5 and all(v[n] for n in (0,1,2,4)) and not any(v[6:])
    s=schedule(t)
    if t["cohort"]=="lookup":
        times=[];success=[];complete=[];write_times=[];passed=[]
        for i in s:
            a,v,valid=exam(i)
            good=valid and all(v[:6]) and not any(v[6:])
            observed=a.get("elapsedMs",0)/1000
            found=observed
            if a.get("marks"):found=max(0,min(observed,(a["marks"][-1]-a["start"])/1000))
            times.append(found if good else 1200);success.append(int(bool(good)))
            if good:passed.append(found)
            complete.append(sum(v[j] for j in (0,1,2,4))/4 if valid else 0)
            if a:write_times.append(observed-found)
            timing[-1].update(foundSec=found if a else None,writingSec=observed-found if a else None,
                              primarySec=times[-1],criteriaMet=bool(good))
        result.update(lookup_sec=mean(times),lookup_success=mean(success),lookup_evidence=mean(complete),
                      lookup_writing_sec=mean(write_times),lookup_success_only_sec=mean(passed))
    else:
        if t["cohort"]=="criterion":
            learn=0;answer=0;qualified=None;lower=0;prev=0;at_learn=None;at_answer=None;end_to_end=None
            first_start=done.get("learn-1",{}).get("start")
            for n,i in enumerate(s[:3],1):
                phase=done.get(f"learn-{n}",{})
                learn+=phase.get("elapsedMs",0)/1000
                a,v,valid=exam(i)
                answer+=a.get("elapsedMs",0)/1000
                if qualified is None and valid and reached(v):
                    qualified=learn+answer;lower=prev;at_learn=learn;at_answer=answer
                    if first_start is not None and a.get("end") is not None: end_to_end=(a["end"]-first_start)/1000
                prev=learn+answer
            result.update(criterion_sec=qualified if qualified is not None else 2880,criterion_pass=int(qualified is not None),
                          criterion_success_only_sec=qualified,criterion_lower_sec=lower if qualified is not None else None,
                          material_to_pass_sec=at_learn,assessment_to_pass_sec=at_answer,material_total_sec=learn,
                          assessment_total_sec=answer,wall_to_pass_sec=end_to_end)
        else:
            phase=done.get("learn-fixed",{})
            valid_window=(phase.get("outcome")=="budget-ended" and phase.get("elapsedMs")==480000 and
                          phase.get("readyAt") is not None and phase.get("wallMs",0)-max(0,phase["readyAt"]-phase["start"])<=482000 and not phase.get("reloaded") and
                          not any(x.get("action")=="interruption" for x in phase.get("notes",[])))
            err=0;explicit=0;valid_items=0;clean_errors=0;earned=0;omitted=0
            for i in s[:2]:
                a,v,valid=exam(i);observed=sum(v[6:]);explicit+=observed
                if valid and valid_window:
                    # A claim can be qualified or withheld with reasoning. Silence earns no error advantage.
                    addressed=(bool(v[0] and v[1]),bool(v[2] and (v[3] or v[4])))
                    missed=sum(not addressed[j] and not v[6+j] for j in range(2))
                    err+=observed+missed;omitted+=missed;valid_items+=1;clean_errors+=observed;earned+=sum(v[:6])
                    timing[-1].update(unaddressedDecisions=missed)
                    if missed: failures.append({"item":i,"outcome":"unaddressed-inference","count":missed})
                else: err+=2
            result.update(fixed_error=err/4,explicit_errors=explicit,fixed_valid_items=valid_items,unaddressed_decisions=omitted,
                          completed_error=(clean_errors/(2*valid_items) if valid_items else None),
                          fixed_points=earned/12,fixed_study_wall_sec=phase.get("wallMs",0)/1000,
                          fixed_initial_load_sec=((phase["readyAt"]-phase["start"])/1000 if phase.get("readyAt") is not None else None),fixed_time_valid=int(bool(valid_window)))
        follow=r.get("followup") or {}
        end0=r.get("day0Done") or r["createdAt"]
        pending=not follow and cutoff<end0+180*3600000
        clean=follow.get("inWindow") and follow.get("restudied")=="否"
        result.update(delay_pending=int(pending),return_hours=((follow["at"]-end0)/3600000 if follow else None))
        for i,name in zip(s[-3:],("delayed_recall","delayed_transfer","near_transfer")):
            a,v,valid=exam(i)
            result[name]=None if pending else (sum(v[:6])/6 if valid and clean else 0)
            result[name+"_valid_only"]=sum(v[:6])/6 if valid and clean else None
    activities=Counter(e.get("activity",e["action"]) for e in r.get("events",[]))
    manual=Counter(e.get("category") for e in r.get("events",[]) if e.get("action")=="manual")
    result["rechecks"]=activities["revisit"]+manual["revisit"]
    result["hints"]=activities["reveal"]+activities["hint"]+manual["hint"]
    result["external_agent_notes"]=manual["agent"]
    return result,timing,failures

def diff(a,b):
    return b-a if a is not None and b is not None else None

def contrast(samples,cohort,reference,other):
    def val(arm,metric):
        return mean([r.get(metric) for r in samples if r["arm"]==arm])
    def delta(metric):return diff(val(reference,metric),val(other,metric))
    def ratio(metric):
        den=val(other,metric);num=val(reference,metric)
        return num/den if den and num is not None else None
    if cohort=="lookup":
        return {"time_ratio":ratio("lookup_sec"),"success_diff":delta("lookup_success"),"evidence_diff":delta("lookup_evidence")}
    if cohort=="criterion":
        return {"time_ratio":ratio("criterion_sec"),"success_diff":delta("criterion_pass"),
                "recall_diff":delta("delayed_recall"),"transfer_diff":delta("delayed_transfer")}
    base=val(reference,"fixed_error");treat=val(other,"fixed_error")
    return {"error_reduction":1-treat/base if base and treat is not None else None,"error_diff":delta("fixed_error"),"evidence_reasoning_diff":delta("fixed_points")}

def percentile(xs,q):
    xs=sorted(xs)
    if not xs:return None
    pos=q*(len(xs)-1);lo=int(pos);return xs[lo]+(xs[min(lo+1,len(xs)-1)]-xs[lo])*(pos-lo)

def compare(rows):
    report=[]
    for cohort in COHORTS:
        group=[r for r in rows if r["cohort"]==cohort and r["kind"]=="formal"]
        cells=defaultdict(list)
        for r in group:cells[r["prior"],r["block"]].append(r)
        wanted={(a,o) for a in CONDITIONS for o in "AB"}
        blocks={k:v for k,v in cells.items() if len(v)==6 and {(r["arm"],r["order"]) for r in v}==wanted}
        all_rows=[r for block in blocks.values() for r in block]
        strata=defaultdict(list)
        for (band,n),vs in blocks.items():strata[band].append(vs)
        full=(len(blocks)==8 and all(len(strata[prior])==4 for prior in ("初识","熟悉")) and
              len(all_rows)==len(group) and (not any(r.get("delay_pending") for r in all_rows) if cohort=="criterion" else True))
        for ref,other in (("baseline","visual"),("baseline","text"),("text","visual")):
            vals=contrast(all_rows,cohort,ref,other)
            sims=defaultdict(list);rng=random.Random(241105)
            allow_ci=bool(strata) and len(strata)==2 and all(len(v)>=2 for v in strata.values())
            if allow_ci:
                for _ in range(BOOT):
                    sample=[]
                    for sets in strata.values():
                        for _ in sets:sample.extend(rng.choice(sets))
                    for k,x in contrast(sample,cohort,ref,other).items():
                        if x is not None:sims[k].append(x)
            intervals={k:[percentile(sims[k],.025),percentile(sims[k],.975)] if len(sims[k])==BOOT else [None,None] for k in vals}
            def passes(limits):
                if not full:return None
                if any(intervals[k][0] is None for k in limits):return None
                return all(intervals[k][0]>=minimum for k,minimum in limits.items())
            if cohort=="lookup": gates={"100x":passes({"time_ratio":100,"success_diff":0,"evidence_diff":0})}
            elif cohort=="criterion":gates={f"{n}x":passes({"time_ratio":n,"success_diff":0,"recall_diff":0,"transfer_diff":0}) for n in (2,10)}
            else:gates={"error_halved":passes({"error_reduction":.5,"evidence_reasoning_diff":0})}
            report.append({"cohort":cohort,"reference":ref,"other":other,"recorded":len(group),
              "matchedParticipants":len(all_rows),"completeBlocks":len(blocks),"fullPlannedSample":full,
              "estimate":vals,"percentile95":intervals,"prespecifiedGates":gates})
    return report

def analyse(args):
    frozen=verify(False)
    packet=Path(args.packet); p=packet/"private"; mapping=read(p/"map.json");runs=read(p/"runs.json");meta=read(p/"snapshot.json")
    if meta["freeze"]!=frozen["digest"]:raise ValueError("盲包版本不符。")
    if Path(args.raterA).resolve()==Path(args.raterB).resolve():raise ValueError("请提供两份独立填写的评分件。")
    a=ratings(args.raterA,mapping);b=ratings(args.raterB,mapping)
    raw={"raterA":a,"raterB":b,"conservative":{k:[min(x,y) if i<6 else max(x,y) for i,(x,y) in enumerate(zip(a[k],b[k]))] for k in a}}
    cutoff=datetime.fromisoformat(meta["exportedUtc"]).timestamp()*1000
    out=fresh(args.out);details={};agreement=[]
    for i,f in enumerate(FIELDS):
        paired=[(a[k][i],b[k][i]) for k in a]; pa=mean([x==y for x,y in paired])
        ma=mean([x for x,_ in paired]);mb=mean([y for _,y in paired]);chance=ma*mb+(1-ma)*(1-mb) if ma is not None else None
        agreement.append({"field":f,"n":len(paired),"agreement":pa,"kappa":(pa-chance)/(1-chance) if chance is not None and chance<1 else None})
    table(out/"agreement.csv",agreement)
    shutil_names=[(args.raterA,"review-A.csv"),(args.raterB,"review-B.csv")]
    import shutil
    for src,name in shutil_names:shutil.copy(src,out/name)
    for which,ratings_by_id in raw.items():
        scores={(mapping[k]["run"],mapping[k]["item"]):v for k,v in ratings_by_id.items()}
        people=[];alltimes=[];allfails=[]
        for r in runs:
            who,timing,failures=metricset(r,scores,cutoff);people.append(who)
            for t in timing:alltimes.append({"participant":who["participant"],**t})
            for f in failures:allfails.append({"participant":who["participant"],**f})
        allfields=list(dict.fromkeys(k for row in people for k in row))
        table(out/(which+"-people.csv"),people,allfields)
        groups=[]
        for (kind,cohort,arm) in sorted({(r["kind"],r["cohort"],r["arm"]) for r in people}):
            members=[r for r in people if (r["kind"],r["cohort"],r["arm"])==(kind,cohort,arm)]
            fields=sorted(set(k for r in members for k in r)-{"participant","kind","cohort","arm","prior","block","order"})
            groups.append({"kind":kind,"cohort":cohort,"arm":arm,"n":len(members),"means":{k:mean([r.get(k) for r in members if r.get(k) is not None]) for k in fields},"nPerMean":{k:sum(r.get(k) is not None for r in members) for k in fields}})
        write(out/(which+"-by-arm.json"),groups)
        comparisons=compare(people);write(out/(which+"-comparisons.json"),comparisons)
        if which=="conservative":
            write(out/"task-times.json",alltimes);write(out/"failed-or-unusable.json",allfails)
            details={"runs":len(runs),"answersScored":len(mapping),"ratingsDisagreeOn":sum(a[k]!=b[k] for k in a),
                     "frozenVersion":meta["freeze"],"asOfUtc":meta["exportedUtc"],"formalRuns":sum(x["kind"]=="formal" for x in people),
                     "status":"仅完整预定样本可检验门槛；null 表示待测、不可估或样本不足。"}
    write(out/"summary.json",details)
    print("已输出人数、逐题时间、失败、盲评分歧与三种对照，见",out)
