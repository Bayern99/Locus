"""Multi-project discovery and runtime configuration for Locus."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading

DEFAULT_BACKEND = "pi"
DEFAULT_DEEP_PROVIDER = "magpie"
DEFAULT_DEEP_MODEL = "kimi-code-cn/k3.1-pro"
DEFAULT_DEEP_FALLBACK_MODEL = "opendesign/deepseek-v4.1-flash"
DEFAULT_DEEP_EFFORT = "high"
DEFAULT_FAST_PROVIDER = "magpie"
DEFAULT_FAST_MODEL = "opendesign/deepseek-v4.1-flash"
DEFAULT_FAST_FALLBACK_MODEL = "workbuddy/deepseek-v4.1-flash"
DEFAULT_FAST_EFFORT = "high"
DEFAULT_CODEX_MODEL = "gpt-6.2-astra"
_MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

_KNOWN_PROVIDERS = frozenset({
    "magpie",
    "collabosm",
    "openai",
    "openai-codex",
    "anthropic",
    "google",
    "google-vertex",
    "gemini",
    "deepseek",
    "openrouter",
    "kimi-code",
    "kimi-coding",
    "moonshotai",
    "moonshotai-cn",
    "xai",
    "groq",
    "cerebras",
    "mistral",
    "together",
    "fireworks",
    "baseten",
    "nvidia",
    "azure",
    "amazon-bedrock",
    "github-copilot",
    "huggingface",
    "minimax",
    "minimax-cn",
    "zai",
    "zai-coding-cn",
    "opencode",
    "opencode-go",
    "cloudflare-ai-gateway",
    "cloudflare-workers-ai",
    "vercel-ai-gateway",
    "ant-ling",
    "meta",
    "qwen-token-plan",
    "qwen-token-plan-cn",
    "qwen-token-plan-individual",
    "qwen-token-plan-individual-cn",
    "xiaomi",
    "xiaomi-token-plan-ams",
    "xiaomi-token-plan-cn",
    "xiaomi-token-plan-sgp",
})

_LOCK = threading.Lock()
_OVERRIDES = {
    "projects": (),
    "readings": (),
    "sources": (),
    "backend": None,
    "model": None,
    "fast_model": None,
    "effort": None,
    "fast_effort": None,
}


def env(locus_key, palace_key="", default=""):
    """Read LOCUS_* first, then legacy PALACE_*, then default."""
    value = os.environ.get(locus_key)
    if value:
        return value
    if palace_key:
        value = os.environ.get(palace_key)
        if value:
            return value
    return default


def _split_paths(items):
    if not items:
        return ()
    if isinstance(items, (str, Path)):
        items = [items]
    out = []
    for item in items:
        if not item:
            continue
        for part in str(item).split(os.pathsep):
            text = part.strip()
            if text:
                out.append(text)
    return tuple(out)


def configure(
    projects=None,
    readings=None,
    sources=None,
    backend=None,
    model=None,
    fast_model=None,
    effort=None,
    fast_effort=None,
):
    """Set runtime project/root and model/backend overrides."""
    with _LOCK:
        if projects is not None:
            _OVERRIDES["projects"] = _split_paths(projects)
        if readings is not None:
            _OVERRIDES["readings"] = _split_paths(readings)
        if sources is not None:
            _OVERRIDES["sources"] = _split_paths(sources)
        if backend is not None:
            _OVERRIDES["backend"] = str(backend).strip() or None
        if model is not None:
            _OVERRIDES["model"] = str(model).strip() or None
        if fast_model is not None:
            _OVERRIDES["fast_model"] = str(fast_model).strip() or None
        if effort is not None:
            _OVERRIDES["effort"] = str(effort).strip() or None
        if fast_effort is not None:
            _OVERRIDES["fast_effort"] = str(fast_effort).strip() or None


def reset():
    """Clear runtime overrides."""
    with _LOCK:
        _OVERRIDES["projects"] = ()
        _OVERRIDES["readings"] = ()
        _OVERRIDES["sources"] = ()
        _OVERRIDES["backend"] = None
        _OVERRIDES["model"] = None
        _OVERRIDES["fast_model"] = None
        _OVERRIDES["effort"] = None
        _OVERRIDES["fast_effort"] = None


def _get_overrides():
    with _LOCK:
        return {k: list(v) if isinstance(v, tuple) else v for k, v in _OVERRIDES.items()}


def parse_model_spec(spec, default_provider=DEFAULT_DEEP_PROVIDER):
    """Split a model spec into (provider, model_id), preserving slash-containing model IDs."""
    text = str(spec or "").strip()
    if not text:
        return (default_provider, "")
    slash_count = text.count("/")
    if slash_count == 0:
        return (default_provider, text)
    prefix, rest = text.split("/", 1)
    if slash_count >= 2 or prefix.lower() in _KNOWN_PROVIDERS or prefix == default_provider:
        return (prefix, rest)
    return (default_provider, text)


def _detect_chrome(override=None):
    if override and str(override).strip():
        return str(override).strip()
    from_env = env("LOCUS_CHROME")
    if from_env and from_env.strip():
        return from_env.strip()
    for binary in ("google-chrome", "chromium"):
        found = shutil.which(binary)
        if found:
            return found
    try:
        if Path(_MAC_CHROME).is_file():
            return _MAC_CHROME
    except OSError:
        pass
    return ""


def runtime_config(overrides=None):
    """Resolve active backend, two-tier model specs/efforts, and Chrome binary path."""
    ov = dict(overrides) if isinstance(overrides, dict) else {}
    cfg_ov = _get_overrides()

    def pick(ov_keys, cfg_key, env_key, legacy_env="", default=""):
        if isinstance(ov_keys, str):
            ov_keys = (ov_keys,)
        for key in ov_keys:
            val = ov.get(key)
            if val is not None and str(val).strip():
                return str(val).strip()
        if cfg_key and cfg_ov.get(cfg_key):
            return str(cfg_ov[cfg_key]).strip()
        if env_key:
            val = env(env_key, legacy_env)
            if val and str(val).strip():
                return str(val).strip()
        return default

    backend = pick(("backend",), "backend", "LOCUS_BACKEND", default=DEFAULT_BACKEND).lower()
    legacy_model = "PALACE_MODEL" if backend == "codex" else ""
    legacy_effort = "PALACE_EFFORT" if backend == "codex" else ""

    if backend == "codex":
        deep_spec = pick(("model", "deep_model", "deepModel"), "model", "LOCUS_MODEL", legacy_model, DEFAULT_CODEX_MODEL)
        deep_provider, deep_model = parse_model_spec(deep_spec, default_provider="codex")
        deep_fallback = pick(("deep_fallback_model", "deepFallbackModel"), None, "LOCUS_DEEP_FALLBACK_MODEL", default="")
        deep_effort = pick(("effort", "deep_effort", "deepEffort"), "effort", "LOCUS_EFFORT", legacy_effort, DEFAULT_DEEP_EFFORT)

        fast_spec = pick(("fast_model", "fastModel"), "fast_model", "LOCUS_FAST_MODEL", default=deep_spec)
        fast_provider, fast_model = parse_model_spec(fast_spec, default_provider="codex")
        fast_effort = pick(("fast_effort", "fastEffort"), "fast_effort", "LOCUS_FAST_EFFORT", default=DEFAULT_FAST_EFFORT)
        fast_fallback = pick(("fallback_model", "fallbackModel"), None, "LOCUS_FAST_FALLBACK_MODEL", default="")
    else:
        deep_spec = pick(("model", "deep_model", "deepModel"), "model", "LOCUS_MODEL", default=DEFAULT_DEEP_MODEL)
        deep_provider, deep_model = parse_model_spec(deep_spec, default_provider=DEFAULT_DEEP_PROVIDER)
        default_deep_fb = (
            DEFAULT_DEEP_FALLBACK_MODEL
            if (deep_provider, deep_model) == (DEFAULT_DEEP_PROVIDER, DEFAULT_DEEP_MODEL)
            else ""
        )
        deep_fallback = pick(
            ("deep_fallback_model", "deepFallbackModel"),
            None,
            "LOCUS_DEEP_FALLBACK_MODEL",
            default=default_deep_fb,
        )
        deep_effort = pick(("effort", "deep_effort", "deepEffort"), "effort", "LOCUS_EFFORT", default=DEFAULT_DEEP_EFFORT)

        fast_spec = pick(("fast_model", "fastModel"), "fast_model", "LOCUS_FAST_MODEL", default="")
        if fast_spec:
            fast_provider, fast_model = parse_model_spec(fast_spec, default_provider=DEFAULT_FAST_PROVIDER)
            default_fb = (
                DEFAULT_FAST_FALLBACK_MODEL
                if (fast_provider, fast_model) == (DEFAULT_FAST_PROVIDER, DEFAULT_FAST_MODEL)
                else ""
            )
        else:
            fast_provider, fast_model = DEFAULT_FAST_PROVIDER, DEFAULT_FAST_MODEL
            default_fb = DEFAULT_FAST_FALLBACK_MODEL
        fast_fallback = pick(("fallback_model", "fallbackModel"), None, "LOCUS_FAST_FALLBACK_MODEL", default=default_fb)
        fast_effort = pick(("fast_effort", "fastEffort"), "fast_effort", "LOCUS_FAST_EFFORT", default=DEFAULT_FAST_EFFORT)

    return {
        "backend": backend,
        "deep": {
            "provider": deep_provider,
            "model": deep_model,
            "fallbackModel": deep_fallback,
            "effort": deep_effort,
        },
        "fast": {
            "provider": fast_provider,
            "model": fast_model,
            "fallbackModel": fast_fallback,
            "effort": fast_effort,
        },
        "chrome": _detect_chrome(ov.get("chrome")),
    }


def _load_json(path):
    try:
        if not path.is_file():
            return None
    except OSError:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"配置文件格式错误: {path}") from exc


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
        temp = f.name
    os.replace(temp, path)


def _as_list(value):
    if not value:
        return []
    if isinstance(value, (str, Path)):
        return [str(value)]
    if isinstance(value, (list, tuple)):
        return [str(x) for x in value if x]
    return []


def _resolve_entry(entry, base):
    p = Path(str(entry)).expanduser()
    return (p if p.is_absolute() else base / p).resolve()


def _dedupe(paths):
    seen = set()
    out = []
    for path in paths:
        resolved = Path(path).expanduser().resolve()
        if resolved not in seen:
            seen.add(resolved)
            out.append(resolved)
    return out


def _project_readings(project_dir):
    proj = Path(project_dir).expanduser().resolve()
    manifest = _load_json(proj / ".locus.json")
    if isinstance(manifest, dict) and "readings" in manifest and manifest["readings"] is not None:
        return [_resolve_entry(item, proj) for item in _as_list(manifest["readings"])]
    return [(proj / "deep-reading").resolve()]


def _project_sources(project_dir):
    proj = Path(project_dir).expanduser().resolve()
    manifest = _load_json(proj / ".locus.json")
    if isinstance(manifest, dict) and "sources" in manifest and manifest["sources"] is not None:
        return [_resolve_entry(item, proj) for item in _as_list(manifest["sources"])]
    return [(proj / "research").resolve()]


def _home_dir(home=None):
    if home is None:
        from . import catalog

        home = catalog.HOME
    return Path(home).expanduser().resolve()


def reading_roots(home=None):
    """Return deduplicated reading-archive parent directories in priority order."""
    home_dir = _home_dir(home)
    roots = [home_dir / "palace" / "readings"]
    overrides = _get_overrides()

    if overrides["projects"] or overrides["readings"]:
        for proj in overrides["projects"]:
            roots.extend(_project_readings(proj))
        for item in overrides["readings"]:
            roots.append(Path(item).expanduser().resolve())
        return _dedupe(roots)

    env_projects = env("LOCUS_PROJECT")
    env_readings = env("LOCUS_READINGS", "PALACE_READINGS")
    if env_projects or env_readings:
        for proj in _split_paths(env_projects):
            roots.extend(_project_readings(proj))
        for item in _split_paths(env_readings):
            roots.append(Path(item).expanduser().resolve())
        return _dedupe(roots)

    cwd = Path.cwd().resolve()
    if cwd != home_dir and (cwd / ".locus.json").is_file():
        cwd_cfg = _load_json(cwd / ".locus.json") or {}
        for proj in _as_list(cwd_cfg.get("projects")):
            roots.extend(_project_readings(_resolve_entry(proj, cwd)))
        if "readings" in cwd_cfg and cwd_cfg["readings"] is not None:
            for item in _as_list(cwd_cfg["readings"]):
                roots.append(_resolve_entry(item, cwd))
        elif "projects" not in cwd_cfg:
            roots.append((cwd / "deep-reading").resolve())

    local_cfg = _load_json(home_dir / "locus.local.json")
    if isinstance(local_cfg, dict):
        for proj in _as_list(local_cfg.get("projects")):
            roots.extend(_project_readings(_resolve_entry(proj, home_dir)))
        for item in _as_list(local_cfg.get("readings")):
            roots.append(_resolve_entry(item, home_dir))

    return _dedupe(roots)


def source_roots(archive_root=None, home=None):
    """Return deduplicated source-file directories for resolving Archive.original()."""
    home_dir = _home_dir(home)
    overrides = _get_overrides()
    roots = []

    for item in overrides["sources"]:
        roots.append(Path(item).expanduser().resolve())
    for proj in overrides["projects"]:
        roots.extend(_project_sources(proj))

    for item in _split_paths(env("LOCUS_SOURCES", "PALACE_SOURCES")):
        roots.append(Path(item).expanduser().resolve())
    for proj in _split_paths(env("LOCUS_PROJECT")):
        roots.extend(_project_sources(proj))

    if archive_root is not None:
        proj = Path(archive_root).expanduser().resolve().parent.parent
        manifest = _load_json(proj / ".locus.json")
        if isinstance(manifest, dict) and "sources" in manifest and manifest["sources"] is not None:
            for item in _as_list(manifest["sources"]):
                roots.append(_resolve_entry(item, proj))
        research = proj / "research"
        if research.is_dir():
            roots.append(research.resolve())

    cwd = Path.cwd().resolve()
    if cwd != home_dir and (cwd / ".locus.json").is_file():
        cwd_cfg = _load_json(cwd / ".locus.json") or {}
        for item in _as_list(cwd_cfg.get("sources")):
            roots.append(_resolve_entry(item, cwd))
        for proj in _as_list(cwd_cfg.get("projects")):
            roots.extend(_project_sources(_resolve_entry(proj, cwd)))

    local_cfg = _load_json(home_dir / "locus.local.json")
    if isinstance(local_cfg, dict):
        for item in _as_list(local_cfg.get("sources")):
            roots.append(_resolve_entry(item, home_dir))
        for proj in _as_list(local_cfg.get("projects")):
            roots.extend(_project_sources(_resolve_entry(proj, home_dir)))

    return _dedupe(roots)


def register_project(project_dir, home=None, init_manifest=False):
    """Register an external research project in home/locus.local.json."""
    home_dir = _home_dir(home)
    proj = Path(project_dir).expanduser().resolve()
    if not proj.is_dir():
        raise ValueError(f"找不到研究项目目录 {proj}")

    manifest_path = proj / ".locus.json"
    created_manifest = False
    if init_manifest and not manifest_path.exists():
        _write_json(
            manifest_path,
            {"name": proj.name, "readings": ["deep-reading"], "sources": ["research"]},
        )
        created_manifest = True

    local_path = home_dir / "locus.local.json"
    existing = _load_json(local_path)
    data = dict(existing) if isinstance(existing, dict) else {}
    projects = _as_list(data.get("projects"))
    resolved = [_resolve_entry(p, home_dir) for p in projects]
    if proj not in resolved:
        projects.append(str(proj))
    else:
        # Normalize entries to resolved deduplicated strings preserving order.
        deduped = []
        seen = set()
        for raw, r in zip(projects, resolved):
            if r not in seen:
                seen.add(r)
                deduped.append(str(r) if r == proj else raw)
        projects = deduped
    data["projects"] = projects
    data.setdefault("readings", [])
    data.setdefault("sources", [])
    _write_json(local_path, data)
    return {
        "project": str(proj),
        "manifest": str(manifest_path) if manifest_path.is_file() else None,
        "manifestCreated": created_manifest,
        "localConfig": str(local_path),
        "readingRoots": [str(p) for p in _project_readings(proj)],
        "sourceRoots": [str(p) for p in _project_sources(proj)],
    }


def _configured_projects(home_dir):
    overrides = _get_overrides()
    items = []
    if overrides["projects"] or overrides["readings"]:
        items.extend(Path(p).expanduser().resolve() for p in overrides["projects"])
    elif env("LOCUS_PROJECT") or env("LOCUS_READINGS", "PALACE_READINGS"):
        items.extend(Path(p).expanduser().resolve() for p in _split_paths(env("LOCUS_PROJECT")))
    else:
        cwd = Path.cwd().resolve()
        if cwd != home_dir and (cwd / ".locus.json").is_file():
            cwd_cfg = _load_json(cwd / ".locus.json") or {}
            items.extend(_resolve_entry(p, cwd) for p in _as_list(cwd_cfg.get("projects")))
            if "projects" not in cwd_cfg:
                items.append(cwd)
        local_cfg = _load_json(home_dir / "locus.local.json")
        if isinstance(local_cfg, dict):
            items.extend(_resolve_entry(p, home_dir) for p in _as_list(local_cfg.get("projects")))
    return _dedupe(items)


def project_status(home=None):
    """Return active configuration, project roots, reading/source roots, and archive count."""
    home_dir = _home_dir(home)
    local_path = home_dir / "locus.local.json"
    r_roots = reading_roots(home_dir)
    s_roots = source_roots(home=home_dir)
    archives = set()
    for root in r_roots:
        try:
            if root.exists():
                for p in root.glob("*/checkpoint.json"):
                    archives.add(p.parent.name)
        except OSError:
            continue
    projects = []
    for proj in _configured_projects(home_dir):
        projects.append(
            {
                "path": str(proj),
                "exists": proj.is_dir(),
                "manifest": (proj / ".locus.json").is_file(),
                "readings": [str(p) for p in _project_readings(proj)],
                "sources": [str(p) for p in _project_sources(proj)],
            }
        )
    return {
        "home": str(home_dir),
        "localConfig": str(local_path) if local_path.is_file() else None,
        "cliOverrides": _get_overrides(),
        "projects": projects,
        "readingRoots": [str(p) for p in r_roots],
        "sourceRoots": [str(p) for p in s_roots],
        "archivesCount": len(archives),
    }
