"""Compare additional screenshots with their transcription on the frozen transfer task."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from random import SystemRandom
from tempfile import TemporaryDirectory, TemporaryFile
import argparse
import json
import os
import signal
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
PALACE = HERE.parents[2]
TRANSFER = HERE.parent / "transfer"
sys.path.insert(0, str(TRANSFER))
import run as transfer

from engine import generation, reasons
from engine.catalog import canonical

FEATURES = ("shell_tool", "unified_exec", "apps", "plugins", "memories",
            "multi_agent", "multi_agent_v2", "image_generation", "view_image")
SCREENSHOTS = PALACE / ".cache" / "round6"
TIMEOUT = transfer.TIMEOUT
PNG = b"\x89PNG\r\n\x1a\n"

def save(file, value):
    (HERE / file).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def attempt(prompt, images):
    """Apply the transfer harness's generation restrictions, with optional image attachments."""
    digest = transfer.fingerprint
    data = prompt.encode()
    start = time.perf_counter()
    stats = dict(at=datetime.now(timezone.utc).isoformat(), model=transfer.MODEL,
                 effort=transfer.EFFORT, timeoutSeconds=TIMEOUT, ok=False, usage=None,
                 error=None, toolEvents=[], exitCode=None, promptSha256=digest(data),
                 promptChars=len(prompt), imageSha256=[digest(i) for i in images])
    answer = None
    try:
        with TemporaryDirectory(prefix="palace-visual-") as temp, TemporaryFile() as events:
            root = Path(temp)
            schema = root / "answer.json"
            schema.write_bytes(canonical(transfer.RESPONSE))
            command = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
                       "--sandbox", "read-only", "--json", "-m", transfer.MODEL,
                       "-c", "model_reasoning_effort=" + json.dumps(transfer.EFFORT),
                       "-c", 'web_search="disabled"', "--output-schema", str(schema)]
            for feature in FEATURES:
                command.extend(("--disable", feature))
            if images:
                attachments = []
                for index, image in enumerate(images, 1):
                    path = root / f"material-{index}.png"
                    path.write_bytes(image)
                    attachments.append(str(path))
                command.extend(("--image", *attachments))
            with subprocess.Popen(command + ["--", "-"], cwd=root, start_new_session=True,
                                  stdin=subprocess.PIPE, stdout=events, stderr=subprocess.DEVNULL) as process:
                try:
                    process.communicate(input=data, timeout=TIMEOUT)
                except subprocess.TimeoutExpired:
                    stats["error"] = "生成超时"
                finally:
                    if process.poll() is None:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    stats["exitCode"] = process.wait()
            reply = generation._events(events, stats)
            if stats["toolEvents"]:
                raise ValueError("发现工具调用")
            if not stats["error"]:
                if stats["exitCode"] != 0 or not reply:
                    raise ValueError("Codex 未完成输出")
                answer = json.loads(reply)
                if not isinstance(answer, dict) or set(answer) != set(transfer.RESPONSE["properties"]):
                    raise ValueError("Codex 输出的字段不符合预定结构")
                if not all(isinstance(s, str) and s.strip() for s in answer.values()):
                    raise ValueError("Codex 输出含未填文本")
                stats.update(ok=True, responseChars=len(reply), responseSha256=digest(reply.encode()))
    except (OSError, ValueError) as error:
        stats["error"] = str(error)
        answer = None
    stats["elapsedSeconds"] = round(time.perf_counter() - start, 3)
    return answer, stats

def compare(case, row, pages):
    digest = transfer.fingerprint
    fixture = PALACE / "atlas" / "reasons" / "oracle.json"
    fixture_bytes = fixture.read_bytes()
    current = json.loads(fixture_bytes)
    reasons.inspect(row, current)
    if current["selection"]["pages"] != case["pages"]:
        raise ValueError("新版材料与原题的页码不一致")
    reading = {"answer": current["answer"],
               "usage": "Sources provide observations. Each rule requires all its from premises and supports its to claim. Distinct rules to one claim can each provide a complete reason. A challenge can question a claim or the rule that connects premises."}
    common = transfer.response_prompt(case, pages, reading)
    images = []
    text = []
    audit = []
    snapshots = ["暂停凤雏接触的推法", "武丁是年代还是当事人", "《无逸》怎样使用沉默"]
    for index, condition in enumerate(snapshots, 1):
        shot = SCREENSHOTS / f"s{index}.png"
        copy = shot.with_suffix(".txt")
        frame, transcription = shot.read_bytes(), copy.read_text(encoding="utf-8")
        if not frame.startswith(PNG) or not transcription.strip():
            raise ValueError(f"第 {index} 屏缺截图或文字")
        if any(excerpt in transcription for excerpt in (case["question"], *(a["text"] for a in case["anchors"]))):
            raise ValueError(f"第 {index} 屏有题面或评分目标")
        images.append(frame)
        text.append(f"第 {index} 屏\n{transcription.strip()}")
        audit.append(dict(view=condition, image=str(shot.relative_to(PALACE)),
                          imageSha256=digest(frame), pixels=struct.unpack(">II", frame[16:24]),
                          textSha256=digest(transcription.encode())))
    visible = "\n\n".join(text) + "\n"
    (HERE / "可见文字.txt").write_text(visible, encoding="utf-8")
    conditions = {
        "new": (common, ()),
        "visual": (common, tuple(images)),
        "transcription": (common + "\n\n产品中的补充读法\n" + visible, ()),
    }
    types = list(conditions)
    SystemRandom().shuffle(types)
    assignment = {f"V-{index}": kind for index, kind in enumerate(types, 1)}
    save("分组.json", dict(at=datetime.now(timezone.utc).isoformat(),
                          model=transfer.MODEL, effort=transfer.EFFORT, timeout=TIMEOUT,
                          cli=subprocess.run(["codex", "--version"], capture_output=True, text=True, check=True).stdout.strip(),
                          assignment=assignment, pages=case["pages"], snapshots=audit,
                          questionSha256=digest((TRANSFER / "题本.json").read_bytes()),
                          protocolSha256=digest((HERE / "条件.md").read_bytes()),
                          transferRunnerSha256=digest((TRANSFER / "run.py").read_bytes()),
                          runnerSha256=digest(Path(__file__).read_bytes()),
                          pagesSha256=digest(canonical(pages)), commonSha256=digest(common.encode()),
                          currentVersionSha256=digest(fixture_bytes), version=reasons.inspect(row, current)["version"],
                          transcriptionSha256=digest(visible.encode()),
                          promptSha256={n: digest(conditions[key][0].encode()) for n, key in assignment.items()}))
    def answer(item):
        number, key = item
        return number, attempt(*conditions[key])
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = dict(pool.map(answer, assignment.items()))
    save("匿名原答.json", {n: a for n, (a, s) in results.items() if s["ok"]})
    save("调用记录.json", {n: s for n, (_, s) in results.items()})
    print([(n, d["ok"], d["elapsedSeconds"], d["error"]) for n, (_, d) in results.items()])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["compare", "judge"])
    args = parser.parse_args()
    outputs = ("匿名原答.json", "分组.json", "调用记录.json") if args.step == "compare" else ("盲评.json", "评分会话.json")
    if any((HERE / f).exists() for f in outputs):
        raise ValueError("已有记录，比较只执行一次")
    case = transfer.read(TRANSFER / "题本.json")
    row, pages = transfer.book(case)
    if args.step == "compare":
        compare(case, row, pages)
    else:
        # Reuse the original blind judge, with its files isolated in this run directory.
        transfer.HERE = HERE
        transfer.judge(case, pages)

if __name__ == "__main__":
    main()
