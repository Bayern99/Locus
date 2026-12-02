"""A temporary loopback test port for measuring the visible browser, without editing frozen assets."""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
from urllib.parse import urlsplit

BENCH = Path(__file__).resolve().parent
sys.path.insert(0,str(BENCH.parent))
from engine.service import Handler, HOME
from engine.releases import write_json

class TestPage(Handler):
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/run":
            html=(HOME/"web/index.html").read_text().replace("</head>",
                '<script src="/measure-view.js"></script><script defer src="/foreground.js"></script></head>')
            return self.send_bytes(html.encode(),"text/html; charset=utf-8")
        if path in ("/measure-view.js","/foreground.js"):
            return self.send_file(BENCH/path[1:])
        return super().do_GET()

    def do_POST(self):
        origin="http://127.0.0.1:"+str(self.server.server_port)
        length=int(self.headers.get("Content-Length","0"))
        if self.path!="/result" or self.headers.get("Origin")!=origin or not 0<length<500000:
            self.send_error(403)
            return
        record=json.loads(self.rfile.read(length))
        write_json(self.server.destination,record)
        self.send_json({"saved":True})
        if record.get("completed") or record.get("failed"):
            threading.Thread(target=self.server.shutdown,daemon=True).start()

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output",type=Path)
    ap.add_argument("--port",type=int,default=8431)
    a=ap.parse_args()
    if a.output.exists():sys.exit("请为本次计时选择新的输出文件")
    with ThreadingHTTPServer(("127.0.0.1",a.port),TestPage) as server:
        server.destination=a.output
        print(f"http://127.0.0.1:{a.port}/run?mode=visual",flush=True)
        server.serve_forever()
