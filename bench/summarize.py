"""Summarize measured engineering samples; no participant results are synthesized here."""
import json
import math
from pathlib import Path
import statistics

DIR = Path(__file__).resolve().parent


def get(name):
    return json.loads((DIR/name).read_text())


def timings(rows):
    x = sorted(row["ms"] for row in rows)
    if not x:
        return {"n":0}
    return {"n":len(x),"median_ms":round(statistics.median(x),2),"p95_ms":x[math.ceil(.95*len(x))-1],
            "max_ms":x[-1],"over_1000":sum(v>1000 for v in x)}


def agent(arm):
    r=get(arm+"-agent.json")
    events=r["events"]
    commands=[s for s in events if s[2]=="command_execution"]
    last_answer=next(s[0] for s in reversed(events) if s[2]=="agent_message")
    return {"complete":r["successfully_returned"],"elapsed_s":r["elapsed_seconds"],
            "before_first_tool_s":commands[0][0],"first_to_last_tool_event_s":round(commands[-1][0]-commands[0][0],3),
            "last_tool_to_last_text_s":round(last_answer-commands[-1][0],3),
            "last_text_to_exit_s":round(r["elapsed_seconds"]-last_answer,3),
            "command_starts":sum(x[1]=="item.started" for x in commands),"usage":r.get("usage_as_reported")}


def summarize():
    ui=get("browser-raw.json")
    if not ui.get("completed") or ui["failed"]:
        raise SystemExit("正式工程测量未完整结束")
    if not all(v["visual"]==v["text"] for v in ui["comparison"].values()):
        raise SystemExit("视图内容核对失败")
    baseline,published=agent("baseline"),agent("published")
    data={"release":ui["release"],"browser":ui["browser"],"viewport":ui["viewport"],
          "engineeringOnly":True,"initialNavigationMs":ui["modeLoads"],
          "completeExplanation":timings(ui["feedback"]),"preheat":timings(ui["warmup"]),
          "standaloneSourceRecord":timings(ui["evidence"]),"decodedOriginalPage":timings(ui["pageImages"]),
          "distinctPageImages":len({x["path"] for x in ui["pageImages"]}),"identicalStationContent":len(ui["comparison"]),
          "byMode":{m:timings([x for x in ui["feedback"] if x["mode"]==m]) for m in ["visual","text"]},
          "allSamplesVisible":all(x["visible"]=="visible" for x in ui["feedback"]),
          "allSamplesFocused":all(x["focused"] for x in ui["feedback"]),
          "baselineAgent":baseline,"publishedAgent":published,
          "oneAgentTimeRatio":round(baseline["elapsed_s"]/published["elapsed_s"],4),
          "v1Build":get("build-v1.json")["seconds"],"v2Build":get("build-v2.json")["seconds"],
          "v1PageWarm":get("warm-v1.json"),"v2PageWarm":get("warm-v2.json")}
    visible = get("visible-browser.json")
    if (not visible.get("completed") or visible["failed"] or visible["lock"] != ui["lock"]
            or visible["comparison"] != ui["comparison"]):
        raise SystemExit("两种窗口运行的完成状态、材料或内容不一致")
    data["lock"] = ui["lock"]
    data["visibleBrowser"] = {
        "name":visible["browser"],"viewport":visible["viewport"],"loads":visible["modeLoads"],
        "allVisibleAndFocused":all(r["visible"]=="visible" and r["focused"] for r in visible["feedback"]),
        "identicalStationContent":len(visible["comparison"]),
        "completeExplanation":timings(visible["feedback"]),"preheat":timings(visible["warmup"]),
        "standaloneSourceRecord":timings(visible["evidence"]),"decodedOriginalPage":timings(visible["pageImages"]),
        "byMode":{m:timings([x for x in visible["feedback"] if x["mode"]==m]) for m in ["visual","text"]}}
    queries = get("lookup-check.json")["rows"] + get("lookup-followup-results.json")["rows"]
    relevant = [r for r in queries if r["target"]]
    unrelated = [r for r in queries if not r["target"]]
    data["localLookup"] = {
        "relevant":len(relevant),"topTwoComplete":sum(r["passed"] for r in relevant),
        "topOne":sum(r["returned"][:1]==[r["target"]] for r in relevant),
        "unrelated":len(unrelated),"noMatchCorrect":sum(r["passed"] for r in unrelated),
        "inScopeTiming":timings([{"ms":r["elapsed_ms"]} for r in relevant])}
    return data


if __name__=="__main__":
    print(json.dumps(summarize(),ensure_ascii=False,indent=2))
