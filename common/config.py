"""Environment loading and credential checks shared by every tool.

Load order: repo-root .env first, then the tool's own .env (tool values win).
Real .env files are git-ignored; only .env.example files are committed.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "results"

PLACEHOLDER_PREFIXES = ("your_", "YOUR_", "<", "xxx", "changeme")

# Exit code used when credentials are missing, so `bench.py all` can skip the tool.
EXIT_MISSING_CONFIG = 3


def load_env(tool_dir: Path | str | None = None) -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:  # dotenv is in common/requirements.txt; this is a safety net
        return
    load_dotenv(REPO_ROOT / ".env", override=False)
    if tool_dir:
        load_dotenv(Path(tool_dir) / ".env", override=True)


def env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def env_bool(name: str, default: bool = False) -> bool:
    value = env(name)
    if value is None:
        return default
    return value.lower() in ("1", "true", "yes", "on")


def _is_placeholder(value: str | None) -> bool:
    return value is None or value.strip() == "" or value.startswith(PLACEHOLDER_PREFIXES)


def require(*names: str, tool_dir: Path | str | None = None) -> dict[str, str]:
    """Return the requested env vars, or exit with a clear message if any are missing."""
    missing = [n for n in names if _is_placeholder(os.getenv(n))]
    if missing:
        where = f"{Path(tool_dir).resolve().relative_to(REPO_ROOT).as_posix()}/.env" if tool_dir else ".env"
        print("\n[config] Missing credentials: " + ", ".join(missing))
        print(f"[config] Copy {where}.example to {where} and fill them in, then rerun.\n")
        sys.exit(EXIT_MISSING_CONFIG)
    return {n: os.getenv(n, "").strip() for n in names}


SECRET_HINTS = ("key", "token", "password", "secret", "auth", "apikey")


def redact(obj):
    """Redact anything that looks like a credential before it is written to disk."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if any(h in str(k).lower() for h in SECRET_HINTS):
                out[k] = "***"
            else:
                out[k] = redact(v)
        return out
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    if isinstance(obj, str) and "@" in obj and "://" in obj:
        # proxy URLs like http://user:pass@host:port -> keep host only
        scheme, rest = obj.split("://", 1)
        return f"{scheme}://***@{rest.split('@', 1)[-1]}"
    return obj


_SECRET_IN_TEXT = None


def scrub(text):
    """Remove credentials from free text (error messages, URLs) before it is logged or saved."""
    global _SECRET_IN_TEXT
    import re
    if not isinstance(text, str) or not text:
        return text
    if _SECRET_IN_TEXT is None:
        _SECRET_IN_TEXT = [
            re.compile(r"(?i)((?:api_?key|apikey|token|key|password|secret)=)[^&\s'\"]+"),
            re.compile(r"(://)[^/\s:@]+:[^/\s@]+@"),          # user:pass@host
            re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{12,}"),
        ]
    a, b, bearer = _SECRET_IN_TEXT
    text = a.sub(lambda m: m.group(1) + "***", text)
    text = b.sub(lambda m: m.group(1) + "***@", text)
    return bearer.sub(lambda m: m.group(1) + "***", text)
