"""Measure ordinary learning pages on a dedicated loopback origin. No study responses."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import secrets
import sys
import threading
from urllib.parse import urlencode, urlsplit
import webbrowser

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from engine.reader import Reader
from engine.releases import released, folder, write_json
from engine.service import live


def signatures():
    files = [f for name in ("web", "reader") for f in sorted((ROOT / name).iterdir()) if f.is_file()]
    files += [ROOT / "engine/reader.py", HERE / "ui_probe.js", HERE / "ui_probe.py"]
    return {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


class Meter(Reader):
    """Use the same production markup and controls, with only the measurement script appended."""
    def do_GET(self):
        if self.path == "/ui_probe.js":
            return self.send_file(HERE / "ui_probe.js")
        return super().do_GET()

    def send_bytes(self, data, mime, status=200):
        if self.path in self.server.runs and mime.startswith("text/html"):
            tag = b'<script type="module" src="/ui_probe.js"></script>'
            data = data.replace(b"</head>", tag + b"</head>")
        return super().send_bytes(data, mime, status)

    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        s = self.server
        if self.headers.get("Origin") != s.origin or self.path not in s.runs or not 0 < size < 5_000_000:
            return self.send_error(403)
        result = json.loads(self.rfile.read(size))
        if result["release"] != s.runs[self.path]:
            return self.send_error(400)
        s.report["runs"][result["release"]] = result
        if result.get("done"):
            s.runs.pop(self.path)
        finish = not s.runs or bool(result.get("error"))
        if finish:
            s.report["matchingCode"] = s.report["files"] == signatures()
            s.report["completed"] = not s.runs and s.report["matchingCode"] and not result.get("error")
        write_json(s.output, s.report)
        url = s.back if finish else next(iter(s.runs))
        self.send_json({"next": url if result.get("done") else ""})
        if finish:
            threading.Thread(target=s.shutdown, daemon=True).start()


def run(args):
    if args.output.exists():
        raise ValueError("已有输出文件，请选一个新路径")
    if args.port == 8427:
        raise ValueError("设备检验需要独立端口")
    versions = args.release
    if not versions:
        recent = released(folder(args.topic))
        _, manifest = live(args.topic, recent.name)
        versions = [v for v in (manifest.get("previous"), recent.name) if v]
    for version in versions:
        t, _ = live(args.topic, version)
        if not t.get("synthesis"):
            raise ValueError("请选择带论证结构的发布版本")
    if args.samples < 1:
        raise ValueError("计时次数应为正数")
    with ThreadingHTTPServer(("127.0.0.1", args.port), Meter) as server:
        server.origin = f"http://127.0.0.1:{server.server_port}"
        server.output = args.output
        server.report = {"topic":args.topic,"timeUTC":datetime.now(timezone.utc).isoformat(),
                         "human":False,"warmup":2,"samplesPerClaimAndMode":args.samples,
                         "runs":{},"files":signatures(),"completed":False}
        server.runs = {"/?" + urlencode({"topic": args.topic, "release":v, "samples":args.samples,
                                         "trial":secrets.token_hex(8)}):v for v in versions}
        server.back = ""
        if args.back:
            topic, _, station = args.back.partition("#")
            if not any(p["id"] == station for p in live(topic)[0]["places"]):
                raise ValueError("回到的地标不存在")
            server.back = "http://127.0.0.1:8427/?" + urlencode({"topic":topic}) + "#" + station
        url=server.origin+next(iter(server.runs))
        print(url,flush=True)
        if args.open:
            webbrowser.open(url, new=2)
        server.serve_forever()
    if not server.report["completed"]:
        raise SystemExit("检验未完成，见输出文件")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topic")
    parser.add_argument("output", type=Path)
    parser.add_argument("--release", action="append", help="按测量顺序重复给出版本；默认前版及当前版")
    parser.add_argument("--port", type=int, default=8440)
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--open", action="store_true", help="在默认浏览器中打开本地测量页面")
    parser.add_argument("--back", help="完成后在同一窗口返回正式学习端口，格式为 专题ID#地标ID")
    run(parser.parse_args())
