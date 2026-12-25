"""Pluggable LLM runtime for Locus supporting Pi Agent, offline packets, and opt-in Codex."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import tempfile
import threading
import time

from . import catalog, config, releases

CACHE_VERSION = 2
MAX_REPAIR_ATTEMPTS = 3

_MODELS_LOCK = threading.Lock()
_MODELS_CACHE = None

_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*\n?([\s\S]*?)```", re.IGNORECASE)


class PacketsNeeded(Exception):
    """Raised in --packets mode when one or more task packets still lack answer.json."""

    def __init__(self, paths):
        self.paths = list(paths)
        super().__init__(", ".join(str(p) for p in self.paths))


def _require(ok, why):
    if not ok:
        raise ValueError(why)


def _same_enum(a, b):
    if (type(a) is bool) != (type(b) is bool):
        return False
    return a == b


def _matches_type(value, kind):
    if kind == "string":
        return type(value) is str
    if kind == "integer":
        return type(value) is int
    if kind == "number":
        return type(value) in (int, float) and math.isfinite(value)
    if kind == "boolean":
        return type(value) is bool
    if kind == "object":
        return type(value) is dict
    if kind == "array":
        return type(value) is list
    if kind == "null":
        return value is None
    raise ValueError(f"不支持的 schema 类型: {kind!r}")


def check_shape(value, schema):
    """Strictly validate value against a JSON schema subset."""
    if schema is None:
        return
    if "type" in schema:
        expected = schema["type"]
        if isinstance(expected, (list, tuple)):
            if not any(_matches_type(value, k) for k in expected):
                raise ValueError(f"需要 {'/'.join(expected)}")
        else:
            if not _matches_type(value, expected):
                raise ValueError(f"需要 {expected}")
    if "enum" in schema:
        opts = schema["enum"]
        if not any(_same_enum(value, opt) for opt in opts):
            raise ValueError(f"未知枚举值 {value!r}")
    if type(value) is dict and "properties" in schema:
        props = schema["properties"]
        if schema.get("additionalProperties", False) is False:
            if value.keys() != props.keys():
                diff = sorted(value.keys() ^ props.keys())
                raise ValueError(f"字段缺失或多余 {diff}")
        else:
            req = set(schema.get("required", ()))
            missing = sorted(req - set(value.keys()))
            if missing:
                raise ValueError(f"缺少必填字段 {missing}")
        for key, spec in props.items():
            if key in value:
                check_shape(value[key], spec)
    elif type(value) is list:
        if "minItems" in schema and len(value) < int(schema["minItems"]):
            raise ValueError(f"数组长度不能少于 {schema['minItems']}")
        if "maxItems" in schema and len(value) > int(schema["maxItems"]):
            raise ValueError(f"数组长度不能多于 {schema['maxItems']}")
        if "items" in schema:
            for member in value:
                check_shape(member, schema["items"])


def _reject_nonfinite(constant):
    raise ValueError(f"非法 JSON 常量: {constant}")


def _loads_strict(text):
    return json.loads(text, parse_constant=_reject_nonfinite)


def extract_json(text):
    """Extract a strict JSON object or array from raw text or a fenced JSON block."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("模型返回为空")
    stripped = text.strip()
    try:
        parsed = _loads_strict(stripped)
    except ValueError:
        parsed = None
    if isinstance(parsed, (dict, list)):
        return parsed

    for match in _FENCED_JSON_RE.finditer(stripped):
        candidate = match.group(1).strip()
        if not candidate:
            continue
        try:
            parsed = _loads_strict(candidate)
        except ValueError:
            continue
        if isinstance(parsed, (dict, list)):
            return parsed

    decoder = json.JSONDecoder(parse_constant=_reject_nonfinite)
    for idx, ch in enumerate(stripped):
        if ch not in "{[":
            continue
        try:
            parsed, end = decoder.raw_decode(stripped, idx)
        except ValueError:
            continue
        if isinstance(parsed, (dict, list)) and not stripped[end:].strip():
            return parsed

    raise ValueError("无法从输出中提取有效 JSON 对象或数组")


def list_pi_models(refresh=False):
    """Run `pi --list-models`, parse model metadata columns, and cache in memory."""
    global _MODELS_CACHE
    with _MODELS_LOCK:
        if not refresh and _MODELS_CACHE is not None:
            return [dict(item) for item in _MODELS_CACHE]

    try:
        proc = subprocess.run(
            ["pi", "--list-models"],
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=30,
            check=False,
        )
    except OSError:
        return []

    if proc.returncode != 0:
        return []

    models = []
    for raw_line in (proc.stdout or "").splitlines():
        line = raw_line.strip()
        if not line or set(line) <= {"-", " "}:
            continue
        parts = line.split()
        if len(parts) < 6:
            continue
        if parts[0].lower() == "provider" and parts[1].lower() == "model":
            continue
        provider, model_id, context, max_out, thinking, images = parts[:6]
        models.append(
            {
                "provider": provider,
                "model": model_id,
                "spec": f"{provider}/{model_id}",
                "context": context,
                "maxOut": max_out,
                "thinking": thinking.lower() in {"yes", "true", "1"},
                "images": images.lower() in {"yes", "true", "1"},
            }
        )

    with _MODELS_LOCK:
        _MODELS_CACHE = models
        return [dict(item) for item in _MODELS_CACHE]


def _extract_content_text(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    chunks = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            txt = block.get("text")
            if isinstance(txt, str):
                chunks.append(txt)
    return "".join(chunks)


def _extract_tool_result_text(result):
    if isinstance(result, str):
        return result
    if not isinstance(result, dict):
        return ""
    txt = _extract_content_text(result.get("content"))
    if txt:
        return txt
    sc = result.get("structuredContent")
    if isinstance(sc, str):
        return sc
    if sc is not None:
        return json.dumps(sc, ensure_ascii=False)
    return ""


def _summarize_tool_call(entry):
    tool = entry["tool"]
    path = entry["path"]
    args = entry["args"]
    text = entry["resultText"]
    lines = len(text.splitlines()) if text else 0
    if entry["isError"]:
        first_line = text.strip().splitlines()[0][:120] if text.strip() else "error"
        return f"{tool} {path or '.'} [error: {first_line}]"
    if tool == "read":
        span = ""
        if args.get("offset") or args.get("limit"):
            span = f" (offset={args.get('offset', 1)}, limit={args.get('limit', 'all')})"
        return f"read {path or '.'}{span} -> {len(text)} chars"
    if tool == "grep":
        pat = args.get("pattern", "")
        return f"grep {pat!r} in {path or '.'} -> {lines} lines"
    if tool == "find":
        pat = args.get("pattern", "")
        return f"find {pat!r} in {path or '.'} -> {lines} entries"
    if tool == "ls":
        return f"ls {path or '.'} -> {lines} entries"
    return f"{tool} {path}".strip()


def _empty_usage():
    return {
        "input": 0,
        "output": 0,
        "cacheRead": 0,
        "cacheWrite": 0,
        "reasoning": 0,
        "totalTokens": 0,
        "cost": {"total": 0.0},
    }


def _merge_usage(acc, usage):
    if not isinstance(usage, dict):
        return False
    seen = False
    for key in ("input", "output", "cacheRead", "cacheWrite", "reasoning", "totalTokens"):
        val = usage.get(key)
        if isinstance(val, (int, float)) and type(val) is not bool:
            acc[key] += int(val)
            seen = True
    cost = usage.get("cost")
    if isinstance(cost, dict):
        total = cost.get("total")
        if isinstance(total, (int, float)) and type(total) is not bool:
            acc["cost"]["total"] = round(acc["cost"]["total"] + float(total), 8)
            seen = True
    return seen


class _PiJsonlAccumulator:
    """Incrementally parse Pi v1.7.0 `--mode json` JSONL events."""

    def __init__(self, event_cb=None):
        self.event_cb = event_cb
        self.assistant_texts = []
        self.stream_text_chunks = []
        self.last_stop_reason = None
        self.error_message = ""
        self.aborted = False
        self.provider = ""
        self.model = ""
        self.usage = _empty_usage()
        self.saw_usage = False
        self.agent_end_messages = None
        self.tool_starts = 0
        self._tools_by_id = {}
        self._tool_order = []
        self._fallback_tool_calls = []

    def feed_line(self, raw_line):
        line = (raw_line or "").strip()
        if not line or not line.startswith("{"):
            return None
        try:
            event = json.loads(line)
        except ValueError:
            return None
        if not isinstance(event, dict):
            return None

        if self.event_cb is not None:
            self.event_cb(event)

        etype = event.get("type")
        if etype == "error":
            err = event.get("error") or event.get("message") or event.get("errorMessage")
            if err:
                self.error_message = str(err)
        elif etype == "agent_settled":
            if event.get("aborted"):
                self.aborted = True
                if not self.error_message:
                    self.error_message = "Pi 运行已中止"
        elif etype == "message_start":
            msg = event.get("message")
            if isinstance(msg, dict) and msg.get("role") == "assistant":
                self.stream_text_chunks = []
        elif etype == "message_update":
            ame = event.get("assistantMessageEvent")
            if isinstance(ame, dict) and ame.get("type") == "text_delta":
                delta = ame.get("delta")
                if isinstance(delta, str):
                    self.stream_text_chunks.append(delta)
        elif etype == "message_end":
            msg = event.get("message")
            if isinstance(msg, dict) and msg.get("role") == "assistant":
                self._consume_assistant_message(msg)
        elif etype == "tool_execution_start":
            self.tool_starts += 1
            call_id = event.get("toolCallId") or f"call-{len(self._tool_order)}"
            tool_name = str(event.get("toolName") or "")
            args = event.get("args") if isinstance(event.get("args"), dict) else {}
            entry = {
                "id": call_id,
                "tool": tool_name,
                "path": str(args.get("path") or ""),
                "args": args,
                "resultText": "",
                "isError": False,
                "durationMs": None,
            }
            self._tools_by_id[call_id] = entry
            self._tool_order.append(entry)
        elif etype == "tool_execution_end":
            call_id = event.get("toolCallId")
            tool_name = str(event.get("toolName") or "")
            entry = self._tools_by_id.get(call_id) if call_id else None
            if entry is None:
                entry = {
                    "id": call_id or f"call-{len(self._tool_order)}",
                    "tool": tool_name,
                    "path": "",
                    "args": {},
                    "resultText": "",
                    "isError": False,
                    "durationMs": None,
                }
                self._tools_by_id[entry["id"]] = entry
                self._tool_order.append(entry)
            entry["isError"] = bool(event.get("isError"))
            entry["durationMs"] = event.get("durationMs")
            entry["resultText"] = _extract_tool_result_text(event.get("result"))
        elif etype == "agent_end":
            msgs = event.get("messages")
            if isinstance(msgs, list):
                self.agent_end_messages = msgs
        return event

    def _consume_assistant_message(self, msg):
        if msg.get("provider"):
            self.provider = str(msg["provider"])
        if msg.get("model"):
            self.model = str(msg["model"])
        if msg.get("stopReason"):
            self.last_stop_reason = str(msg["stopReason"])
        if msg.get("errorMessage"):
            self.error_message = str(msg["errorMessage"])
        elif msg.get("stopReason") == "error" and not self.error_message:
            self.error_message = "Pi 模型返回错误状态"
        if _merge_usage(self.usage, msg.get("usage")):
            self.saw_usage = True

        content = msg.get("content")
        txt = _extract_content_text(content)
        if txt:
            self.assistant_texts.append(txt)
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "toolCall":
                    args = block.get("arguments") if isinstance(block.get("arguments"), dict) else {}
                    self._fallback_tool_calls.append(
                        {
                            "id": str(block.get("id") or f"tc-{len(self._fallback_tool_calls)}"),
                            "tool": str(block.get("name") or ""),
                            "path": str(args.get("path") or ""),
                            "args": args,
                            "resultText": "",
                            "isError": False,
                            "durationMs": None,
                        }
                    )

    def result(self):
        if not self.assistant_texts and self.agent_end_messages:
            for msg in self.agent_end_messages:
                if isinstance(msg, dict) and msg.get("role") == "assistant":
                    self._consume_assistant_message(msg)
        if not self.assistant_texts and self.stream_text_chunks:
            streamed = "".join(self.stream_text_chunks).strip()
            if streamed:
                self.assistant_texts.append(streamed)

        tools = self._tool_order if self._tool_order else self._fallback_tool_calls
        tool_trace = [
            {
                "tool": entry["tool"],
                "path": entry["path"],
                "summary": _summarize_tool_call(entry),
            }
            for entry in tools
        ]
        tool_snippets = []
        for entry in tools:
            snippet = entry["resultText"].strip()
            if snippet:
                tool_snippets.append(
                    {
                        "tool": entry["tool"],
                        "path": entry["path"],
                        "excerpt": snippet[:1500],
                    }
                )

        final_text = self.assistant_texts[-1] if self.assistant_texts else ""
        return {
            "text": final_text,
            "allTexts": list(self.assistant_texts),
            "stopReason": self.last_stop_reason,
            "error": self.error_message,
            "aborted": self.aborted,
            "usage": self.usage if self.saw_usage else None,
            "toolTrace": tool_trace,
            "toolSnippets": tool_snippets,
            "provider": self.provider,
            "model": self.model,
        }


def _parse_pi_jsonl(lines_or_text, event_cb=None):
    """Parse Pi JSONL output string or line iterable into text, usage, errors, and toolTrace."""
    acc = _PiJsonlAccumulator(event_cb=event_cb)
    lines = lines_or_text.splitlines() if isinstance(lines_or_text, str) else lines_or_text
    for line in lines:
        acc.feed_line(line)
    return acc.result()


def _kill_process_group(proc):
    try:
        if proc.poll() is None and isinstance(getattr(proc, "pid", None), int):
            os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.kill()
        except Exception:
            pass


def _run_pi_process(cmd, *, cwd, timeout, event_cb=None, job=None, max_tool_calls=None):
    acc = _PiJsonlAccumulator(event_cb=event_cb)
    timed_out = threading.Event()
    stopped_by_job = threading.Event()
    limit_hit = threading.Event()

    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as stderr_file:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=stderr_file,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
        )

        def _on_timeout():
            timed_out.set()
            _kill_process_group(proc)

        timer = None
        if timeout and timeout > 0:
            timer = threading.Timer(timeout, _on_timeout)
            timer.daemon = True
            timer.start()

        exc_occurred = False
        try:
            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    if job and hasattr(job, "get") and job.get("stopping"):
                        stopped_by_job.set()
                        _kill_process_group(proc)
                        break
                    ev = acc.feed_line(raw_line)
                    if (
                        max_tool_calls is not None
                        and ev is not None
                        and ev.get("type") == "tool_execution_start"
                        and acc.tool_starts > max_tool_calls
                    ):
                        limit_hit.set()
                        # Drop the over-budget tool call from recorded trace before terminating.
                        if acc._tool_order:
                            dropped = acc._tool_order.pop()
                            acc._tools_by_id.pop(dropped["id"], None)
                        _kill_process_group(proc)
                        break
            else:
                out, _ = proc.communicate(timeout=timeout)
                for raw_line in (out or "").splitlines():
                    acc.feed_line(raw_line)
        except subprocess.TimeoutExpired:
            timed_out.set()
            _kill_process_group(proc)
        except BaseException:
            exc_occurred = True
            _kill_process_group(proc)
            raise
        finally:
            if timer is not None:
                timer.cancel()
            if exc_occurred or timed_out.is_set() or stopped_by_job.is_set() or limit_hit.is_set():
                _kill_process_group(proc)
            if proc.stdout is not None:
                try:
                    proc.stdout.close()
                except Exception:
                    pass
            returncode = proc.wait()
            stderr_file.seek(0)
            stderr_text = stderr_file.read().strip()

        if not stderr_text and getattr(proc, "stderr", None) is not None and proc.stderr is not stderr_file:
            try:
                stderr_text = proc.stderr.read().strip()
            except Exception:
                stderr_text = ""

    if stopped_by_job.is_set():
        raise ValueError("编创已暂停。重试会复用本次已完成的步骤。")

    parsed = acc.result()
    return {
        "parsed": parsed,
        "returncode": returncode,
        "stderr": stderr_text,
        "timedOut": timed_out.is_set(),
        "limitHit": limit_hit.is_set(),
    }


_PROVIDER_ERROR_RE = re.compile(
    r"\b(?:HTTP\s*(?:400|429|5\d\d)|content_filter|rate.?limit|not_found_error|service.?unavailable)\b"
    r"|considered high risk|request was rejected",
    re.IGNORECASE,
)


def _is_provider_failure(run_info):
    if run_info["timedOut"]:
        return True
    parsed = run_info["parsed"]
    if parsed["error"] or parsed["aborted"]:
        return True
    if run_info["returncode"] not in (0, None) and not run_info["limitHit"]:
        return True
    text = parsed["text"].strip()
    if not text and not run_info["limitHit"]:
        return True
    if _PROVIDER_ERROR_RE.search(run_info.get("stderr") or ""):
        return True
    if text and len(text) < 600 and "{" not in text and "[" not in text and _PROVIDER_ERROR_RE.search(text):
        return True
    return False


def _failure_message(run_info):
    if run_info["timedOut"]:
        return "Pi 调用超时。"
    parsed = run_info["parsed"]
    if parsed["error"]:
        return parsed["error"]
    if run_info["stderr"]:
        return run_info["stderr"][:500]
    text = parsed["text"].strip()
    if text and _PROVIDER_ERROR_RE.search(text):
        return text[:500]
    if run_info["returncode"] not in (0, None):
        return f"Pi 进程退出码 {run_info['returncode']}"
    return "Pi 未返回可用文本"


def _prepare_images(images):
    resolved = []
    hashes = []
    for img in images or ():
        if not img:
            continue
        p = Path(img).expanduser().resolve()
        if not p.is_file():
            raise ValueError(f"找不到图像文件: {p}")
        resolved.append(str(p))
        hashes.append(catalog.hash_file(p))
    return resolved, hashes


def _load_packet_assets(packet_dir):
    assets_path = packet_dir / "assets.json"
    if not assets_path.is_file():
        return []
    raw = catalog.read_json(assets_path)
    items = raw.get("assets", []) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise ValueError(f"assets.json 必须为列表或包含 assets 列表: {assets_path}")
    out = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"assets.json 条目必须为对象: {assets_path}")
        row = dict(item)
        row["provenance"] = "generated-illustration"
        row["notPrimaryEvidence"] = True
        out.append(row)
    return out


def _schema_prompt_suffix(prompt, schema):
    if schema is None:
        return prompt
    encoded = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
    if encoded in prompt:
        return prompt
    return (
        prompt
        + "\n\nOutput ONLY strict valid JSON matching this schema (exact keys, no extra keys, no prose):\n"
        + encoded
    )


def _repair_cue(reason, previous_text):
    cue = "\n\n上次输出未通过检查，请修正后给出完整 JSON。问题是: " + str(reason)[:500]
    if previous_text:
        snippet = previous_text.strip()
        if len(snippet) > 12000:
            snippet = snippet[:12000] + "\n...(truncated)"
        cue += "\n上一次的原稿:\n" + snippet
    return cue


def _save_rejected(cache_dir, key, name, answer, raw_text, stats, reason):
    if cache_dir is None:
        return
    rejected_dir = Path(cache_dir) / "rejected"
    rejected_dir.mkdir(parents=True, exist_ok=True)
    receipt = {
        "at": datetime.now(timezone.utc).isoformat(),
        "name": name,
        "reason": str(reason)[:950],
        "answer": answer,
        "rawText": raw_text[:20000] if isinstance(raw_text, str) else "",
        "stats": stats,
    }
    releases.write_json(rejected_dir / f"{key}-{secrets.token_hex(3)}.json", receipt)


def _try_load_cached(resp_path, schema, validate):
    if not resp_path or not resp_path.is_file():
        return None
    try:
        receipt = catalog.read_json(resp_path)
        answer = receipt["answer"]
        check_shape(answer, schema)
        if validate:
            validate(answer)
        stats = dict(receipt.get("stats") or {})
        stats["cached"] = True
        return answer, stats
    except (ValueError, KeyError, TypeError, OSError):
        return None


def _build_fallback_specs(cfg, tier, key_backend, primary_provider, primary_model, explicit_model):
    if key_backend == "codex":
        return []
    tier_cfg = cfg[tier]
    if explicit_model and (primary_provider, primary_model) != (tier_cfg["provider"], tier_cfg["model"]):
        return []
    raw = []
    fb = str(tier_cfg.get("fallbackModel") or "").strip()
    if fb:
        raw.append(fb)
    if tier == "deep" and fb == config.DEFAULT_DEEP_FALLBACK_MODEL:
        fast_fb = str(cfg.get("fast", {}).get("fallbackModel") or config.DEFAULT_FAST_FALLBACK_MODEL).strip()
        if fast_fb:
            raw.append(fast_fb)
    deduped = []
    seen = {(primary_provider, primary_model)}
    default_prov = config.DEFAULT_FAST_PROVIDER if tier == "fast" else config.DEFAULT_DEEP_PROVIDER
    for spec in raw:
        pair = config.parse_model_spec(spec, default_provider=default_prov)
        if pair[1] and pair not in seen:
            seen.add(pair)
            deduped.append(spec)
    return deduped


def _resolve_runtime(tier, backend, model, effort, packets):
    if tier not in ("deep", "fast"):
        raise ValueError(f"未知模型档位: {tier!r}")
    cfg = config.runtime_config()
    configured_backend = (backend or cfg["backend"] or "pi").strip().lower()
    is_packets = bool(packets) or configured_backend == "packets"
    key_backend = "pi" if configured_backend == "packets" else configured_backend

    tier_cfg = cfg[tier]
    explicit_model = bool(model and str(model).strip())
    if explicit_model:
        default_prov = "codex" if key_backend == "codex" else tier_cfg["provider"]
        provider, model_id = config.parse_model_spec(model, default_provider=default_prov)
    else:
        provider = tier_cfg["provider"]
        model_id = tier_cfg["model"]

    fallback_specs = _build_fallback_specs(cfg, tier, key_backend, provider, model_id, explicit_model)
    eff = str(effort).strip() if effort and str(effort).strip() else tier_cfg["effort"]
    return {
        "isPackets": is_packets,
        "backend": "packets" if is_packets else configured_backend,
        "keyBackend": key_backend,
        "provider": provider,
        "model": model_id,
        "effort": eff,
        "fallbackSpec": fallback_specs[0] if fallback_specs else "",
        "fallbackSpecs": fallback_specs,
    }


def _handle_packets(
    *,
    packet_dir,
    task_payload,
    schema,
    validate,
    rt,
    tier,
    images_list,
    prompt,
    resp_path,
    start,
):
    task_path = packet_dir / "task.json"
    reply_path = packet_dir / "answer.json"
    packet_dir.mkdir(parents=True, exist_ok=True)
    releases.write_json(task_path, task_payload)
    if not reply_path.is_file():
        raise PacketsNeeded([str(task_path)])

    answer = catalog.read_json(reply_path)
    try:
        check_shape(answer, schema)
        if validate:
            validate(answer)
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise ValueError(f"{reply_path} · {exc}") from exc

    assets = _load_packet_assets(packet_dir)
    stats = {
        "ok": True,
        "backend": "packets",
        "tier": tier,
        "provider": rt["provider"],
        "model": rt["model"],
        "effort": rt["effort"],
        "usage": None,
        "elapsedSeconds": round(time.perf_counter() - start, 3),
        "toolTrace": [],
        "imagePaths": images_list,
        "assets": assets,
        "origin": "packet",
        "promptChars": len(prompt),
        "promptSha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
    }
    if resp_path is not None:
        releases.write_json(resp_path, {"name": task_payload.get("name", ""), "answer": answer, "stats": stats})
    return answer, stats


def _run_codex_ask(prompt, schema, *, tier, rt, images_list, timeout, cache_dir, key, name, validate, job, start):
    from . import generation

    hint = ""
    last_reason = "Codex 未返回有效答案"
    for attempt in range(1 + MAX_REPAIR_ATTEMPTS):
        if job and hasattr(job, "get") and job.get("stopping"):
            raise ValueError("编创已暂停。重试会复用本次已完成的步骤。")
        answer, gen_stats = generation.run(
            _schema_prompt_suffix(prompt, schema) + hint,
            rt["model"],
            rt["effort"],
            timeout,
            schema=schema,
            images=images_list,
        )
        stats = {
            "ok": False,
            "backend": "codex",
            "tier": tier,
            "provider": "codex",
            "model": rt["model"],
            "effort": rt["effort"],
            "fallbackUsed": False,
            "attempts": attempt + 1,
            "usage": gen_stats.get("usage"),
            "elapsedSeconds": round(time.perf_counter() - start, 3),
            "toolTrace": [],
            "imagePaths": images_list,
            "assets": [],
            "promptChars": len(prompt),
            "promptSha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "error": gen_stats.get("error"),
        }
        try:
            _require(answer is not None, gen_stats.get("error") or "Codex 未返回答案")
            check_shape(answer, schema)
            if validate:
                validate(answer)
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            last_reason = str(exc)[:950]
            _save_rejected(cache_dir, key, name, answer, json.dumps(answer, ensure_ascii=False) if answer else "", stats, last_reason)
            hint = _repair_cue(last_reason, json.dumps(answer, ensure_ascii=False) if answer else "")
            if attempt == MAX_REPAIR_ATTEMPTS or (answer is None and gen_stats.get("exitCode") not in (0, None)):
                raise ValueError(f"{name or 'ask_json'} · {last_reason}") from exc
        else:
            stats["ok"] = True
            stats["elapsedSeconds"] = round(time.perf_counter() - start, 3)
            return answer, stats
    raise ValueError(f"{name or 'ask_json'} · {last_reason}")


def _build_pi_ask_cmd(provider, model_id, effort, prompt_file, images_list):
    cmd = [
        "pi",
        "--mode", "json",
        "--no-session",
        "--no-tools",
        "--no-extensions",
        "--no-mcp",
        "--no-skills",
        "--no-prompt-templates",
        "--no-context-files",
        "--provider", provider,
        "--model", model_id,
        "--thinking", effort,
        "-p", f"@{prompt_file}",
    ]
    for img in images_list:
        cmd.append(f"@{img}")
    return cmd


def _ask_json_impl(
    prompt,
    schema,
    *,
    tier="deep",
    images=(),
    timeout=600,
    cache_dir=None,
    validate=None,
    salt="",
    name="",
    backend=None,
    model=None,
    effort=None,
    packets=False,
    job=None,
    event_cb=None,
    fallback_override=None,
):
    start = time.perf_counter()
    if job and hasattr(job, "get") and job.get("stopping"):
        raise ValueError("编创已暂停。重试会复用本次已完成的步骤。")

    rt = _resolve_runtime(tier, backend, model, effort, packets)
    images_list, image_hashes = _prepare_images(images)
    prompt_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    key = catalog.digest(
        [CACHE_VERSION, "ask", prompt, schema, rt["keyBackend"], tier, rt["provider"], rt["model"], rt["effort"], salt, image_hashes]
    )

    cache_path = Path(cache_dir) if cache_dir is not None else None
    resp_path = (cache_path / "responses" / f"{key}.json") if cache_path else None
    packet_dir = (cache_path / "packets" / key) if cache_path else None

    if resp_path is not None and not (rt["isPackets"] and packet_dir and (packet_dir / "answer.json").is_file()):
        cached = _try_load_cached(resp_path, schema, validate)
        if cached is not None:
            return cached

    if rt["isPackets"]:
        if packet_dir is None:
            raise ValueError("packets 模式需要指定 cache_dir")
        task_payload = {
            "name": name,
            "tier": tier,
            "schema": schema,
            "prompt": prompt,
            "images": images_list,
            "expectedAssets": True,
        }
        return _handle_packets(
            packet_dir=packet_dir,
            task_payload=task_payload,
            schema=schema,
            validate=validate,
            rt=rt,
            tier=tier,
            images_list=images_list,
            prompt=prompt,
            resp_path=resp_path,
            start=start,
        )

    if rt["backend"] == "codex":
        answer, stats = _run_codex_ask(
            prompt,
            schema,
            tier=tier,
            rt=rt,
            images_list=images_list,
            timeout=timeout,
            cache_dir=cache_path,
            key=key,
            name=name,
            validate=validate,
            job=job,
            start=start,
        )
        if resp_path is not None:
            releases.write_json(resp_path, {"name": name, "answer": answer, "stats": stats})
        return answer, stats

    if rt["backend"] != "pi":
        raise ValueError(f"不支持的运行后端: {rt['backend']!r}")

    cur_provider = rt["provider"]
    cur_model = rt["model"]
    used_fallback = False
    fallback_specs = list(fallback_override) if fallback_override is not None else list(rt["fallbackSpecs"])
    fallback_idx = 0
    default_fb_provider = config.DEFAULT_FAST_PROVIDER if tier == "fast" else config.DEFAULT_DEEP_PROVIDER

    base_prompt = _schema_prompt_suffix(prompt, schema)
    hint = ""
    total_usage = _empty_usage()
    saw_usage = False
    last_reason = "Pi 未返回有效答案"
    attempts_done = 0

    repair_idx = 0
    while repair_idx <= MAX_REPAIR_ATTEMPTS:
        if job and hasattr(job, "get") and job.get("stopping"):
            raise ValueError("编创已暂停。重试会复用本次已完成的步骤。")

        attempts_done += 1
        with tempfile.TemporaryDirectory(prefix="locus-pi-") as work_dir:
            prompt_file = Path(work_dir) / "prompt.md"
            prompt_file.write_text(base_prompt + hint, encoding="utf-8")
            cmd = _build_pi_ask_cmd(cur_provider, cur_model, rt["effort"], prompt_file, images_list)
            run_info = _run_pi_process(cmd, cwd=work_dir, timeout=timeout, event_cb=event_cb, job=job)

        parsed = run_info["parsed"]
        if parsed["usage"] is not None:
            if _merge_usage(total_usage, parsed["usage"]):
                saw_usage = True

        stats_snapshot = {
            "ok": False,
            "backend": "pi",
            "tier": tier,
            "provider": cur_provider,
            "model": cur_model,
            "effort": rt["effort"],
            "fallbackUsed": used_fallback,
            "attempts": attempts_done,
            "usage": total_usage if saw_usage else parsed["usage"],
            "elapsedSeconds": round(time.perf_counter() - start, 3),
            "toolTrace": parsed["toolTrace"],
            "imagePaths": images_list,
            "assets": [],
            "promptChars": len(prompt),
            "promptSha256": prompt_sha,
        }

        if _is_provider_failure(run_info):
            reason = _failure_message(run_info)
            _save_rejected(cache_path, key, name, None, parsed["text"], stats_snapshot, reason)
            if fallback_idx < len(fallback_specs):
                fb_spec = fallback_specs[fallback_idx]
                fallback_idx += 1
                cur_provider, cur_model = config.parse_model_spec(fb_spec, default_provider=default_fb_provider)
                used_fallback = True
                if event_cb is not None:
                    event_cb({"type": "locus_fallback", "tier": tier, "provider": cur_provider, "model": cur_model, "reason": reason})
                continue
            raise ValueError(f"{name or 'ask_json'} · {reason}")

        if parsed["toolTrace"]:
            reason = "检测到意外工具调用，--no-tools 模式不允许工具调用"
            _save_rejected(cache_path, key, name, None, parsed["text"], stats_snapshot, reason)
            raise ValueError(f"{name or 'ask_json'} · {reason}")

        candidate = None
        try:
            candidate = extract_json(parsed["text"])
            check_shape(candidate, schema)
            if validate:
                validate(candidate)
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            last_reason = str(exc)[:950]
            _save_rejected(cache_path, key, name, candidate, parsed["text"], stats_snapshot, last_reason)
            if repair_idx >= MAX_REPAIR_ATTEMPTS:
                raise ValueError(f"{name or 'ask_json'} · {last_reason}") from exc
            hint = _repair_cue(last_reason, parsed["text"])
            repair_idx += 1
            continue

        final_stats = dict(stats_snapshot)
        final_stats["ok"] = True
        final_stats["elapsedSeconds"] = round(time.perf_counter() - start, 3)
        if resp_path is not None:
            releases.write_json(resp_path, {"name": name, "answer": candidate, "stats": final_stats})
        return candidate, final_stats

    raise ValueError(f"{name or 'ask_json'} · {last_reason}")


def ask_json(
    prompt,
    schema,
    *,
    tier="deep",
    images=(),
    timeout=600,
    cache_dir=None,
    validate=None,
    salt="",
    name="",
    backend=None,
    model=None,
    effort=None,
    packets=False,
    job=None,
    event_cb=None,
):
    """Execute a no-tools structured JSON prompt via Pi (default), packets, or opt-in Codex."""
    return _ask_json_impl(
        prompt,
        schema,
        tier=tier,
        images=images,
        timeout=timeout,
        cache_dir=cache_dir,
        validate=validate,
        salt=salt,
        name=name,
        backend=backend,
        model=model,
        effort=effort,
        packets=packets,
        job=job,
        event_cb=event_cb,
    )


def _validate_and_fingerprint_mounts(read_mounts):
    if not isinstance(read_mounts, dict):
        raise ValueError("read_mounts 必须为 {挂载名: 路径} 字典")
    validated = []
    seen_targets = set()
    for raw_name, raw_target in read_mounts.items():
        mount_name = str(raw_name or "").strip()
        if not mount_name:
            raise ValueError("read_mounts 挂载名不能为空")
        rel = Path(mount_name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"非法的只读挂载名: {mount_name!r}")
        if rel in seen_targets:
            raise ValueError(f"重复的只读挂载名: {mount_name!r}")
        seen_targets.add(rel)
        target = Path(raw_target).expanduser().resolve()
        if not target.exists():
            raise ValueError(f"只读挂载目标不存在: {target}")
        st = target.stat()
        fp = {"mount": mount_name, "target": str(target), "mtime_ns": st.st_mtime_ns, "size": st.st_size}
        ckpt = target / "checkpoint.json"
        if target.is_dir() and ckpt.is_file():
            fp["checkpoint_mtime_ns"] = ckpt.stat().st_mtime_ns
        validated.append((rel, target, fp))
    return validated


def _mount_workspace(workspace, validated_mounts):
    ws = workspace.resolve()
    for rel, target, _ in validated_mounts:
        dest = ws / rel
        parent = dest.parent.resolve()
        if parent != ws and ws not in parent.parents:
            raise ValueError(f"挂载路径越界: {rel}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.symlink_to(target, target_is_directory=target.is_dir())


def _build_explore_prompt(prompt, schema, validated_mounts, max_tool_calls):
    mounts_list = ", ".join(str(rel) for rel, _, _ in validated_mounts) or "(none)"
    header = (
        f"[Read-only Archive Workspace]\n"
        f"Available mounted paths in current working directory: {mounts_list}\n"
        f"Note: top-level mounted directories are symlinks; pass `<mount>/` when calling ls, find, or grep.\n"
        f"Tool budget: at most {max_tool_calls} read-only tool calls (read, grep, find, ls).\n\n"
    )
    return _schema_prompt_suffix(header + prompt, schema)


def _distill_exploration(
    *,
    prompt,
    schema,
    parsed,
    error_reason,
    tier,
    images,
    timeout,
    validate,
    salt,
    name,
    backend,
    model,
    effort,
    job,
    event_cb,
    fallback_override=None,
):
    trace_lines = "\n".join(f"- {row['tool']} ({row['path']}): {row['summary']}" for row in parsed["toolTrace"])
    snippets_lines = "\n\n".join(
        f"[{item['tool']} {item['path']}]\n{item['excerpt']}" for item in parsed["toolSnippets"][:12]
    )
    raw_texts = "\n\n---\n\n".join(t for t in parsed["allTexts"] if t.strip())
    distill_prompt = (
        "请根据下方只读探索阶段收集的证据与笔记，整理并输出严格符合 schema 的完整 JSON。\n"
        "只能依据下方提供的原始任务说明、工具读取片段与探索结论作答，不要编造未读取的内容。\n\n"
        f"原始任务:\n{prompt[:24000]}\n\n"
        f"此前输出未直接通过解析的原因: {error_reason}\n\n"
        f"探索过程输出:\n{raw_texts[:28000]}\n\n"
        f"工具轨迹:\n{trace_lines[:8000]}\n\n"
        f"工具读取摘录:\n{snippets_lines[:24000]}"
    )
    return _ask_json_impl(
        distill_prompt,
        schema,
        tier=tier,
        images=images,
        timeout=min(timeout, 300),
        cache_dir=None,
        validate=validate,
        salt=salt,
        name=(name + "·整理") if name else "explore-distill",
        backend=backend,
        model=model,
        effort=effort,
        packets=False,
        job=job,
        event_cb=event_cb,
        fallback_override=fallback_override,
    )


def explore_readonly(
    prompt,
    schema,
    *,
    read_mounts,
    tier="deep",
    images=(),
    timeout=720,
    max_tool_calls=24,
    cache_dir=None,
    validate=None,
    salt="",
    name="",
    backend=None,
    model=None,
    effort=None,
    packets=False,
    job=None,
    event_cb=None,
):
    """Run read-only Pi exploration inside an isolated symlinked workspace, distilling to JSON if needed."""
    start = time.perf_counter()
    if job and hasattr(job, "get") and job.get("stopping"):
        raise ValueError("编创已暂停。重试会复用本次已完成的步骤。")

    validated_mounts = _validate_and_fingerprint_mounts(read_mounts)
    rt = _resolve_runtime(tier, backend, model, effort, packets)
    images_list, image_hashes = _prepare_images(images)
    mount_fps = [fp for _, _, fp in validated_mounts]
    prompt_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    key = catalog.digest(
        [
            CACHE_VERSION,
            "explore",
            prompt,
            schema,
            rt["keyBackend"],
            tier,
            rt["provider"],
            rt["model"],
            rt["effort"],
            max_tool_calls,
            mount_fps,
            salt,
            image_hashes,
        ]
    )

    cache_path = Path(cache_dir) if cache_dir is not None else None
    resp_path = (cache_path / "responses" / f"{key}.json") if cache_path else None
    packet_dir = (cache_path / "packets" / key) if cache_path else None

    if resp_path is not None and not (rt["isPackets"] and packet_dir and (packet_dir / "answer.json").is_file()):
        cached = _try_load_cached(resp_path, schema, validate)
        if cached is not None:
            return cached

    if rt["isPackets"]:
        if packet_dir is None:
            raise ValueError("packets 模式需要指定 cache_dir")
        task_payload = {
            "name": name,
            "tier": tier,
            "schema": schema,
            "prompt": prompt,
            "images": images_list,
            "expectedAssets": True,
            "readMounts": {str(rel): str(target) for rel, target, _ in validated_mounts},
            "maxToolCalls": max_tool_calls,
        }
        return _handle_packets(
            packet_dir=packet_dir,
            task_payload=task_payload,
            schema=schema,
            validate=validate,
            rt=rt,
            tier=tier,
            images_list=images_list,
            prompt=prompt,
            resp_path=resp_path,
            start=start,
        )

    if rt["backend"] == "codex":
        answer, stats = ask_json(
            _build_explore_prompt(prompt, schema, validated_mounts, max_tool_calls),
            schema,
            tier=tier,
            images=images_list,
            timeout=timeout,
            cache_dir=cache_dir,
            validate=validate,
            salt=salt,
            name=name,
            backend="codex",
            model=model,
            effort=effort,
            packets=False,
            job=job,
            event_cb=event_cb,
        )
        return answer, stats

    if rt["backend"] != "pi":
        raise ValueError(f"不支持的运行后端: {rt['backend']!r}")

    cur_provider = rt["provider"]
    cur_model = rt["model"]
    used_fallback = False
    fallback_specs = list(rt["fallbackSpecs"])
    fallback_idx = 0
    default_fb_provider = config.DEFAULT_FAST_PROVIDER if tier == "fast" else config.DEFAULT_DEEP_PROVIDER
    explore_prompt = _build_explore_prompt(prompt, schema, validated_mounts, max_tool_calls)

    while True:
        with tempfile.TemporaryDirectory(prefix="locus-explore-") as work_root:
            root_path = Path(work_root)
            workspace = root_path / "workspace"
            workspace.mkdir(parents=True, exist_ok=True)
            _mount_workspace(workspace, validated_mounts)
            prompt_file = root_path / "prompt.md"
            prompt_file.write_text(explore_prompt, encoding="utf-8")

            cmd = [
                "pi",
                "--mode", "json",
                "--no-session",
                "--tools", "read,grep,find,ls",
                "--no-extensions",
                "--no-mcp",
                "--no-skills",
                "--no-prompt-templates",
                "--no-context-files",
                "--provider", cur_provider,
                "--model", cur_model,
                "--thinking", rt["effort"],
                "-p", f"@{prompt_file}",
            ]
            for img in images_list:
                cmd.append(f"@{img}")

            run_info = _run_pi_process(
                cmd,
                cwd=workspace,
                timeout=timeout,
                event_cb=event_cb,
                job=job,
                max_tool_calls=max_tool_calls,
            )

        parsed = run_info["parsed"]
        if _is_provider_failure(run_info) and not run_info["limitHit"]:
            reason = _failure_message(run_info)
            if fallback_idx < len(fallback_specs):
                _save_rejected(
                    cache_path,
                    key,
                    name,
                    None,
                    parsed["text"],
                    {
                        "backend": "pi",
                        "tier": tier,
                        "provider": cur_provider,
                        "model": cur_model,
                        "effort": rt["effort"],
                        "toolTrace": parsed["toolTrace"],
                    },
                    reason,
                )
                fb_spec = fallback_specs[fallback_idx]
                fallback_idx += 1
                cur_provider, cur_model = config.parse_model_spec(fb_spec, default_provider=default_fb_provider)
                used_fallback = True
                if event_cb is not None:
                    event_cb({"type": "locus_fallback", "tier": tier, "provider": cur_provider, "model": cur_model, "reason": reason})
                continue
            if not parsed["toolTrace"]:
                _save_rejected(
                    cache_path,
                    key,
                    name,
                    None,
                    parsed["text"],
                    {
                        "backend": "pi",
                        "tier": tier,
                        "provider": cur_provider,
                        "model": cur_model,
                        "effort": rt["effort"],
                        "toolTrace": parsed["toolTrace"],
                    },
                    reason,
                )
                raise ValueError(f"{name or 'explore_readonly'} · {reason}")

        break

    total_usage = _empty_usage()
    saw_usage = _merge_usage(total_usage, parsed["usage"])
    tool_trace = parsed["toolTrace"]

    direct_error = None
    if not run_info["limitHit"]:
        try:
            candidate = extract_json(parsed["text"])
            check_shape(candidate, schema)
            if validate:
                validate(candidate)
            stats = {
                "ok": True,
                "backend": "pi",
                "tier": tier,
                "provider": cur_provider,
                "model": cur_model,
                "effort": rt["effort"],
                "fallbackUsed": used_fallback,
                "distilled": False,
                "usage": total_usage if saw_usage else None,
                "elapsedSeconds": round(time.perf_counter() - start, 3),
                "toolTrace": tool_trace,
                "imagePaths": images_list,
                "assets": [],
                "promptChars": len(prompt),
                "promptSha256": prompt_sha,
            }
            if resp_path is not None:
                releases.write_json(resp_path, {"name": name, "answer": candidate, "stats": stats})
            return candidate, stats
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            direct_error = str(exc)
    else:
        direct_error = f"只读工具调用达到上限 ({max_tool_calls})"

    if not parsed["text"].strip() and not tool_trace:
        raise ValueError(f"{name or 'explore_readonly'} · {_failure_message(run_info)}")

    model_for_distill = f"{cur_provider}/{cur_model}" if used_fallback else model
    remaining_fallbacks = fallback_specs[fallback_idx:] if used_fallback else None
    try:
        distilled_answer, distill_stats = _distill_exploration(
            prompt=prompt,
            schema=schema,
            parsed=parsed,
            error_reason=direct_error,
            tier=tier,
            images=images_list,
            timeout=timeout,
            validate=validate,
            salt=salt,
            name=name,
            backend=backend,
            model=model_for_distill,
            effort=effort,
            job=job,
            event_cb=event_cb,
            fallback_override=remaining_fallbacks,
        )
    except ValueError as exc:
        _save_rejected(
            cache_path,
            key,
            name,
            None,
            parsed["text"],
            {
                "backend": "pi",
                "tier": tier,
                "provider": cur_provider,
                "model": cur_model,
                "effort": rt["effort"],
                "toolTrace": tool_trace,
            },
            str(exc),
        )
        raise
    if _merge_usage(total_usage, distill_stats.get("usage")):
        saw_usage = True

    final_stats = {
        "ok": True,
        "backend": "pi",
        "tier": tier,
        "provider": distill_stats.get("provider", cur_provider),
        "model": distill_stats.get("model", cur_model),
        "effort": rt["effort"],
        "fallbackUsed": used_fallback or bool(distill_stats.get("fallbackUsed")),
        "distilled": True,
        "usage": total_usage if saw_usage else None,
        "elapsedSeconds": round(time.perf_counter() - start, 3),
        "toolTrace": tool_trace,
        "imagePaths": images_list,
        "assets": [],
        "promptChars": len(prompt),
        "promptSha256": prompt_sha,
    }
    if resp_path is not None:
        releases.write_json(resp_path, {"name": name, "answer": distilled_answer, "stats": final_stats})
    return distilled_answer, final_stats
