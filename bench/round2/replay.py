"""Execute a frozen input stage via the public CLI. Acceptance follows separate inspection."""

import argparse
from pathlib import Path
import json
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument("spec", type=Path)
parser.add_argument("stage", choices=("initial", "addition"))
parser.add_argument("logfile", type=Path)
args = parser.parse_args()
base = Path(__file__).resolve().parent
task = json.loads(args.spec.read_text())
phase = task[args.stage]
actions = []
if args.stage == "initial":
    actions.append(
        [
            "init",
            task["id"],
            "--title",
            task["title"],
            "--question",
            task["question"],
            *phase,
        ]
    )
else:
    actions.append(["add", task["id"], *phase])
pages = []
for k, v in phase.items():
    pages.extend(["--pages", k + ":" + (",".join(str(n) for n in v))])
actions.append(["propose", task["id"], *pages])
elapsed = []
if args.logfile.exists():
    sys.exit("请另选运行记录文件")
for cli in actions:
    start = time.perf_counter()
    p = subprocess.run(
        [sys.executable, str(base.parents[1] / "palace.py"), *cli],
        capture_output=True,
        text=True,
    )
    elapsed.append(
        {
            "command": cli,
            "seconds": round(time.perf_counter() - start, 3),
            "exit": p.returncode,
            "stdout": p.stdout,
            "stderr": p.stderr,
        }
    )
    args.logfile.write_text(json.dumps(elapsed, ensure_ascii=False, indent=2) + "\n")
    print(p.stdout or p.stderr, flush=True)
    if p.returncode:
        sys.exit(p.returncode)
