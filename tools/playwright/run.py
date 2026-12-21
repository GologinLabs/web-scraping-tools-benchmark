#!/usr/bin/env python3
"""Playwright (local Chromium): targets 1-5.

A fresh browser context per run (no cookies carried between runs), so every
attempt starts like a first-time visitor. bench.py runs
`playwright install chromium` on first use.
"""
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

from importlib.metadata import version  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

from common import cli, config  # noqa: E402
from common.browser_flows import browser_fetch, browser_session_test  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import DEFAULT_HEADERS, run_targets  # noqa: E402

TOOL = "playwright"


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Playwright + local Chromium against the five benchmark targets")
    p.add_argument("--headed", action="store_true", help="Show the browser window")
    args = p.parse_args()
    targets = cli.parse_targets(args.targets)

    params = {"library": f"playwright {version('playwright')}", "browser": "chromium",
              "headless": not args.headed, "context": "fresh per run",
              "proxy": "none (own IP)"}
    label = args.label or "raw"
    rec = Recorder(TOOL, args, params, label=label, save_raw=not args.no_raw)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not args.headed)
        ctx_opts = {"user_agent": DEFAULT_HEADERS["User-Agent"], "locale": "en-US",
                    "viewport": {"width": 1366, "height": 900}}

        def fetch(target, run_no):
            ctx = browser.new_context(**ctx_opts)
            try:
                return browser_fetch(ctx.new_page(), target, args.timeout, rec, run_no)
            finally:
                ctx.close()

        run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

        if 5 in targets:
            ctx = browser.new_context(**ctx_opts)
            browser_session_test(ctx.new_page(), rec, args.session_minutes, args.session_interval,
                                 args.timeout, note="one context kept open for the whole test")
            ctx.close()
        browser.close()
    rec.finalize()


if __name__ == "__main__":
    main()
