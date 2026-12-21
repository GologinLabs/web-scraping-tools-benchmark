#!/usr/bin/env python3
"""Browserbase: targets 1-5, driven with plain Playwright over CDP.

Plain Playwright (not Stagehand or Browser Use) keeps the comparison with the
local Playwright run and Gologin Cloud Browser exact: same script, different
browser. One Browserbase session per target run (fresh browser, like the local
test), plus one long session for target 5. Session ids are saved so you can
open each replay in the Browserbase dashboard to watch the run.
"""
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

from browserbase import Browserbase  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from common import cli, config  # noqa: E402
from common.browser_flows import browser_fetch, browser_session_test  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import run_targets  # noqa: E402

TOOL = "browserbase"


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Browserbase (Playwright over CDP) against the five benchmark targets")
    p.set_defaults(timeout=180)
    args = p.parse_args()
    creds = config.require("BROWSERBASE_API_KEY", "BROWSERBASE_PROJECT_ID", tool_dir=TOOL_DIR)
    use_proxies = config.env_bool("BROWSERBASE_PROXIES", False)
    targets = cli.parse_targets(args.targets)
    params = {"driver": "playwright connect_over_cdp", "proxies": use_proxies}
    rec = Recorder(TOOL, args, params, label=args.label, save_raw=not args.no_raw)
    bb = Browserbase(api_key=creds["BROWSERBASE_API_KEY"])

    def new_session(keep_alive: bool = False, timeout_s: int | None = None):
        kwargs = {"project_id": creds["BROWSERBASE_PROJECT_ID"]}
        if timeout_s:
            kwargs["timeout"] = timeout_s  # session length in seconds; default may be shorter than T5
        if use_proxies:
            kwargs["proxies"] = True
        if keep_alive:
            kwargs["keep_alive"] = True
        return bb.sessions.create(**kwargs)

    with sync_playwright() as pw:
        def fetch(target, run_no):
            session = new_session()
            rec.log(f"T{target.id} run {run_no}: Browserbase session {session.id}")
            browser = pw.chromium.connect_over_cdp(session.connect_url)
            try:
                ctx = browser.contexts[0] if browser.contexts else browser.new_context()
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                result = browser_fetch(page, target, args.timeout, rec, run_no)
                result.params = {**result.params, **params, "session_id": session.id}
                return result
            finally:
                browser.close()

        run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

        if 5 in targets:
            session = new_session(timeout_s=(args.session_minutes + 5) * 60)
            rec.log(f"T5 Browserbase session {session.id}")
            browser = pw.chromium.connect_over_cdp(session.connect_url)
            ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            browser_session_test(page, rec, args.session_minutes, args.session_interval, args.timeout,
                                 note=f"Browserbase session {session.id}",
                                 extra={"browserbase_session_id": session.id})
            browser.close()
    rec.finalize()


if __name__ == "__main__":
    main()
