import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def require(condition, why):
    if not condition:
        raise ValueError(why)


def check(args, proc):
    def rpc(method, params, n):
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if n:
            msg["id"] = n
        print(json.dumps(msg), file=proc.stdin, flush=True)
        if n:
            for line in proc.stdout:
                reply = json.loads(line)
                if reply.get("id") == n:
                    require("result" in reply, reply.get("error"))
                    return reply["result"]
            raise ValueError("Magpie MCP 断开")

    rpc("initialize", dict(protocolVersion="2025-03-26", capabilities={},
                           clientInfo=dict(name="Locus-eval", version="1")), 1)
    rpc("notifications/initialized", {}, None)
    session = "eval-" + uuid4().hex

    def tool(name, **kw):
        res = rpc("tools/call", dict(name=name, arguments=dict(id=args.artifact, **kw)), 2)
        text = res["content"][0]["text"]
        require(not res.get("isError"), text[:250])
        return text

    thread = json.loads(tool("artifact_comments", action="read", thread_id=args.thread))["thread"]
    require(thread["id"] == args.thread and thread["resolved"], "指定评论没有解决")
    require(any(c.get("agent") for c in thread["comments"][1:]), "缺宿主回复")
    selector = thread["anchor"]["path"]
    require(selector and thread["label"].strip() and args.expect.strip(), "缺定位信息或验收文本")
    rows = []
    for offset, folder in enumerate((args.before, args.after)):
        version = thread["version"] + offset
        with TemporaryDirectory() as tmp:
            tool("read_artifact", version=version, out_dir=tmp)
            data = (Path(tmp) / "index.html").read_bytes()
        require(data == (folder / "index.html").read_bytes(), f"第 {version} 版与本地文件不同")
        try:
            query = f"document.querySelector({json.dumps(selector)})?.textContent"
            result = json.loads(tool("artifact_repl", version=version, session=session, reset=True,
                                     action="eval", expression=query, width=args.width))
            value = result["result"].get("value")
            require(result["version"] == version and value, f"第 {version} 版找不到评论所指元素")
        finally:
            tool("artifact_repl", action="close", session=session)
        rows.append(dict(version=version, sha256=hashlib.sha256(data).hexdigest(), text=value))
    require(thread["label"] in rows[0]["text"], "评论位置不匹配原版")
    require(args.expect not in rows[0]["text"] and args.expect in rows[1]["text"], "所指元素未出现预期修改")
    print(json.dumps(dict(artifact=args.artifact, thread=args.thread, resolved=True, versions=rows),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Opt-in read-only evaluation of a real, element-pinned Magpie revision. No mock or publish."
    )
    parser.add_argument("artifact")
    parser.add_argument("thread")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--expect", required=True, help="应在评论所指元素新增的字句")
    parser.add_argument("--width", type=int, default=1280)
    args = parser.parse_args()
    for folder in (args.before, args.after):
        subprocess.run([sys.executable, str(ROOT / "locus.py"), "k-run", "check", str(folder),
                        "--require", "edition"], check=True, stdout=sys.stderr)
    try:
        with subprocess.Popen(["magpie", "mcp", "artifacts"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as proc:
            check(args, proc)
    except (OSError, KeyError, ValueError) as exc:
        sys.exit(f"验收失败：{exc}")
