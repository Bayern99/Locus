"""Index explorable argument properties and suggest independently checkable comparisons."""

from collections import defaultdict
import re
import unicodedata

from . import argdown

STOP_TERMS = {
    "research", "analysis", "question", "method", "evidence", "framework", "source",
    "研究", "分析", "问题", "方法", "材料", "证据", "作者", "解释", "讨论", "结构", "关系", "过程", "系统", "部分", "章节", "内容",
}


def _term_key(term):
    return " ".join(unicodedata.normalize("NFKC", term).casefold().split())


def analyze_work_discoveries(wiki):
    """List observations about the encoded graph and keep authoring candidates inspectable."""
    insights, questions, methods = [], [], []
    for argument in wiki.get("arguments", []):
        graph = argument["graph"]
        if not graph.get("rules"):
            continue
        sensitivity = argdown.sensitivity_landscape(graph)
        argument["sensitivity"] = sensitivity
        for target in sensitivity.get("loadBearing", []):
            if not target["collapsesRoot"]:
                continue
            insights.append({
                "id": f"graph-{argument['id']}-{target['id']}",
                "status": "graph-property",
                "kind": "推演结构",
                "title": f"停用「{target['label']}」后总判断失去无争议支持",
                "summary": f"在当前所列推法中，这次操作改变了 {target['impactCount']} 项判断。",
                "basis": [argument["title"]],
                "falsify": "查找未纳入图中的依据和推法，并核对它们是否独立。",
                "argumentId": argument["id"],
                "nodeId": target["id"],
            })
        if graph.get("next"):
            questions.append({
                "id": f"question-{argument['id']}", "kind": "推演续问", "status": "curated",
                "question": graph["next"], "why": graph.get("boundary", ""),
                "test": (graph.get("challenges") or [{}])[0].get("test", ""),
                "basis": [argument["title"]], "argumentId": argument["id"],
            })
    for index, row in enumerate(wiki.get("tensions", []), 1):
        if row.get("question"):
            questions.append({
                "id": f"note-question-{index}", "kind": "精读线索", "status": "reading-note",
                "question": row["question"], "why": row.get("basis", ""), "test": row.get("test", ""),
                "basis": [value for value in (row.get("locator"), row.get("section")) if value],
            })
    for index, row in enumerate(wiki.get("methods", []), 1):
        if row.get("name") and row.get("description"):
            methods.append({
                "id": f"note-method-{index}", "status": "reading-note",
                "name": row["name"], "mechanism": row["description"],
                "whenToUse": row.get("whenToUse", ""), "limit": row.get("limit", ""),
                "locator": row.get("locator", ""), "sourceWork": wiki["id"],
            })
    return {"insights": insights[:10], "questions": questions[:16], "methods": methods[:12]}


def synthesize_cross_work(works):
    """Index same-term candidates. A lexical match alone has no interpretive force."""
    concept_map = defaultdict(list)
    for work in works:
        seen = set()
        for concept in work.get("concepts", []):
            key = _term_key(concept["term"])
            if key in seen or key in STOP_TERMS or not re.search(r"\w{2}", key):
                continue
            seen.add(key)
            occurrences = concept.get("occurrences") or [{}]
            concept_map[key].append({
                "workId": work["id"], "workTitle": work["title"], "term": concept["term"],
                "definition": concept.get("definition", ""), "locator": occurrences[0].get("locator", ""),
                "sectionId": occurrences[0].get("sectionId", ""),
            })
    shared = [dict(term=rows[0]["term"], status="lexical-candidate", works=rows,
                   prompt="核对两处原文如何界定这个词，再判断是否有可对读的关系。")
              for key, rows in sorted(concept_map.items()) if len(rows) >= 2]
    return {"sharedConcepts": shared[:24], "methodTransfers": [], "bridges": []}
