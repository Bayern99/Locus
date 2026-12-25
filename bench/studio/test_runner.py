"""Offline unit tests for Locus runtime config and Pi/packets runner."""
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engine import config, generation, runner


def _pi_jsonl(
    text,
    *,
    provider="magpie",
    model="opendesign/deepseek-v4.1-flash",
    stop_reason="stop",
    error_message="",
    aborted=False,
    tools=(),
    usage=None,
    preamble_lines=(),
):
    lines = list(preamble_lines)
    lines.append(json.dumps({"type": "session", "version": 3, "id": "sess-1"}))
    lines.append(json.dumps({"type": "agent_start"}))
    lines.append(json.dumps({"type": "turn_start"}))

    for idx, t in enumerate(tools):
        call_id = t.get("id") or f"call_{idx}"
        tool_name = t["tool"]
        args = t.get("args", {})
        result_text = t.get("result", "")
        is_error = bool(t.get("isError", False))
        lines.append(
            json.dumps(
                {
                    "type": "message_end",
                    "message": {
                        "role": "assistant",
                        "content": [{"type": "toolCall", "id": call_id, "name": tool_name, "arguments": args}],
                        "provider": provider,
                        "model": model,
                        "usage": {"input": 100, "output": 10, "totalTokens": 110, "cost": {"total": 0.0001}},
                        "stopReason": "toolUse",
                    },
                }
            )
        )
        lines.append(
            json.dumps(
                {
                    "type": "tool_execution_start",
                    "toolCallId": call_id,
                    "toolName": tool_name,
                    "args": args,
                }
            )
        )
        lines.append(
            json.dumps(
                {
                    "type": "tool_execution_end",
                    "toolCallId": call_id,
                    "toolName": tool_name,
                    "result": {"content": [{"type": "text", "text": result_text}]},
                    "isError": is_error,
                    "durationMs": 3,
                }
            )
        )
        lines.append(json.dumps({"type": "turn_start"}))

    msg = {
        "role": "assistant",
        "content": [{"type": "text", "text": text}] if text else [],
        "provider": provider,
        "model": model,
        "usage": usage or {"input": 200, "output": 20, "cacheRead": 50, "cacheWrite": 0, "reasoning": 5, "totalTokens": 275, "cost": {"total": 0.0005}},
        "stopReason": stop_reason,
    }
    if error_message:
        msg["errorMessage"] = error_message
    lines.append(json.dumps({"type": "message_end", "message": msg}))
    lines.append(json.dumps({"type": "turn_end", "message": msg, "toolResults": []}))
    lines.append(json.dumps({"type": "agent_end", "messages": [msg], "willRetry": False}))
    lines.append(json.dumps({"type": "agent_settled", "aborted": aborted}))
    return "\n".join(lines) + "\n"


class _FakePopen:
    def __init__(self, stdout_text, *, returncode=0, stderr_text="", on_init=None):
        self.stdout = io.StringIO(stdout_text)
        self.stderr = io.StringIO(stderr_text)
        self.returncode = returncode
        self.pid = 424242
        self._killed = False
        if on_init:
            on_init()

    def poll(self):
        return self.returncode if not self._killed else -9

    def wait(self, timeout=None):
        return -9 if self._killed else self.returncode

    def kill(self):
        self._killed = True


class RunnerConfigTest(TestCase):
    def setUp(self):
        config.reset()
        self.addCleanup(config.reset)

    def test_parse_model_spec(self):
        cases = [
            ("kimi-code-cn/k3.1-pro", "magpie", ("magpie", "kimi-code-cn/k3.1-pro")),
            ("opendesign/deepseek-v4.1-flash", "magpie", ("magpie", "opendesign/deepseek-v4.1-flash")),
            ("workbuddy/deepseek-v4.1-flash", "magpie", ("magpie", "workbuddy/deepseek-v4.1-flash")),
            ("magpie/kimi-code-cn/k3.1-pro", "magpie", ("magpie", "kimi-code-cn/k3.1-pro")),
            ("magpie/google-vertex/gemini-3.8-flash", "magpie", ("magpie", "google-vertex/gemini-3.8-flash")),
            ("google-vertex/gemini-2.5-pro", "magpie", ("google-vertex", "gemini-2.5-pro")),
            ("collabosm/qwen3.8-flash-next-exl3", "magpie", ("collabosm", "qwen3.8-flash-next-exl3")),
            ("openai/gpt-5", "magpie", ("openai", "gpt-5")),
            ("anthropic/claude-opus-4-5", "magpie", ("anthropic", "claude-opus-4-5")),
            ("openrouter/anthropic/claude-3.7", "magpie", ("openrouter", "anthropic/claude-3.7")),
            ("kimi-code/k2", "magpie", ("kimi-code", "k2")),
            ("deepseek/deepseek-reasoner", "magpie", ("deepseek", "deepseek-reasoner")),
            ("gemini/gemini-2.5-flash", "magpie", ("gemini", "gemini-2.5-flash")),
            ("gpt-6.2-astra", "codex", ("codex", "gpt-6.2-astra")),
        ]
        for spec, default_prov, expected in cases:
            with self.subTest(spec=spec):
                self.assertEqual(config.parse_model_spec(spec, default_provider=default_prov), expected)

    def test_runtime_config_defaults_env_and_configure_overrides(self):
        clean_env = {k: v for k, v in os.environ.items() if not k.startswith(("LOCUS_", "PALACE_"))}
        with mock.patch.dict("os.environ", clean_env, clear=True):
            cfg = config.runtime_config()
            self.assertEqual(cfg["backend"], "pi")
            self.assertEqual(
                cfg["deep"],
                {
                    "provider": "magpie",
                    "model": "kimi-code-cn/k3.1-pro",
                    "fallbackModel": "opendesign/deepseek-v4.1-flash",
                    "effort": "high",
                },
            )
            self.assertEqual(
                cfg["fast"],
                {
                    "provider": "magpie",
                    "model": "opendesign/deepseek-v4.1-flash",
                    "fallbackModel": "workbuddy/deepseek-v4.1-flash",
                    "effort": "high",
                },
            )
            cfg_fb_ov = config.runtime_config({"deepFallbackModel": "kiro/claude-opus-5.5"})
            self.assertEqual(cfg_fb_ov["deep"]["fallbackModel"], "kiro/claude-opus-5.5")

        env_patch = dict(clean_env)
        env_patch.update(
            {
                "LOCUS_BACKEND": "pi",
                "LOCUS_MODEL": "magpie/kimi-code-cn/k3.1-pro-highspeed",
                "LOCUS_EFFORT": "medium",
                "LOCUS_FAST_MODEL": "collabosm/qwen3.8-flash-next-exl3",
                "LOCUS_FAST_EFFORT": "low",
                "LOCUS_CHROME": "/custom/chrome",
            }
        )
        with mock.patch.dict("os.environ", env_patch, clear=True):
            cfg_env = config.runtime_config()
            self.assertEqual(
                cfg_env["deep"],
                {"provider": "magpie", "model": "kimi-code-cn/k3.1-pro-highspeed", "fallbackModel": "", "effort": "medium"},
            )
            self.assertEqual(
                cfg_env["fast"],
                {"provider": "collabosm", "model": "qwen3.8-flash-next-exl3", "fallbackModel": "", "effort": "low"},
            )
            self.assertEqual(cfg_env["chrome"], "/custom/chrome")

            with mock.patch.dict("os.environ", {"LOCUS_DEEP_FALLBACK_MODEL": "opendesign/gpt-6-luna"}):
                self.assertEqual(config.runtime_config()["deep"]["fallbackModel"], "opendesign/gpt-6-luna")

            config.configure(readings=["/tmp/r1"], backend="pi", model="openai/gpt-5", effort="xhigh")
            cfg_conf = config.runtime_config()
            self.assertEqual(
                cfg_conf["deep"],
                {"provider": "openai", "model": "gpt-5", "fallbackModel": "", "effort": "xhigh"},
            )
            # Calling configure(fast_effort="minimal") preserves prior readings and model overrides.
            config.configure(fast_effort="minimal")
            cfg_conf2 = config.runtime_config()
            self.assertEqual(cfg_conf2["deep"]["model"], "gpt-5")
            self.assertEqual(cfg_conf2["fast"]["effort"], "minimal")
            self.assertEqual(config._get_overrides()["readings"], ["/tmp/r1"])

            cfg_ov = config.runtime_config({"backend": "codex"})
            self.assertEqual(cfg_ov["backend"], "codex")

            config.reset()
            self.assertEqual(config.runtime_config()["deep"]["model"], "kimi-code-cn/k3.1-pro-highspeed")

        codex_env = dict(clean_env)
        codex_env["LOCUS_BACKEND"] = "codex"
        with mock.patch.dict("os.environ", codex_env, clear=True):
            cfg_codex = config.runtime_config()
            self.assertEqual(cfg_codex["backend"], "codex")
            self.assertEqual(cfg_codex["deep"]["model"], "gpt-6.2-astra")

    def test_chrome_detection_fallback_order(self):
        clean_env = {k: v for k, v in os.environ.items() if not k.startswith(("LOCUS_", "PALACE_"))}
        with mock.patch.dict("os.environ", clean_env, clear=True), mock.patch(
            "engine.config.shutil.which", side_effect=lambda b: "/usr/bin/chromium" if b == "chromium" else None
        ):
            self.assertEqual(config.runtime_config()["chrome"], "/usr/bin/chromium")


class RunnerHelpersTest(TestCase):
    def test_check_shape_and_extract_json(self):
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "count": {"type": "integer"},
                "score": {"type": "number"},
                "ok": {"type": "boolean"},
                "mode": {"type": "string", "enum": ["a", "b"]},
                "items": {"type": "array", "items": {"type": "integer"}},
            },
            "required": ["name", "count", "score", "ok", "mode", "items"],
            "additionalProperties": False,
        }
        good = {"name": "x", "count": 2, "score": 0.5, "ok": True, "mode": "a", "items": [1, 2]}
        runner.check_shape(good, schema)

        with self.assertRaises(ValueError):
            runner.check_shape({**good, "count": True}, schema)
        with self.assertRaises(ValueError):
            runner.check_shape({**good, "score": float("nan")}, schema)
        with self.assertRaises(ValueError):
            runner.check_shape({**good, "mode": "c"}, schema)
        with self.assertRaises(ValueError):
            runner.check_shape({**good, "extra": 1}, schema)

        self.assertEqual(runner.extract_json('{"ok": true}'), {"ok": True})
        self.assertEqual(runner.extract_json('[1, 2, 3]'), [1, 2, 3])
        self.assertEqual(runner.extract_json('Notes:\n```json\n{"ok": true}\n```\nDone.'), {"ok": True})
        self.assertEqual(runner.extract_json('Result:\n{"ok": true}'), {"ok": True})
        for bad in ("", "hello", "42", '{"ok": true} extra', '{"x": NaN}'):
            with self.assertRaises(ValueError):
                runner.extract_json(bad)

    def test_list_pi_models_and_cache(self):
        table = (
            "Warning: something\n"
            "provider   model                          context  max-out  thinking  images\n"
            "collabosm  qwen3.8-flash-next-exl3        500.2K   32.8K    no        yes\n"
            "magpie     kimi-code-cn/k3.1-pro          1.0M     1.0M     yes       yes\n"
            "magpie     opendesign/deepseek-v4.1-flash 1.0M     328K     yes       yes\n"
        )
        runner._MODELS_CACHE = None
        proc = mock.Mock(returncode=0, stdout=table, stderr="")
        with mock.patch("engine.runner.subprocess.run", return_value=proc) as run_mock:
            first = runner.list_pi_models(refresh=True)
            second = runner.list_pi_models()
            self.assertEqual(run_mock.call_count, 1)
            self.assertEqual(len(first), 3)
            self.assertEqual(first[0]["thinking"], False)
            self.assertEqual(first[1]["spec"], "magpie/kimi-code-cn/k3.1-pro")
            self.assertEqual(first[1]["maxOut"], "1.0M")
            self.assertEqual(second[2]["images"], True)
            runner.list_pi_models(refresh=True)
            self.assertEqual(run_mock.call_count, 2)


class RunnerExecutionTest(TestCase):
    def setUp(self):
        config.reset()
        self.addCleanup(config.reset)
        self.clean_env = {k: v for k, v in os.environ.items() if not k.startswith(("LOCUS_", "PALACE_"))}

    def test_ask_json_pi_invocation_events_and_never_calls_codex(self):
        schema = {
            "type": "object",
            "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"],
            "additionalProperties": False,
        }
        calls = []
        events_seen = []

        with TemporaryDirectory() as td:
            root = Path(td)
            img = root / "plate.png"
            img.write_bytes(b"fake-png")
            cache_dir = root / "cache"

            def fake_popen(cmd, **kwargs):
                prompt_arg = next(a for a in cmd if a.startswith("@") and a.endswith("prompt.md"))
                written_prompt = Path(prompt_arg[1:]).read_text(encoding="utf-8")
                calls.append({"cmd": list(cmd), "cwd": kwargs.get("cwd"), "prompt": written_prompt})
                return _FakePopen(
                    _pi_jsonl(
                        '```json\n{"ok": true}\n```',
                        provider="magpie",
                        model="kimi-code-cn/k3.1-pro",
                        preamble_lines=['Warning: sample line'],
                    )
                )

            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=fake_popen
            ), mock.patch.object(generation, "run", side_effect=AssertionError("codex must not be called")):
                ans, stats = runner.ask_json(
                    "Check plate",
                    schema,
                    tier="deep",
                    images=[img],
                    cache_dir=cache_dir,
                    name="check-plate",
                    event_cb=events_seen.append,
                )

            self.assertEqual(ans, {"ok": True})
            self.assertEqual(stats["backend"], "pi")
            self.assertEqual(stats["tier"], "deep")
            self.assertEqual(stats["provider"], "magpie")
            self.assertEqual(stats["model"], "kimi-code-cn/k3.1-pro")
            self.assertEqual(stats["effort"], "high")
            self.assertEqual(stats["toolTrace"], [])
            self.assertEqual(stats["assets"], [])
            self.assertEqual(stats["imagePaths"], [str(img.resolve())])
            self.assertTrue(events_seen)

            cmd = calls[0]["cmd"]
            self.assertEqual(cmd[0], "pi")
            self.assertIn("--no-tools", cmd)
            self.assertIn("--no-session", cmd)
            self.assertIn("--no-context-files", cmd)
            self.assertEqual(cmd[cmd.index("--provider") + 1], "magpie")
            self.assertEqual(cmd[cmd.index("--model") + 1], "kimi-code-cn/k3.1-pro")
            self.assertEqual(cmd[cmd.index("--thinking") + 1], "high")
            self.assertIn(f"@{img.resolve()}", cmd)
            self.assertIn("Check plate", calls[0]["prompt"])

            # Second identical call hits content-addressed response cache without spawning Pi.
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=AssertionError("cache should hit")
            ):
                ans2, stats2 = runner.ask_json(
                    "Check plate",
                    schema,
                    tier="deep",
                    images=[img],
                    cache_dir=cache_dir,
                    name="check-plate",
                )
            self.assertEqual(ans2, {"ok": True})
            self.assertTrue(stats2["cached"])

            # Modifying image bytes busts cache.
            img.write_bytes(b"changed-png")
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=fake_popen
            ):
                runner.ask_json("Check plate", schema, tier="deep", images=[img], cache_dir=cache_dir)
            self.assertEqual(len(calls), 2)

    def test_fast_tier_fallback_model_and_repair_retries(self):
        schema = {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
            "additionalProperties": False,
        }
        seen_models = []
        responses = [
            # Attempt 1: primary fast model hits 429 provider error (exit code 0, stopReason=error)
            _pi_jsonl("", provider="magpie", model="opendesign/deepseek-v4.1-flash", stop_reason="error", error_message="429 rate limit"),
            # Attempt 2: fallback model returns prose (repair 1)
            _pi_jsonl("not json yet", provider="magpie", model="workbuddy/deepseek-v4.1-flash"),
            # Attempt 3: fallback model returns wrong schema (repair 2)
            _pi_jsonl('{"wrong": 1}', provider="magpie", model="workbuddy/deepseek-v4.1-flash"),
            # Attempt 4: fallback model returns schema-valid JSON that fails validate() (repair 3)
            _pi_jsonl('{"answer": "bad"}', provider="magpie", model="workbuddy/deepseek-v4.1-flash"),
            # Attempt 5: repair 3 succeeds!
            _pi_jsonl('{"answer": "good"}', provider="magpie", model="workbuddy/deepseek-v4.1-flash"),
        ]

        def fake_popen(cmd, **kwargs):
            seen_models.append((cmd[cmd.index("--provider") + 1], cmd[cmd.index("--model") + 1]))
            return _FakePopen(responses.pop(0))

        def validate(obj):
            if obj["answer"] != "good":
                raise ValueError("answer must be good")

        with TemporaryDirectory() as td:
            cache_dir = Path(td)
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=fake_popen
            ):
                ans, stats = runner.ask_json(
                    "Fast question",
                    schema,
                    tier="fast",
                    cache_dir=cache_dir,
                    validate=validate,
                    name="fast-step",
                )
            self.assertEqual(ans, {"answer": "good"})
            self.assertTrue(stats["fallbackUsed"])
            self.assertEqual(stats["model"], "workbuddy/deepseek-v4.1-flash")
            self.assertEqual(
                seen_models,
                [
                    ("magpie", "opendesign/deepseek-v4.1-flash"),
                    ("magpie", "workbuddy/deepseek-v4.1-flash"),
                    ("magpie", "workbuddy/deepseek-v4.1-flash"),
                    ("magpie", "workbuddy/deepseek-v4.1-flash"),
                    ("magpie", "workbuddy/deepseek-v4.1-flash"),
                ],
            )
            rejected_files = list((cache_dir / "rejected").glob("*.json"))
            self.assertEqual(len(rejected_files), 4)

            # Exhausting >3 repairs raises ValueError.
            bad_responses = [_pi_jsonl('{"wrong": 1}') for _ in range(4)]
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=lambda *a, **kw: _FakePopen(bad_responses.pop(0))
            ):
                with self.assertRaises(ValueError):
                    runner.ask_json("Fail forever", schema, tier="deep", cache_dir=cache_dir)

    def test_deep_tier_content_filter_fallback_chain_ask_json(self):
        schema = {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
            "additionalProperties": False,
        }
        seen_models = []
        fallback_events = []
        responses = [
            # Primary deep model refuses with HTTP 400 content_filter (exit code 0)
            _pi_jsonl(
                "",
                provider="magpie",
                model="kimi-code-cn/k3.1-pro",
                stop_reason="error",
                error_message="Kimi Code (China): The request was rejected because it was considered high risk (HTTP 400, content_filter)",
            ),
            # First deep fallback hits 429 rate limit
            _pi_jsonl(
                "",
                provider="magpie",
                model="opendesign/deepseek-v4.1-flash",
                stop_reason="error",
                error_message="429 rate limit",
            ),
            # Second deep fallback succeeds
            _pi_jsonl(
                '{"answer": "recovered"}',
                provider="magpie",
                model="workbuddy/deepseek-v4.1-flash",
            ),
        ]

        def fake_popen(cmd, **kwargs):
            seen_models.append((cmd[cmd.index("--provider") + 1], cmd[cmd.index("--model") + 1]))
            return _FakePopen(responses.pop(0))

        def on_event(ev):
            if ev.get("type") == "locus_fallback":
                fallback_events.append(ev)

        with TemporaryDirectory() as td:
            cache_dir = Path(td)
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=fake_popen
            ):
                ans, stats = runner.ask_json(
                    "Shang archaeology sacrificial ritual step",
                    schema,
                    tier="deep",
                    cache_dir=cache_dir,
                    name="deep-content-filter",
                    event_cb=on_event,
                )

            self.assertEqual(ans, {"answer": "recovered"})
            self.assertTrue(stats["fallbackUsed"])
            self.assertEqual(stats["provider"], "magpie")
            self.assertEqual(stats["model"], "workbuddy/deepseek-v4.1-flash")
            self.assertEqual(
                seen_models,
                [
                    ("magpie", "kimi-code-cn/k3.1-pro"),
                    ("magpie", "opendesign/deepseek-v4.1-flash"),
                    ("magpie", "workbuddy/deepseek-v4.1-flash"),
                ],
            )
            self.assertEqual([e["model"] for e in fallback_events], ["opendesign/deepseek-v4.1-flash", "workbuddy/deepseek-v4.1-flash"])
            self.assertEqual(len(list((cache_dir / "rejected").glob("*.json"))), 2)

            # Cached under primary (provider, model, effort) key -> reused immediately without Popen.
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=AssertionError("primary cache key should hit")
            ):
                ans_cached, stats_cached = runner.ask_json(
                    "Shang archaeology sacrificial ritual step",
                    schema,
                    tier="deep",
                    cache_dir=cache_dir,
                    name="deep-content-filter",
                )
            self.assertEqual(ans_cached, {"answer": "recovered"})
            self.assertTrue(stats_cached["cached"])
            self.assertTrue(stats_cached["fallbackUsed"])
            self.assertEqual(stats_cached["model"], "workbuddy/deepseek-v4.1-flash")

    def test_deep_tier_content_filter_fallback_chain_explore_readonly(self):
        schema = {
            "type": "object",
            "properties": {"finding": {"type": "string"}},
            "required": ["finding"],
            "additionalProperties": False,
        }
        seen_calls = []
        with TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "arch"
            archive.mkdir()
            (archive / "chapter.md").write_text("ritual burial context\n", encoding="utf-8")
            cache_dir = root / "cache"

            streams = [
                # Primary deep explore hits HTTP 400 content_filter
                _pi_jsonl(
                    "",
                    provider="magpie",
                    model="kimi-code-cn/k3.1-pro",
                    stop_reason="error",
                    error_message="HTTP 400, content_filter: high risk",
                ),
                # First deep fallback explores via read tool and returns prose
                _pi_jsonl(
                    "Found burial context in book/chapter.md.",
                    provider="magpie",
                    model="opendesign/deepseek-v4.1-flash",
                    tools=[{"tool": "read", "args": {"path": "book/chapter.md"}, "result": "ritual burial context\n"}],
                ),
                # Distillation hits 503 on opendesign and cascades to workbuddy
                _pi_jsonl(
                    "",
                    provider="magpie",
                    model="opendesign/deepseek-v4.1-flash",
                    stop_reason="error",
                    error_message="HTTP 503 service unavailable",
                ),
                _pi_jsonl(
                    '{"finding": "ritual burial context"}',
                    provider="magpie",
                    model="workbuddy/deepseek-v4.1-flash",
                ),
            ]

            def fake_popen(cmd, **kwargs):
                seen_calls.append((cmd[cmd.index("--model") + 1], "--tools" in cmd))
                return _FakePopen(streams.pop(0))

            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=fake_popen
            ):
                ans, stats = runner.explore_readonly(
                    "Inspect ritual burial chapter",
                    schema,
                    read_mounts={"book": archive},
                    tier="deep",
                    cache_dir=cache_dir,
                    name="explore-deep-fallback",
                )

            self.assertEqual(ans, {"finding": "ritual burial context"})
            self.assertTrue(stats["fallbackUsed"])
            self.assertTrue(stats["distilled"])
            self.assertEqual(stats["model"], "workbuddy/deepseek-v4.1-flash")
            self.assertEqual(len(stats["toolTrace"]), 1)
            self.assertEqual(
                seen_calls,
                [
                    ("kimi-code-cn/k3.1-pro", True),
                    ("opendesign/deepseek-v4.1-flash", True),
                    ("opendesign/deepseek-v4.1-flash", False),
                    ("workbuddy/deepseek-v4.1-flash", False),
                ],
            )

            # Cached under primary deep key
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=AssertionError("explore primary key cache should hit")
            ):
                ans2, stats2 = runner.explore_readonly(
                    "Inspect ritual burial chapter",
                    schema,
                    read_mounts={"book": archive},
                    tier="deep",
                    cache_dir=cache_dir,
                    name="explore-deep-fallback",
                )
            self.assertEqual(ans2, {"finding": "ritual burial context"})
            self.assertTrue(stats2["cached"])

    def test_packets_mode_and_assets_provenance(self):
        schema = {
            "type": "object",
            "properties": {"summary": {"type": "string"}},
            "required": ["summary"],
            "additionalProperties": False,
        }
        with TemporaryDirectory() as td:
            cache_dir = Path(td)
            with mock.patch.dict("os.environ", self.clean_env, clear=True):
                with self.assertRaises(runner.PacketsNeeded) as ctx:
                    runner.ask_json(
                        "Write summary",
                        schema,
                        tier="deep",
                        cache_dir=cache_dir,
                        name="packet-step",
                        packets=True,
                    )
                self.assertEqual(len(ctx.exception.paths), 1)
                task_path = Path(ctx.exception.paths[0])
                self.assertTrue(task_path.is_file())
                task = json.loads(task_path.read_text(encoding="utf-8"))
                self.assertEqual(task["name"], "packet-step")
                self.assertEqual(task["tier"], "deep")
                self.assertEqual(task["schema"], schema)
                self.assertTrue(task["expectedAssets"])

                packet_dir = task_path.parent
                (packet_dir / "answer.json").write_text(json.dumps({"summary": "done"}), encoding="utf-8")
                (packet_dir / "assets.json").write_text(
                    json.dumps([{"id": "fig1", "assetName": "fig1.png", "caption": "Schematic"}]),
                    encoding="utf-8",
                )
                ans, stats = runner.ask_json(
                    "Write summary",
                    schema,
                    tier="deep",
                    cache_dir=cache_dir,
                    name="packet-step",
                    backend="packets",
                )
                self.assertEqual(ans, {"summary": "done"})
                self.assertEqual(stats["backend"], "packets")
                self.assertEqual(len(stats["assets"]), 1)
                self.assertEqual(stats["assets"][0]["provenance"], "generated-illustration")
                self.assertIs(stats["assets"][0]["notPrimaryEvidence"], True)

    def test_codex_opt_in_only(self):
        schema = {
            "type": "object",
            "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"],
            "additionalProperties": False,
        }
        env_codex = dict(self.clean_env)
        env_codex["LOCUS_BACKEND"] = "codex"
        with mock.patch.dict("os.environ", env_codex, clear=True), mock.patch.object(
            generation, "run", return_value=({"ok": True}, {"usage": {"total": 10}})
        ) as gen_mock:
            ans, stats = runner.ask_json("Codex test", schema)
        self.assertEqual(ans, {"ok": True})
        self.assertEqual(stats["backend"], "codex")
        self.assertEqual(stats["model"], "gpt-6.2-astra")
        self.assertEqual(gen_mock.call_count, 1)

    def test_explore_readonly_mount_isolation_tooltrace_and_distillation(self):
        schema = {
            "type": "object",
            "properties": {
                "finding": {"type": "string"},
                "refs": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["finding", "refs"],
            "additionalProperties": False,
        }
        with TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "archive-a"
            archive.mkdir()
            (archive / "notes.md").write_text("Key detail on page 3", encoding="utf-8")
            decoy = root / "secret_parent_decoy.txt"
            decoy.write_text("MUST NOT BE VISIBLE", encoding="utf-8")
            cache_dir = root / "cache"

            # Reject unsafe mount names
            with self.assertRaises(ValueError):
                runner.explore_readonly("q", schema, read_mounts={"../escape": archive})
            with self.assertRaises(ValueError):
                runner.explore_readonly("q", schema, read_mounts={"/abs": archive})

            observed = []
            explore_stream = _pi_jsonl(
                "I read notes.md and found the key detail on page 3.",
                provider="magpie",
                model="kimi-code-cn/k3.1-pro",
                tools=[
                    {"tool": "ls", "args": {"path": "book"}, "result": "notes.md\n"},
                    {"tool": "read", "args": {"path": "book/notes.md"}, "result": "Key detail on page 3"},
                ],
                usage={"input": 300, "output": 50, "cacheRead": 0, "cacheWrite": 0, "reasoning": 0, "totalTokens": 350, "cost": {"total": 0.001}},
            )
            distill_stream = _pi_jsonl(
                '{"finding": "Key detail on page 3", "refs": ["book/notes.md"]}',
                provider="magpie",
                model="kimi-code-cn/k3.1-pro",
                usage={"input": 100, "output": 20, "cacheRead": 0, "cacheWrite": 0, "reasoning": 0, "totalTokens": 120, "cost": {"total": 0.0005}},
            )
            streams = [explore_stream, distill_stream]

            def fake_popen(cmd, **kwargs):
                cwd = Path(kwargs["cwd"])
                entries = sorted(p.name for p in cwd.iterdir())
                observed.append({"cmd": list(cmd), "entries": entries, "symlink_target": (cwd / "book").resolve() if (cwd / "book").exists() else None})
                return _FakePopen(streams.pop(0))

            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=fake_popen
            ):
                ans, stats = runner.explore_readonly(
                    "Find key detail",
                    schema,
                    read_mounts={"book": archive},
                    tier="deep",
                    cache_dir=cache_dir,
                    name="explore-test",
                )

            self.assertEqual(ans, {"finding": "Key detail on page 3", "refs": ["book/notes.md"]})
            self.assertTrue(stats["distilled"])
            self.assertEqual(len(stats["toolTrace"]), 2)
            self.assertEqual(stats["toolTrace"][0]["tool"], "ls")
            self.assertEqual(stats["toolTrace"][1]["path"], "book/notes.md")
            # 2 toolUse turns (110 each) + final explore turn (350) + distill turn (120) = 690
            self.assertEqual(stats["usage"]["totalTokens"], 690)

            # Second identical explore_readonly hits cache without calling Popen.
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=AssertionError("explore cache should hit")
            ):
                ans_cached, stats_cached = runner.explore_readonly(
                    "Find key detail",
                    schema,
                    read_mounts={"book": archive},
                    tier="deep",
                    cache_dir=cache_dir,
                    name="explore-test",
                )
            self.assertEqual(ans_cached, ans)
            self.assertTrue(stats_cached["cached"])
            self.assertEqual(len(stats_cached["toolTrace"]), 2)

            # Verify direct JSON return from explore_readonly (no distillation) + fast fallback.
            fast_fallback_streams = [
                _pi_jsonl("", provider="magpie", model="opendesign/deepseek-v4.1-flash", stop_reason="error", error_message="503 unavailable"),
                _pi_jsonl(
                    '{"finding": "Direct JSON", "refs": ["book/notes.md"]}',
                    provider="magpie",
                    model="workbuddy/deepseek-v4.1-flash",
                    tools=[{"tool": "read", "args": {"path": "book/notes.md"}, "result": "Key detail"}],
                ),
            ]
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=lambda *a, **kw: _FakePopen(fast_fallback_streams.pop(0))
            ):
                ans_direct, stats_direct = runner.explore_readonly(
                    "Direct explore",
                    schema,
                    read_mounts={"book": archive},
                    tier="fast",
                )
            self.assertEqual(ans_direct["finding"], "Direct JSON")
            self.assertFalse(stats_direct["distilled"])
            self.assertTrue(stats_direct["fallbackUsed"])
            self.assertEqual(stats_direct["model"], "workbuddy/deepseek-v4.1-flash")
            self.assertEqual(len(stats_direct["toolTrace"]), 1)

            # Verify stopping job cancels cleanly without running subprocess.
            with self.assertRaises(ValueError):
                runner.ask_json("Stop", schema, job={"stopping": True})

            # Verify mount isolation: first call runs with ONLY "book" symlink inside cwd, second call is --no-tools distillation.
            self.assertEqual(observed[0]["entries"], ["book"])
            self.assertEqual(observed[0]["symlink_target"], archive.resolve())
            self.assertIn("--tools", observed[0]["cmd"])
            self.assertEqual(observed[0]["cmd"][observed[0]["cmd"].index("--tools") + 1], "read,grep,find,ls")
            self.assertIn("--no-tools", observed[1]["cmd"])

            # Verify max_tool_calls limit triggers clean termination + distillation.
            over_budget_stream = _pi_jsonl(
                "",
                tools=[
                    {"tool": "ls", "args": {"path": "book"}, "result": "notes.md\n"},
                    {"tool": "read", "args": {"path": "book/notes.md"}, "result": "Key detail on page 3"},
                    {"tool": "grep", "args": {"pattern": "detail", "path": "book"}, "result": "notes.md:1:Key detail"},
                ],
            )
            distill_stream_2 = _pi_jsonl('{"finding": "Limited", "refs": ["book/notes.md"]}')
            budget_streams = [over_budget_stream, distill_stream_2]
            with mock.patch.dict("os.environ", self.clean_env, clear=True), mock.patch(
                "engine.runner.subprocess.Popen", side_effect=lambda *a, **kw: _FakePopen(budget_streams.pop(0))
            ):
                ans_lim, stats_lim = runner.explore_readonly(
                    "Find detail with tight budget",
                    schema,
                    read_mounts={"book": archive},
                    max_tool_calls=2,
                )
            self.assertEqual(ans_lim["finding"], "Limited")
            self.assertTrue(stats_lim["distilled"])
            self.assertEqual(len(stats_lim["toolTrace"]), 2)

            # Verify explore_readonly packets mode.
            with mock.patch.dict("os.environ", self.clean_env, clear=True):
                with self.assertRaises(runner.PacketsNeeded) as pkt_ctx:
                    runner.explore_readonly(
                        "Packet explore",
                        schema,
                        read_mounts={"book": archive},
                        cache_dir=cache_dir,
                        packets=True,
                    )
                task_path = Path(pkt_ctx.exception.paths[0])
                task_data = json.loads(task_path.read_text(encoding="utf-8"))
                self.assertEqual(task_data["readMounts"], {"book": str(archive.resolve())})


if __name__ == "__main__":
    main()
