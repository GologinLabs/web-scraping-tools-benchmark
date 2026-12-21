#!/usr/bin/env python3
"""One command to install and run any benchmark tool.

  python bench.py list                      show the tools
  python bench.py calibrate                 calibration for Decathlon UK and Bayut
  python bench.py <tool> [options]          install (first time) and run a tool
  python bench.py <tool> --help             that tool's options
  python bench.py setup <tool|all>          install only
  python bench.py all [options]             run every tool that has credentials

On first use it creates a virtual environment in .venv/, installs the shared
and tool-specific requirements, and downloads Chromium for tools that launch
a local browser. Later runs skip anything already installed.
Works on macOS, Linux and Windows (Python 3.10+).
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
TOOLS_DIR = ROOT / "tools"
STAMPS = VENV / ".bench_installed"

# Tools that launch a local Chromium and need the browser binary downloaded.
NEEDS_CHROMIUM = {"playwright", "calibrate"}
# Order used by `bench.py all` (matches the article's categories).
ORDER = ["beautifulsoup", "scrapy", "selenium", "playwright", "scraperapi", "scrapingbee",
         "brightdata-web-unlocker", "zyte-api", "gologin-web-unlocker", "firecrawl",
         "browserbase", "tinyfish", "gologin-cloud-browser"]
EXIT_MISSING_CONFIG = 3


def say(msg: str) -> None:
    print(f"[bench] {msg}", flush=True)


def check_python() -> None:
    if sys.version_info < (3, 10):
        sys.exit(f"Python 3.10+ is required (found {sys.version.split()[0]}). "
                 "Install it from https://www.python.org/downloads/ and rerun.")


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ensure_venv() -> Path:
    py = venv_python()
    if not py.exists():
        say(f"creating virtual environment in {VENV}")
        venv.EnvBuilder(with_pip=True, clear=False).create(VENV)
        subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
    return py


def tool_dir(name: str) -> Path:
    return ROOT / "calibration" if name == "calibrate" else TOOLS_DIR / name


def requirement_files(name: str) -> list[Path]:
    files = [ROOT / "requirements.txt"]
    req = tool_dir(name) / "requirements.txt"
    if req.exists():
        files.append(req)
    return files


def install(name: str) -> Path:
    py = ensure_venv()
    files = requirement_files(name)
    digest = hashlib.sha1(b"".join(f.read_bytes() for f in files)).hexdigest()
    stamp = STAMPS / f"{name}.sha"
    if not stamp.exists() or stamp.read_text().strip() != digest:
        say(f"installing requirements for {name}")
        cmd = [str(py), "-m", "pip", "install", "--quiet"]
        for f in files:
            cmd += ["-r", str(f)]
        subprocess.check_call(cmd)
        if name in NEEDS_CHROMIUM:
            say("downloading Chromium for Playwright (one time, ~150 MB)")
            subprocess.check_call([str(py), "-m", "playwright", "install", "chromium"])
        STAMPS.mkdir(parents=True, exist_ok=True)
        stamp.write_text(digest)
    return py


def available_tools() -> list[str]:
    found = sorted(p.parent.name for p in TOOLS_DIR.glob("*/run.py"))
    return [t for t in ORDER if t in found] + [t for t in found if t not in ORDER]


def run(name: str, args: list[str]) -> int:
    script = tool_dir(name) / ("calibrate.py" if name == "calibrate" else "run.py")
    if not script.exists():
        say(f"unknown tool '{name}'. Try: python bench.py list")
        return 2
    py = install(name)
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    return subprocess.call([str(py), str(script), *args], cwd=str(script.parent), env=env)


def main() -> None:
    check_python()
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd, rest = argv[0], argv[1:]
    if cmd == "list":
        print("Tools:\n  " + "\n  ".join(available_tools()) + "\n\nAlso: calibrate")
        return
    if cmd == "setup":
        names = available_tools() + ["calibrate"] if (not rest or rest[0] == "all") else rest
        for n in names:
            install(n)
        say("setup complete")
        return
    if cmd == "all":
        report = {}
        for n in available_tools():
            say(f"===== {n} =====")
            code = run(n, rest)
            report[n] = {0: "done", EXIT_MISSING_CONFIG: "skipped (no credentials)"}.get(code, f"exit {code}")
        say("summary: " + ", ".join(f"{k}: {v}" for k, v in report.items()))
        return
    sys.exit(run(cmd, rest))


if __name__ == "__main__":
    main()
