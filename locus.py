#!/usr/bin/env python3
"""Locus visual close-reading engine. All ordinary commands run with the Python standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import urllib.request
import webbrowser

from engine import atlas, catalog, composition, concepts, config, diagrams, editorial, inquiries, reasons, resonance, runner, synthesis, wiki
from engine.baseline import freeze as freeze_baseline
from engine.catalog import Archive, HOME, SAFE_ID, archive_dirs, read_json
from engine.intake import log_intake, review, suggest
from engine.reader import serve
from engine.releases import assemble, edit_lock, folder, impact, publish, released, write_json
from engine.service import APP_ID, listed_topics, warm_pages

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


_SERVER_CMD = re.compile(r"(?:^|[\s/\\])(?:locus|palace)\.py\s+serve(?:\s|$)")
_PORT_FLAG = re.compile(r"--port(?:=|\s+)(\d+)")


def _health(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=.6) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def running_url(port):
    h = _health(port)
    if h and h.get("app") == APP_ID and Path(h.get("root", "")).resolve() == HOME:
        return f"http://127.0.0.1:{port}/"
    return None


def _find_locus_server_pids(ps_output=None, *, port=None):
    if ps_output is None:
        res = subprocess.run(["ps", "-eo", "pid=,args="], capture_output=True, text=True, check=False)
        if res.returncode != 0:
            return []
        ps_output = res.stdout
    self_pid = os.getpid()
    pids = []
    for line in ps_output.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not parts[0].isdigit():
            continue
        pid, args_str = int(parts[0]), parts[1]
        if pid == self_pid or not _SERVER_CMD.search(args_str):
            continue
        if port is not None:
            m = _PORT_FLAG.search(args_str)
            p = int(m[1]) if m else DEFAULT_PORT
            if p != port:
                continue
        pids.append(pid)
    return pids


def _stop_stale_servers(keep_pids=(), wait_seconds=2.0):
    keep = set(keep_pids)
    targets = [pid for pid in _find_locus_server_pids() if pid not in keep]
    if not targets:
        return []
    for pid in targets:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.monotonic() + wait_seconds
    alive = list(targets)
    while alive and time.monotonic() < deadline:
        remaining = []
        for pid in alive:
            try:
                os.kill(pid, 0)
                remaining.append(pid)
            except OSError:
                pass
        alive = remaining
        if alive:
            time.sleep(0.05)
    for pid in alive:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    return targets


def launch(port, show, projects=(), readings=(), sources=(), backend=None, model=None, fast_model=None, effort=None):
    import socket

    has_overrides = bool(projects or readings or sources or backend or model or fast_model or effort)
    h = _health(port)
    is_current = bool(
        h
        and h.get("app") == APP_ID
        and Path(h.get("root", "")).resolve() == HOME
        and h.get("notebook") == 1
        and h.get("v2") == 1
    )
    url = None
    if is_current and not has_overrides:
        port_pids = _find_locus_server_pids(port=port)
        if port_pids:
            _stop_stale_servers(keep_pids=port_pids)
            url = f"http://127.0.0.1:{port}/"
    if not url:
        _stop_stale_servers()
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            with socket.socket() as sock:
                if sock.connect_ex(("127.0.0.1", port)):
                    break
            time.sleep(0.05)
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                raise ValueError(f"端口 {port} 已被非 Locus 程序占用，请检查占用进程或改用 launch --port 8428")
        logs = HOME / ".cache"
        logs.mkdir(exist_ok=True)
        child_env = os.environ.copy()
        if projects:
            child_env["LOCUS_PROJECT"] = os.pathsep.join(
                str(Path(p).expanduser().resolve()) for p in projects
            )
        if readings:
            child_env["LOCUS_READINGS"] = os.pathsep.join(
                str(Path(p).expanduser().resolve()) for p in readings
            )
        if sources:
            child_env["LOCUS_SOURCES"] = os.pathsep.join(
                str(Path(p).expanduser().resolve()) for p in sources
            )
        if backend:
            child_env["LOCUS_BACKEND"] = str(backend)
        if model:
            child_env["LOCUS_MODEL"] = str(model)
        if fast_model:
            child_env["LOCUS_FAST_MODEL"] = str(fast_model)
        if effort:
            child_env["LOCUS_EFFORT"] = str(effort)
        with (logs / "server.log").open("a") as log:
            p = subprocess.Popen(
                [sys.executable, str(HOME / "locus.py"), "serve", "--port", str(port)],
                cwd=HOME,
                env=child_env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        for _ in range(50):
            url = running_url(port)
            if url:
                break
            if p.poll() is not None:
                break
            time.sleep(.1)
        if not url:
            raise ValueError(f"启动未成功，见 {logs / 'server.log'}")
    route = (
        "studio"
        if wiki.CORPUS_PATH.is_file() or wiki.list_works()
        else ("atlas" if atlas.catalog() else "inquiry" if any(inquiries.ROOT.glob("*/current")) else "")
    )
    if route:
        with urllib.request.urlopen(url + "health", timeout=2) as response:
            info = json.load(response)
            key = "notebook" if route == "studio" else ("reasons" if route == "atlas" else "inquiries")
            if not info.get(key) or (route == "studio" and not info.get("v2")):
                raise ValueError("此端口正在运行旧版，无法完成替换。")
        url += route
    print(url)
    if show:
        webbrowser.open(url)


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--project", action="append", default=[], help="附加研究项目目录（可多次指定）")
    cmd.add_argument("--readings", action="append", default=[], help="附加精读档案父目录（可多次指定）")
    cmd.add_argument("--sources", action="append", default=[], help="附加原件目录（可多次指定）")
    cmd.add_argument("--backend", choices=("pi", "packets", "codex"), default=None, help="模型运行后端（pi / packets / codex）")
    cmd.add_argument("--model", dest="global_model", default=None, help="深度模型（默认 magpie/kimi-code-cn/k3.1-pro）")
    cmd.add_argument("--fast-model", default=None, help="快速模型（默认 magpie/opendesign/deepseek-v4.1-flash）")
    cmd.add_argument("--thinking", default=None, help="思考深度（high / medium / low）")
    group = cmd.add_subparsers(dest="action", required=True)
    group.add_parser("projects", help="查看当前接入的研究项目、精读目录与原件目录")
    link_cmd = group.add_parser("link", help="接入外部研究项目目录（写入本机 locus.local.json）")
    link_cmd.add_argument("project_dir", help="研究项目根目录路径")
    link_cmd.add_argument("--init-manifest", action="store_true", help="若项目内缺少 .locus.json 则自动创建")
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
    for command in ("inspect-reading", "publish-reading"):
        item = group.add_parser(command)
        item.add_argument("ident")
        if command == "inspect-reading":
            item.add_argument("--rev")
        else:
            item.add_argument("--reason", required=True)
            item.add_argument("--reviewer", required=True)
    new = group.add_parser("init", help="为一个或多份精读建立新专题草稿")
    new.add_argument("topic")
    new.add_argument("--title", required=True)
    new.add_argument("--question", required=True)
    new.add_argument("archives", nargs="+")
    add = group.add_parser("add", help="将另一份精读连接到现有专题草稿")
    add.add_argument("topic")
    add.add_argument("archives", nargs="+")
    match = group.add_parser("match", help="在新材料的已读节中找可对照的地标与原文")
    match.add_argument("topic")
    match.add_argument("archive")
    match.add_argument("--term", action="append", default=[])
    ready = group.add_parser("review", help="记录新档案结论或暂不采用的理由")
    ready.add_argument("topic")
    ready.add_argument("archive")
    ready.add_argument("--note", required=True)
    ready.add_argument("--place", action="append", default=[])
    lookup = group.add_parser("lookup", help="从已发布专题一次取回有关地标、原页和上游依据")
    lookup.add_argument("topic")
    lookup.add_argument("query")
    lookup.add_argument("--limit", type=int, default=2)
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
    propose.add_argument("--model", default=config.env("LOCUS_MODEL", "PALACE_MODEL", "gpt-6.2-astra"))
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
            p.add_argument("--reviewer", required=True)
            p.add_argument("--reason", required=True)
    group.add_parser("compile", help="本地索引精读、原文和已核读图谱")
    rl = group.add_parser("relabel", help="按所引依据确定性纠正成稿的声部标签，不调用模型（默认只预览）")
    rl.add_argument("work")
    rl.add_argument("--apply", action="store_true", help="保存纠正后的新版本，旧版本保留")
    # Zero-model kernel: fetch, verify, save. Output is JSON for any host agent.
    group.add_parser("k-index", help="内核：列出精读档案与未精读的分页原件（source-only），不调用模型")
    kr = group.add_parser("k-read", help="内核：按引用、页、节或检索词取材，不调用模型")
    kr.add_argument("work")
    kr.add_argument("--ref")
    kr.add_argument("--page", type=int, help="PDF 页序")
    kr.add_argument("--printed", type=int, help="印刷页码（仅原件，按推断的页码偏移换算）")
    kr.add_argument("--section")
    kr.add_argument("--query")
    kr.add_argument("--context", type=int, default=0, help="前后各带几页")
    kr.add_argument("--limit", type=int, default=20)
    kr.add_argument("--image", action="store_true", help="渲染该页图，返回本地路径")
    kr.add_argument("--raw", action="store_true", help="原件按内容流顺序抽取（双栏排版串栏时换用）")
    kv = group.add_parser("k-verify", help="内核：核验带〔work:ref〕标记的 Markdown 草稿（定位、逐字；支持度不做机械判断）")
    kv.add_argument("draft", help="草稿路径，或 - 读标准输入")
    kv.add_argument("--mask", action="append", default=[], help="撤证：列出依赖这条依据的句子（可多次）")
    kv.add_argument("--brief", action="store_true", help="只输出摘要和有问题的句子")
    kv.add_argument("--packet", action="store_true", help="输出给无工具复核会话用的 Markdown 复核包（句子+所引原文）")
    ks = group.add_parser("k-save", help="内核：原子归档草稿、证据快照与核验报告；--check 查已存稿是否失效")
    ks.add_argument("target", help="草稿路径（保存）或已存目录（配 --check）")
    ks.add_argument("--name", help="保存名（字母数字）")
    ks.add_argument("--host", help="自报宿主模型名，仅作元数据")
    ks.add_argument("--check", action="store_true")
    ks.add_argument("--waiver", help="未过 unslop 门槛仍要保存时，写明理由（至少 4 个字，随稿存档）")
    ks.add_argument("--before", help="unslop 改写之前的稿子，随稿存档，便于核对改写")
    kd = group.add_parser("k-diff", help="内核：对照底本列出改写可能改了意思的地方（风险清单，不判错）")
    kd.add_argument("old", help="底本或改写前的稿子")
    kd.add_argument("new", help="改写后的稿子")
    kd.add_argument("--retired", action="append", default=[], help="已撤说法，新稿出现即列为高风险（可多次）")
    kd.add_argument("--high", action="store_true", help="只列高风险项")
    ke = group.add_parser("k-export", help="内核：核证稿导出阅读版，一遍顺序编尾注，另存尾注到原句的映射")
    ke.add_argument("draft", help="带〔work:ref〕的核证稿")
    ke.add_argument("--out", required=True, help="阅读版输出路径")
    ke.add_argument("--map", help="尾注映射 JSON 路径（默认与阅读版同名，后缀 .notes.json）")
    ku = group.add_parser("k-unslop", help="内核：呈现前的硬门槛，机械检查 AI 写作痕迹（unslop 规则），不调用模型")
    ku.add_argument("draft", help="草稿路径，或 - 读标准输入")
    c = group.add_parser("compose", help="通读精读档案，自主策划、实渲自检并核对本作的视觉研读（默认 Pi Agent v2）")
    c.add_argument("work")
    c.add_argument("--question", default="", help="保存一条单独的续读")
    c.add_argument("--edition", default="", help="续读所承接的研读版本")
    c.add_argument("--ref", default="", help="续问的精读或原文片段")
    c.add_argument("--whole", action="store_true", help="从 --question 重读全篇，独立保存为个人版本")
    c.add_argument("--against", default="", help="全篇重读时比较同书另一版的推理与内容")
    c.add_argument("--figure", default="", help="从指定的本书图版开始续读")
    c.add_argument("--entry", default="", help="从指定的作品底稿条目继续思考")
    c.add_argument("--variant", default="", help="用新名称从统筹全篇重新编排。重试时使用同名")
    c.add_argument("--transfer", default="", help="借用另一作品的演练方法。填来源作品 id 并指定 --question")
    c.add_argument("--packets", action="store_true", help="本地生成待处理任务。在各 task.json 旁填写 answer.json 后重跑")
    c.add_argument("--check", action="store_true", help="核查当前版本的所有引用、图与论证，不调用模型")
    c.add_argument("--legacy", action="store_true", help="回退使用 v1 经典编创流程（默认使用 v2 自主策划流程）")

    con = group.add_parser("concept", help="带着一个概念或跨书追问穿梭多部作品，生成概念剧场与回读对照")
    con.add_argument("concept", help="概念名称或核心跨书问题（--check 时也可填 slug）")
    con.add_argument("--works", action="append", default=[], help="限定纳入的作品 id（可多次指定）")
    con.add_argument("--question", default="", help="补充跨书追问或重读问题")
    con.add_argument("--edition", default="", help="指定承接或核查的概念版本 id")
    con.add_argument("--whole", action="store_true", help="带着 --question 重编全篇概念研读，保存为个人分支")
    con.add_argument("--variant", default="", help="用新名称重新统筹编排概念剧场")
    con.add_argument("--packets", action="store_true", help="本地生成待处理任务。在各 task.json 旁填写 answer.json 后重跑")
    con.add_argument("--check", action="store_true", help="核查当前概念版本的跨书引用、回读与图台，不调用模型")

    prb = group.add_parser("probe", help="针对作品或概念研读的某一处就地查证问题（不重编全篇）")
    prb.add_argument("ident", help="作品 id 或概念 slug")
    prb.add_argument("--scope", choices=("work", "concept"), default="work", help="追查对象类型（work 或 concept）")
    prb.add_argument("--question", required=True, help="要就地查证的问题")
    prb.add_argument("--edition", default="", help="可选指定版本 id")
    prb.add_argument("--part", type=int, default=None, help="所属节或幕编号（从 1 开始）")
    prb.add_argument("--ref", default="", help="关联依据编号")
    prb.add_argument("--excerpt", default="", help="选中原文或段落摘录")

    res_cmd = group.add_parser("resonance", help="扫描或深度核查跨书呼应线索（新书是否值得重开旧作）")
    res_cmd.add_argument("--work", default="", help="指定新入或待核查的作品 id")
    res_cmd.add_argument("--target", default=None, help="可选指定对照的目标作品 id")
    res_cmd.add_argument("--deep", action="store_true", help="启动只读跨书深度核查与独立终审（需指定 --work）")

    group.add_parser("models", help="查看当前 Pi 双层运行配置与可用模型清单")

    ing = group.add_parser("ingest", help="导入任意 Markdown/文本作品并立即编译进入 Locus")
    ing.add_argument("file", help="Markdown 或文本文件路径")
    ing.add_argument("--title", required=True, help="作品标题")
    ing.add_argument("--creator", default="", help="作者")
    ing.add_argument("--domain", default="通用材料", help="学科或主题领域")
    ing.add_argument("--year", default="", help="年份或版本")
    ing.add_argument("--slug", default="", help="可选唯一标识")
    arg_cmd = group.add_parser("argdown", help="导出指定作品的标准 .argdown 纯文本论证源码")
    arg_cmd.add_argument("work", help="作品 id")
    arg_cmd.add_argument("--arg", default=None, help="可选推演 id")
    arg_cmd.add_argument("--part", type=int, help="导出编创读法的第几段（从1开始）")
    arg_cmd.add_argument("--edition", default="")
    for action in ("serve", "launch"):
        p = group.add_parser(action)
        p.add_argument("--port", default=DEFAULT_PORT, type=int)
        if action == "launch":
            p.add_argument("--open", action="store_true", help="打开默认浏览器")
    args = cmd.parse_args()
    config.configure(
        projects=args.project,
        readings=args.readings,
        sources=args.sources,
        backend=args.backend,
        model=args.global_model,
        fast_model=args.fast_model,
        effort=args.thinking,
    )
    runtime_overrides = {
        k: v
        for k, v in (
            ("backend", args.backend),
            ("model", args.global_model),
            ("fast_model", args.fast_model),
            ("effort", args.thinking),
        )
        if v is not None
    }
    if args.action == "projects":
        out(config.project_status(catalog.HOME))
    elif args.action == "link":
        out(config.register_project(args.project_dir, catalog.HOME, init_manifest=args.init_manifest))
    elif args.action.startswith("k-"):
        from engine import kernel
        if args.action == "k-unslop":
            from engine import unslop
            text = sys.stdin.read() if args.draft == "-" else Path(args.draft).read_text(encoding="utf-8")
            res = unslop.check(text)
            out(res)
            if not res["ok"]:
                raise SystemExit(1)
        elif args.action == "k-diff":
            from engine import kdiff
            res = kdiff.diff(Path(args.old).read_text(encoding="utf-8"), Path(args.new).read_text(encoding="utf-8"),
                             retired=args.retired)
            if args.high:
                res["risks"] = [r for r in res["risks"] if r["level"] == "high"]
            out(res)
        elif args.action == "k-export":
            from engine import kexport
            reading, notes = kexport.export(Path(args.draft).read_text(encoding="utf-8"))
            dest = Path(args.out)
            dest.write_text(reading, encoding="utf-8")
            mp = Path(args.map) if args.map else dest.with_suffix(".notes.json")
            notes["draft"], notes["reading"] = str(Path(args.draft).resolve()), str(dest.resolve())
            mp.write_text(json.dumps(notes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            out(dict(reading=str(dest), map=str(mp), notes=len(notes["notes"]), occurrences=notes["occurrences"],
                     leftover=notes["leftover"]))
            if notes["leftover"]:
                raise SystemExit(1)
        elif args.action == "k-index":
            out(kernel.index())
        elif args.action == "k-read":
            out(kernel.read(args.work, ref=args.ref, page=args.page, printed=args.printed, section=args.section,
                            query=args.query, context=args.context, limit=args.limit, image=args.image,
                            raw=args.raw))
        elif args.action == "k-verify":
            text = sys.stdin.read() if args.draft == "-" else Path(args.draft).read_text(encoding="utf-8")
            if args.packet:
                print(kernel.packet(text))
                return
            res = kernel.verify(text, mask=args.mask)
            if args.brief:
                res["sentences"] = [r for r in res["sentences"] if r["issues"] or
                                    any(not q["state"].startswith("verbatim") and q["state"] != "own-wording" for q in r["quotes"])]
            out(res)
        elif args.check:
            out(kernel.check_saved(args.target))
        else:
            if not args.name:
                raise SystemExit("k-save 需要 --name")
            out(kernel.save(Path(args.target).read_bytes(), args.name, host=args.host, waiver=args.waiver,
                            before=Path(args.before).read_bytes() if args.before else None))
    elif args.action == "relabel":
        from engine import relabel
        if args.apply:
            out(relabel.apply(args.work))
        else:
            row, _, changes, _ = relabel.plan(args.work)
            out(dict(work=args.work, edition=row["id"], changes=changes, applied=False))
    elif args.action == "compile":
        res = composition.compile_all()
        out({"compiled": res["compiled"], "works": len(res["corpus"]["works"]),
             "bridges": len(res["corpus"]["crossWork"]["bridges"]),
             "methodTransfers": len(res["corpus"]["crossWork"]["methodTransfers"])})
    elif args.action == "ingest":
        text = Path(args.file).read_text(encoding="utf-8")
        created = wiki.ingest_markdown(args.slug, args.title, args.creator, text, domain=args.domain, year=args.year)
        out({"id": created["id"], "title": created["title"], "arguments": len(created["arguments"]),
             "concepts": len(created["concepts"]), "explorables": len(created["explorables"])})
    elif args.action == "compose":
        try:
            use_packets = bool(args.packets or args.backend == "packets")
            if args.check:
                result = composition.open_edition(args.work, args.edition)
                if not result:
                    raise ValueError("尚无编创版本")
                composition.check_edition(result["content"], composition.folio.build(args.work))
            else:
                result = composition.produce(
                    args.work, question=args.question, token=args.edition, ref=args.ref,
                    whole=args.whole, against=args.against, figure=args.figure, entry=args.entry,
                    transfer={"work": args.transfer} if args.transfer else None,
                    fresh=args.variant, packets=use_packets, verbose=not use_packets,
                    legacy=args.legacy,
                    **runtime_overrides,
                )
            out({"edition": result["id"], "steps": len(result["content"]["parts"]),
                 "schemaVersion": result["content"].get("schemaVersion", 1),
                 "url": f"/studio?id={args.work}&edition={result['id']}"})
        except composition.PacketsNeeded as err:
            out({"tasks": err.paths})
    elif args.action == "concept":
        try:
            use_packets = bool(args.packets or args.backend == "packets")
            if args.check:
                slug = args.concept if SAFE_ID.fullmatch(args.concept) else concepts.slugify(args.concept)
                try:
                    result = concepts.open_concept(slug, args.edition)
                except ValueError:
                    derived = concepts.slugify(args.concept)
                    if slug != derived:
                        slug = derived
                        result = concepts.open_concept(slug, args.edition)
                    else:
                        raise
                if not result:
                    slug = concepts.slugify(args.concept)
                    result = concepts.open_concept(slug, args.edition)
                if not result:
                    raise ValueError("尚无跨书概念研读版本")
                content = result["content"]
                folios_by_id = {}
                for wid in content.get("works", []):
                    try:
                        folios_by_id[wid] = composition.folio.build(wid)
                    except ValueError:
                        folios_by_id[wid] = concepts._detached_concept_book(wid, content)
                concepts.check_concept(content, folios_by_id)
            else:
                result = concepts.produce_concept(
                    args.concept,
                    works=args.works,
                    question=args.question,
                    token=args.edition,
                    whole=args.whole,
                    fresh=args.variant,
                    packets=use_packets,
                    verbose=not use_packets,
                    runtime=runtime_overrides or None,
                )
            slug_out = result["content"]["slug"]
            out({"slug": slug_out, "edition": result["id"],
                 "works": result["content"].get("works", []),
                 "shifts": len(result["content"].get("shifts", [])),
                 "url": f"/studio?concept={slug_out}&edition={result['id']}"})
        except composition.PacketsNeeded as err:
            out({"tasks": err.paths})
    elif args.action == "probe":
        try:
            out(editorial.probe_local(
                args.scope,
                args.ident,
                question=args.question,
                edition=args.edition,
                part=args.part,
                ref=args.ref,
                excerpt=args.excerpt,
                runtime=runtime_overrides or None,
            ))
        except composition.PacketsNeeded as err:
            out({"tasks": err.paths})
    elif args.action == "resonance":
        try:
            if args.deep:
                if not args.work:
                    raise ValueError("深度跨书呼应核查需要指定 --work <work_id>")
                out(resonance.deep_resonance_check(
                    args.work,
                    args.target,
                    runtime=runtime_overrides or None,
                    packets=(args.backend == "packets"),
                ))
            else:
                if not args.work:
                    resonance.scan_local_resonance()
                loaded = resonance.load_resonance()
                if args.work:
                    cand = [
                        row for row in loaded.get("candidates", [])
                        if args.work in (row.get("newWorkId"), row.get("targetWorkId"))
                    ]
                    ver = [
                        row for row in loaded.get("verifiedInvitations", [])
                        if args.work in (row.get("newWorkId"), row.get("targetWorkId"))
                    ]
                    loaded = dict(loaded, candidates=cand, verifiedInvitations=ver, suggestions=[*ver, *cand])
                out(loaded)
        except composition.PacketsNeeded as err:
            out({"tasks": err.paths})
    elif args.action == "models":
        out({"runtime": config.runtime_config(), "models": runner.list_pi_models()})
    elif args.action == "argdown":
        print(composition.argument(args.work, args.arg, args.edition, args.part))
    elif args.action == "scan":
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
            work_diagrams = {}
            for f in sorted(diagrams.EXAMPLES.glob("*.json")):
                raw = read_json(f)
                if raw.get("work") == ident:
                    work_diagrams[f.stem] = diagrams.inspect(result, raw)["version"]
            if work_diagrams:
                result["diagrams"] = work_diagrams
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
        result = inquiries.inspect(args.ident, args.rev)
        out(result)
        if result["changed"]:
            sys.exit(1)
    elif args.action == "publish-reading":
        out({"release": inquiries.publish(args.ident, args.reason, args.reviewer)})
    elif args.action in ("init", "add"):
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
                              input=json.dumps(item, ensure_ascii=False), text=True)
        if proc.returncode:
            raise ValueError("查询工具需要支持 ES 模块的 Node.js")
    elif args.action == "review":
        out(review(folder(args.topic), args.archive, args.note, args.place))
    elif args.action == "topics":
        out(listed_topics())
    elif args.action == "freeze-baseline":
        out(freeze_baseline(args.topic))
    elif args.action in ("check", "impact"):
        path = folder(args.topic)
        topic, stamp = assemble(path)
        if args.action == "check" and topic.get("synthesis"):
            synthesis.validate_current(topic)
        out(impact(path, stamp) if args.action == "impact" else {
            "valid": True, "topic": args.topic,
            "sources": len(stamp["sources"]), "evidence": len(stamp["evidence"]), "places": len(stamp["places"]),
        })
    elif args.action == "build":
        t = time.perf_counter()
        m, new = publish(folder(args.topic), args.reason, args.reviewer)
        out({"release": m["release"], "new": new, "seconds": round(time.perf_counter() - t, 4), "affected": m["affected"]})
    elif args.action == "warm":
        t = time.perf_counter()
        out(dict(warm_pages(args.topic), seconds=round(time.perf_counter() - t, 4)))
    elif args.action == "history":
        path = folder(args.topic)
        rev = released(path)
        revisions = []
        while rev:
            m = read_json(rev / "manifest.json")
            revisions.append({k: m[k] for k in ("release", "at", "reviewer", "reason", "affected")})
            rev = path / "releases" / m["previous"] if m["previous"] else None
        out(revisions)
    elif args.action == "serve":
        serve(args.port)
    else:
        launch(
            args.port,
            args.open,
            projects=args.project,
            readings=args.readings,
            sources=args.sources,
            backend=args.backend,
            model=args.global_model,
            fast_model=args.fast_model,
            effort=args.thinking,
        )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"未完成：{exc}")
