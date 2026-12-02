#!/usr/bin/env python3
"""Deep-reading memory palace. All ordinary commands run with the Python standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
import webbrowser

from engine.catalog import Archive, HOME, SAFE_ID, archive_dirs, read_json
from engine.baseline import freeze as freeze_baseline
from engine.intake import log_intake, review, suggest
from engine.releases import assemble, edit_lock, folder, impact, publish, released, write_json
from engine.service import APP_ID, listed_topics, warm_pages
from engine.reader import serve
from engine import synthesis
from engine import atlas, diagrams, inquiries, reasons

DEFAULT_PORT = 8427


def record_source(slug):
    archives = archive_dirs()
    if slug not in archives:
        raise ValueError(f"找不到档案 {slug}，先运行 scan")
    a = Archive(archives[slug])
    d = a.descriptor()
    key = slug if SAFE_ID.fullmatch(slug) else "book-" + hashlib.sha256(slug.encode()).hexdigest()[:12]
    return {"id": key, "archive": slug, "title": d["title"], "creator": d["creator"],
            "edition": d["edition"], "url": "https://doi.org/" + a.meta["doi"] if a.meta.get("doi") else "",
            "reading": d["coverage"]}


def out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def add_or_init(args):
    path = folder(args.topic)
    records = [record_source(s) for s in dict.fromkeys(args.archives)]
    if args.action == "init":
        path.mkdir(parents=True, exist_ok=False)
        with edit_lock(path):
            draft = {"id": args.topic, "title": args.title, "subtitle": "", "question": args.question,
                     "revision": "1", "sources": records, "places": [], "evidence": [], "changes": []}
            write_json(path / "topic.json", draft)
    else:
        with edit_lock(path):
            draft = read_json(path / "topic.json")
            known = {s.get("archive") for s in draft["sources"]}
            ids = {s["id"] for s in draft["sources"]}
            new = [r for r in records if r["archive"] not in known]
            if any(r["id"] in ids for r in new):
                raise ValueError("来源 id 冲突，请先在草稿内为新来源分配一个唯一标识")
            draft["sources"].extend(new)
            log_intake(path, new)
            write_json(path / "topic.json", draft)
    print(path / "topic.json")


def running_url(port):
    url = f"http://127.0.0.1:{port}"
    try:
        with urllib.request.urlopen(url + "/health", timeout=.6) as response:
            h = json.load(response)
            if h.get("app") == APP_ID and Path(h["root"]).resolve() == HOME:
                return url + "/"
    except (OSError, ValueError, KeyError):
        pass
    return None


def launch(port, show):
    url = running_url(port)
    if not url:
        import socket
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                raise ValueError(f"端口 {port} 已被占用，可用 launch --port 8428")
        logs = HOME / ".cache"
        logs.mkdir(exist_ok=True)
        with (logs / "server.log").open("a") as log:
            p = subprocess.Popen([sys.executable, str(HOME / "palace.py"), "serve", "--port", str(port)],
                                 cwd=HOME, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        for _ in range(50):
            url = running_url(port)
            if url:
                break
            if p.poll() is not None:
                break
            time.sleep(.1)
        if not url:
            raise ValueError(f"启动未成功，见 {logs / 'server.log'}")
    route = "atlas" if atlas.catalog() else "inquiry" if any(inquiries.ROOT.glob("*/current")) else ""
    if route:
        with urllib.request.urlopen(url + "health", timeout=2) as response:
            if not json.load(response).get("reasons" if route == "atlas" else "inquiries"):
                raise ValueError("此端口正在运行旧版。请重启服务或使用 launch --open --port 8428。")
        url += route
    print(url)
    if show:
        webbrowser.open(url)


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    group = cmd.add_subparsers(dest="action", required=True)
    group.add_parser("scan", help="列出真实档案、版本和阅读范围")
    group.add_parser("topics", help="列出可学习的已发布专题")
    group.add_parser("inquiries", help="列出已核查的推理研读及关联原页")
    group.add_parser("atlas-check", help="核查图读版次、篇章、引句、图框及所有页码").add_argument("ident", nargs="?")
    dev = group.add_parser("develop", help="从专题或精读的疑点与联系准备下一项推导")
    dev.add_argument("ident")
    scope = dev.add_mutually_exclusive_group(required=True)
    scope.add_argument("--topic")
    scope.add_argument("--book")
    dev.add_argument("--pages", action="append", default=[])
    dev.add_argument("--question")
    mode = dev.add_mutually_exclusive_group()
    mode.add_argument("--generate", action="store_true", help="调用本机登录的 Codex 形成待核草稿")
    mode.add_argument("--prepare", action="store_true", help="只准备输入，不调用模型（默认）")
    for command in ("inspect-reading","publish-reading"):
        item = group.add_parser(command)
        item.add_argument("ident")
        if command=="inspect-reading":
            item.add_argument("--rev")
        else:
            item.add_argument("--reason", required=True)
            item.add_argument("--reviewer", required=True)
    new = group.add_parser("init", help="为一个或多份精读建立新专题草稿")
    new.add_argument("topic"); new.add_argument("--title", required=True); new.add_argument("--question", required=True)
    new.add_argument("archives", nargs="+")
    add = group.add_parser("add", help="将另一份精读连接到现有专题草稿")
    add.add_argument("topic"); add.add_argument("archives", nargs="+")
    match = group.add_parser("match", help="在新材料的已读节中找可对照的地标与原文")
    match.add_argument("topic"); match.add_argument("archive"); match.add_argument("--term", action="append", default=[])
    ready = group.add_parser("review", help="记录新档案结论或暂不采用的理由")
    ready.add_argument("topic"); ready.add_argument("archive"); ready.add_argument("--note", required=True)
    ready.add_argument("--place", action="append", default=[])
    lookup = group.add_parser("lookup", help="从已发布专题一次取回有关地标、原页和上游依据")
    lookup.add_argument("topic"); lookup.add_argument("query"); lookup.add_argument("--limit", type=int, default=2)
    focus = group.add_parser("focus", help="从已有地标的精读原页建立可重新统合的专题")
    focus.add_argument("topic")
    focus.add_argument("place")
    focus.add_argument("new_topic")
    propose = group.add_parser("propose", help="对原页提出带作用关系的判断，或随材料变化重新统合")
    propose.add_argument("topic")
    propose.add_argument("--pages", action="append", default=[], help="档案名:12-15,18，可多次指定")
    propose.add_argument("--lines", action="append", default=[], help="非分页档案名:节标识:起行-止行")
    propose.add_argument("--withdraw", action="append", default=[], help="本次撤下的依据编号")
    propose.add_argument("--reopen", action="append", default=[], help="重新判读此前核改过的同一原页")
    propose.add_argument("--auto", type=int, help="对未指定范围的来源按研究问题推荐每书若干页")
    propose.add_argument("--prepare", action="store_true", help="只在本机准备输入与提示，供当前 agent 续接")
    propose.add_argument("--model", default="gpt-6.2-astra")
    propose.add_argument("--effort", default="medium")
    propose.add_argument("--timeout", type=int, default=420)
    supply = group.add_parser("supply", help="校验当前 agent 写的结果或修正并保留每次尝试")
    supply.add_argument("topic")
    supply.add_argument("proposal")
    supply.add_argument("answer")
    accept = group.add_parser("accept", help="核对原件后采纳并发布建议")
    accept.add_argument("topic")
    accept.add_argument("proposal")
    accept.add_argument("--reviewer", required=True)
    accept.add_argument("--reason", required=True)
    accept.add_argument("--branch", action="store_true", help="建立可回查的对照快照，正式入口继续使用当前版本")
    for action in ("check", "impact", "build", "warm", "history", "freeze-baseline"):
        p = group.add_parser(action)
        p.add_argument("topic")
        if action == "build":
            p.add_argument("--reviewer", required=True); p.add_argument("--reason", required=True)
    for action in ("serve","launch"):
        p = group.add_parser(action)
        p.add_argument("--port", default=DEFAULT_PORT, type=int)
        if action == "launch": p.add_argument("--open", action="store_true", help="打开默认浏览器")
    args = cmd.parse_args()
    if args.action == "scan":
        out([Archive(path).descriptor() for path in archive_dirs().values()])
    elif args.action == "inquiries":
        out(inquiries.catalog())
    elif args.action == "atlas-check":
        ids = [args.ident] if args.ident else [p.stem for p in sorted(atlas.ROOT.glob("*.json"))]
        for ident in ids:
            record = atlas.load(ident)
            work = record["work"]
            result = dict(id=ident, release=record["release"], chapters=len(work["chapters"]),
                          connections=len(work["edges"]), pages=len(record["pages"]),
                          anchors=len({ref["key"] for ref in atlas.references(work)}))
            if ident == "memory":
                result["diagrams"] = {
                    f.stem: diagrams.inspect(result, read_json(f))["version"]
                    for f in sorted(diagrams.EXAMPLES.glob("*.json"))
                }
            result["reasons"] = {
                entry["id"]: reasons.status(dict(result, key=entry["id"]))["version"]
                for entry in reasons.listing(result)["examples"]
            }
            for path in sorted((reasons.EXAMPLES / "drafts").glob("*.json")):
                record = read_json(path)
                if record["work"] == ident:
                    result["reasons"][path.stem] = reasons.inspect(result, record)["version"]
            out(result)
    elif args.action == "develop":
        from engine.inquiry_seed import seed
        out(seed(args.ident, topic=args.topic, book=args.book, question=args.question,
                 pages=args.pages, generate=args.generate))
    elif args.action == "inspect-reading":
        result = inquiries.inspect(args.ident,args.rev)
        out(result)
        if result["changed"]:
            sys.exit(1)
    elif args.action == "publish-reading":
        out({"release":inquiries.publish(args.ident,args.reason,args.reviewer)})
    elif args.action in ("init","add"):
        add_or_init(args)
    elif args.action == "match":
        out(suggest(read_json(folder(args.topic) / "topic.json"), args.archive, args.term))
    elif args.action == "focus":
        out(synthesis.focus(folder(args.topic), args.place, folder(args.new_topic)))
    elif args.action == "propose":
        out(synthesis.propose(folder(args.topic), args))
    elif args.action == "supply":
        out(synthesis.supply(folder(args.topic), args.proposal, args.answer))
    elif args.action == "accept":
        out(synthesis.accept(folder(args.topic), args.proposal, args.reviewer, args.reason, args.branch))
    elif args.action == "lookup":
        if not args.query.strip() or args.limit < 1:
            raise ValueError("请给出问题或地标，并选至少一个候选")
        rev = released(folder(args.topic))
        if not rev:
            raise ValueError("请先发布专题")
        item = read_json(rev / "topic.json")
        item["release"] = rev.name
        proc = subprocess.run(["node", str(HOME / "engine/lookup.mjs"), args.query, str(args.limit)],
                              input=json.dumps(item,ensure_ascii=False), text=True)
        if proc.returncode:
            raise ValueError("查询工具需要支持 ES 模块的 Node.js")
    elif args.action == "review":
        out(review(folder(args.topic), args.archive, args.note, args.place))
    elif args.action == "topics":
        out(listed_topics())
    elif args.action == "freeze-baseline":
        out(freeze_baseline(args.topic))
    elif args.action in ("check","impact"):
        path = folder(args.topic)
        topic, stamp = assemble(path)
        if args.action=="check" and topic.get("synthesis"):
            synthesis.validate_current(topic)
        out(impact(path, stamp) if args.action == "impact" else {"valid":True, "topic":args.topic,
            "sources":len(stamp["sources"]), "evidence":len(stamp["evidence"]), "places":len(stamp["places"])})
    elif args.action == "build":
        t = time.perf_counter()
        m,new = publish(folder(args.topic), args.reason, args.reviewer)
        out({"release":m["release"], "new":new, "seconds":round(time.perf_counter()-t,4), "affected":m["affected"]})
    elif args.action == "warm":
        t = time.perf_counter()
        out(dict(warm_pages(args.topic), seconds=round(time.perf_counter()-t,4)))
    elif args.action == "history":
        path = folder(args.topic)
        rev = released(path)
        revisions = []
        while rev:
            m = read_json(rev / "manifest.json")
            revisions.append({k:m[k] for k in ("release", "at", "reviewer","reason","affected")})
            rev = path / "releases" / m["previous"] if m["previous"] else None
        out(revisions)
    elif args.action == "serve":
        serve(args.port)
    else:
        launch(args.port, args.open)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"未完成：{exc}")
