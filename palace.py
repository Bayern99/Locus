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
from engine.service import APP_ID, listed_topics, serve, warm_pages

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
    print(url)
    if show:
        webbrowser.open(url)


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    group = cmd.add_subparsers(dest="action", required=True)
    group.add_parser("scan", help="列出真实档案、版本和阅读范围")
    group.add_parser("topics", help="列出可学习的已发布专题")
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
    elif args.action in ("init","add"):
        add_or_init(args)
    elif args.action == "match":
        out(suggest(read_json(folder(args.topic) / "topic.json"), args.archive, args.term))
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
        _, stamp = assemble(path)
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
