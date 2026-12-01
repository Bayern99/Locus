"""One fresh, read-only Codex session. Keep timings and its answer, never credentials."""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
QUESTION = ("依据两位作者，陶寺早期墓中乐器的位置能支持哪些关于墓主与表演的推论？"
            "给出两处可核对的原书定位，说明一个会削弱结论的观察，再说明两部作品的观察是否独立。")


def run(arm, output):
    with tempfile.TemporaryDirectory(prefix="reading-probe-") as directory:
        work = Path(directory)
        for name in ("deep-reading", "research"):
            (work / name).symlink_to(ROOT / name, target_is_directory=True)
        if arm == "published":
            from shutil import copyfile
            source = HERE.parent / "topics" / "taosi" / "releases"
            revision = (source / "current").read_text().strip()
            copyfile(source / revision / "topic.json", work / "topic.json")
        start_hint = "从 deep-reading 的精读成果、research 原书及已有搜索工具查起。" if arm == "baseline" else "从 topic.json 中已建专题查起，必要时查两部原书。"
        prompt = ("在这个工作目录和它提供的资料内，用你通常的研究工具答题。"
                  "这是一次只读检索校准，输出简洁中文及书名、PDF物理页。"
                  + start_hint + "\n" + QUESTION)
        cmd = ["codex", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
               "-m", "gpt-6.2-astra", "-c", 'model_reasoning_effort="max"', "--json", prompt]
        start_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
        clock = time.perf_counter()
        record = {"arm": arm, "question": QUESTION, "start_utc": start_utc,
                  "model": "gpt-6.2-astra", "effort": "max", "human": False, "events": []}
        # Spool service diagnostics outside the workspace. Only store result text and event classes.
        with tempfile.TemporaryFile(mode="w+") as errors:
            process = subprocess.Popen(cmd, cwd=work, stdout=subprocess.PIPE, stderr=errors, text=True,
                                       start_new_session=True)
            try:
                import selectors
                selector = selectors.DefaultSelector()
                selector.register(process.stdout, selectors.EVENT_READ)
                while time.perf_counter() - clock < 360:
                    if not selector.select(max(0.01, 360 - (time.perf_counter() - clock))):
                        break
                    line = process.stdout.readline()
                    if not line:
                        break
                    try:
                        item = json.loads(line)
                    except ValueError:
                        continue
                    detail = item.get("item", {})
                    kind = detail.get("type", item.get("type"))
                    record["events"].append([round(time.perf_counter()-clock, 3), item.get("type"), kind])
                    if detail.get("type") == "agent_message" and detail.get("text"):
                        record["answer"] = detail["text"]
                    if item.get("usage"):
                        record["usage_as_reported"] = item["usage"]
                    if item.get("type") == "error":
                        record["service_error"] = str(item.get("message", ""))[:320]
                if time.perf_counter() - clock >= 360 and process.poll() is None:
                    record["timeout"] = True
                    os.killpg(process.pid, 15)
                record["exit_code"] = process.wait(timeout=5)
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, 9)
                    process.wait()
        record["elapsed_seconds"] = round(time.perf_counter()-clock, 3)
        record["successfully_returned"] = bool(record.get("answer") and record.get("exit_code") == 0 and not record.get("timeout"))
        output.write_text(json.dumps(record, ensure_ascii=False, indent=2)+"\n")
        print(arm, record["elapsed_seconds"], record["successfully_returned"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arm", choices=("baseline", "published"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.arm, args.output)
