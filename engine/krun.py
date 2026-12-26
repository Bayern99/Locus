import json
import re
from pathlib import Path

from . import kdiff, kernel, khtml, unslop

GATES = {
    "10-简表.md": ("verify",),
    "20-破题.md": ("verify",),
    "21-对照.md": ("verify",),
    "30-样张.md": ("verify", "unslop"),
    "40-底本.md": ("verify",),
    "50-复核.md": ("verify",),
    "60-叙事.md": ("verify",),
    "70-核证版.md": ("verify", "unslop-strict"),
    "71-阅读版.md": ("unslop",),
}
REQUIRES = {
    "60-叙事.md": ("40-底本.md", "61-diff.json", "62-语义核对.md"),
    "70-核证版.md": ("71-阅读版.md", "71-阅读版.notes.json"),
    "71-阅读版.md": ("70-核证版.md", "71-阅读版.notes.json"),
}
NOTES = "71-阅读版.notes.json"
DRAFT = "70-核证版.md"


READING = "71-阅读版.md"
BASE, STORY, DIFF, REVIEW = "40-底本.md", "60-叙事.md", "61-diff.json", "62-语义核对.md"
EDITION = {DRAFT, READING, NOTES, "index.html"}
WORKFLOW = set(GATES) | EDITION | {DIFF, REVIEW, "log.md"}


def check(run_dir, require="progress"):
    d = Path(run_dir)
    present = sorted(n for n in WORKFLOW if (d / n).is_file())
    problems = []

    def fail(name, kind, detail):
        problems.append(dict(file=name, kind=kind, detail=detail))

    required = {"progress": set(), "edition": EDITION, "workflow": WORKFLOW}[require].copy()
    if not d.is_dir() or not set(present).intersection(GATES):
        fail(str(d), "missing", "运行目录不存在或没有阶段稿")
    for name in present:
        required.update(REQUIRES.get(name, ()))
    if "index.html" in present:
        required.update(EDITION)
    for name in sorted(required.difference(present)):
        fail(name, "missing", "缺少本次检查所需文件")

    texts, citations, prose, hints = {}, {}, {}, {}
    review_lines = []
    for name in present:
        if name in (NOTES, DIFF, "index.html"):
            continue
        text = texts[name] = (d / name).read_text(encoding="utf-8")
        gates = GATES.get(name, ())
        prose[name] = list(kernel.prose_lines(text))
        if not prose[name]:
            fail(name, "empty", "没有正文")
        if "verify" in gates:
            report = kernel.verify(text)
            citations[name] = {addr for row in report["sentences"] for addr in row["located"]}
            s = report["summary"]
            if name == DRAFT:
                hints = s["hints"]
                lines = {n for n, _ in prose[name]}
                review_lines = sorted({r["line"] for r in report["sentences"]
                                       if r.get("hint") and r["line"] in lines})
            if report["status"] == "mechanical-errors":
                fail(name, "verify", f"定位失败 {s['located']['failed']}，逐字失败 {s['verbatim']['failed']}，问题 {s['issues']}")
            if require != "progress" and name == DRAFT and not s["located"]["ok"]:
                fail(name, "evidence", "成稿缺少可定位的材料")
        if "unslop" in gates or "unslop-strict" in gates:
            u = unslop.check(text)
            if u["errors"] or ("unslop-strict" in gates and u["warnings"]):
                fail(name, "unslop", f"错误 {len(u['errors'])}，警告 {len(u['warnings'])}")

    if require == "workflow" and "log.md" in texts:
        log = "\n".join(line for _, line in prose["log.md"])
        missing = [name for name in GATES if name != READING and name not in log]
        if missing:
            fail("log.md", "log", "缺少阶段记录 " + ", ".join(sorted(missing)))
        addressed = set(re.findall(re.escape(DRAFT) + r":([0-9]+)", log))
        outstanding = [str(n) for n in review_lines if str(n) not in addressed]
        if outstanding:
            fail("log.md", "numbers", "成稿数字提示缺复核记录，行号 " + ", ".join(outstanding))
    if require == "workflow" and BASE in texts and "50-复核.md" in texts:
        def normalized(name):
            return "".join(c for _, line in prose[name] for c in line if c.isalnum())
        if normalized(BASE) == normalized("50-复核.md"):
            fail("50-复核.md", "review", "复核只重复了底本")
        if not citations[BASE].intersection(citations["50-复核.md"]):
            fail("50-复核.md", "review", "复核稿没有指向底本的任何材料")
    if {BASE, STORY, DIFF} <= set(present):
        try:
            recorded = json.loads((d / DIFF).read_bytes())
        except ValueError:
            recorded = None
        if recorded != kdiff.diff(texts[BASE], texts[STORY]):
            fail(DIFF, "diff-stale", "请用当前底本和叙事稿重新生成完整 k-diff")
    if STORY in texts and REVIEW in texts and BASE in texts:
        review = "\n".join(line for _, line in prose[REVIEW])
        if not any(c.isalnum() for c in re.sub(r"(?:40-底本|60-叙事)\.md:[0-9]+", "", review)):
            fail(REVIEW, "review", "缺少核对意见")
        for name in (BASE, STORY):
            lines = {str(n) for n, _ in prose[name]}
            refs = re.findall(re.escape(name) + r":([0-9]+)", review)
            if not refs or not lines.issuperset(refs):
                fail(REVIEW, "review", f"语义核对需指到具体原句，检查 {name}:行号")
    if STORY in texts and DRAFT in texts:
        if any(r["level"] == "high" for r in kdiff.diff(texts[STORY], texts[DRAFT])["risks"]):
            fail(DRAFT, "drift", "叙事稿到核证稿仍有高风险改动")
    if {DRAFT, NOTES, READING} <= set(present):
        try:
            reading, raw = kernel._reading_copy((d / DRAFT).read_bytes(), d / READING)
        except (OSError, ValueError) as exc:
            fail(NOTES, "export-stale", str(exc))
        else:
            if "index.html" in present:
                try:
                    page = khtml.render(reading.decode(), d, json.loads(raw)["notes"])
                    if page.encode() != (d / "index.html").read_bytes():
                        fail("index.html", "html-stale", "图文版与当前稿件或配图不符，请重新导出")
                except (OSError, ValueError) as exc:
                    fail("index.html", "html-export", str(exc))
    return dict(ok=not problems, scope=require, stages=present, problems=problems, draftHints=hints,
                reviewLines=review_lines, support="unreviewed",
                notice="机械检查不证明独立审稿、材料支持度、试读或 Magpie 发布结果。")
