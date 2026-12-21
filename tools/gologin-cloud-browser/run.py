#!/usr/bin/env python3
"""Gologin Cloud Browser: targets 1-5, driven with plain Playwright over CDP.

Same Playwright script as tools/playwright and tools/browserbase; only the
browser changes. The run uses one Gologin profile (GOLOGIN_PROFILE_ID), so
its fingerprint, proxy and cookies stay the same across runs, which is the
product's point. A new tab is opened for every target run.

Target 5 adds one step the other browsers cannot do: after the 10-minute
test the script stops the cloud profile, reconnects, and checks whether the
profile is still logged in (cookies saved in the profile).

The MCP half of this tool (Claude or Cursor driving the same profile) is a
manual test: see mcp/MCP_TEST.md.
"""
import sys
import time
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import requests  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from common import cli, config  # noqa: E402
from common.browser_flows import browser_fetch, browser_session_test  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import run_targets  # noqa: E402
from common.session import is_logged_in  # noqa: E402
from common.targets import session_urls  # noqa: E402

TOOL = "gologin-cloud-browser"
CONNECT = "cloudbrowser.gologin.com/connect"


def connect_urls(token: str, profile: str | None) -> tuple[str, str]:
    q = f"token={token}" + (f"&profile={profile}" if profile else "")
    return f"https://{CONNECT}?{q}", f"wss://{CONNECT}?{q}"


def stop_profile(token: str, profile: str | None) -> None:
    if not profile:
        return
    try:
        requests.delete(f"https://api.gologin.com/browser/{profile}/web",
                        headers={"Authorization": f"Bearer {token}"}, timeout=30)
    except requests.RequestException:
        pass


def open_browser(pw, token: str, profile: str | None, rec: Recorder):
    https_url, wss_url = connect_urls(token, profile)
    r = requests.get(https_url, timeout=60)  # starts the cloud profile, as in Gologin's docs
    if not r.ok:
        raise RuntimeError(f"Cloud Browser did not start: HTTP {r.status_code} "
                           f"{r.headers.get('X-Error-Reason', r.text[:200])}")
    browser = pw.chromium.connect_over_cdp(wss_url)
    ctx = browser.contexts[0] if browser.contexts else browser.new_context()
    rec.log(f"connected to Gologin Cloud Browser (profile {profile or 'auto-created'})")
    return browser, ctx


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Gologin Cloud Browser (Playwright over CDP) against the five targets")
    p.set_defaults(timeout=180)
    args = p.parse_args()
    token = config.require("GOLOGIN_TOKEN", tool_dir=TOOL_DIR)["GOLOGIN_TOKEN"]
    profile = config.env("GOLOGIN_PROFILE_ID")
    if profile and profile.startswith("your_"):
        profile = None
    targets = cli.parse_targets(args.targets)
    params = {"driver": "playwright connect_over_cdp", "endpoint": f"wss://{CONNECT}",
              "profile_id": profile or "auto-created (no persistence)", "tabs": "new tab per run"}
    rec = Recorder(TOOL, args, params, label=args.label, save_raw=not args.no_raw)
    if not profile:
        rec.log("GOLOGIN_PROFILE_ID not set: a new profile is created per connection, so cookies "
                "will not persist. Set it for the real test.")

    with sync_playwright() as pw:
        browser, ctx = open_browser(pw, token, profile, rec)
        try:
            def fetch(target, run_no):
                page = ctx.new_page()
                try:
                    return browser_fetch(page, target, args.timeout, rec, run_no)
                finally:
                    page.close()

            run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

            if 5 in targets:
                page = ctx.new_page()
                reconnect = {}
                browser_session_test(page, rec, args.session_minutes, args.session_interval,
                                     args.timeout, note="Gologin profile context",
                                     extra={"still_logged_in_after_reconnect": reconnect})
                # Persistence check: stop the profile, reconnect, look for the Logout link again.
                browser.close()
                stop_profile(token, profile)
                time.sleep(10)
                browser, ctx = open_browser(pw, token, profile, rec)
                page = ctx.new_page()
                page.goto(session_urls()["page_tmpl"].format(n=1), wait_until="domcontentloaded",
                          timeout=int(args.timeout * 1000))
                reconnect["result"] = is_logged_in(page.content())
                rec.log(f"T5 after stop + reconnect: {'STILL LOGGED IN' if reconnect['result'] else 'LOGGED OUT'}")
                (rec.dir / "summary_session_reconnect.txt").write_text(
                    f"still_logged_in_after_reconnect={reconnect['result']}\n", encoding="utf-8")
        finally:
            try:
                browser.close()
            except Exception:
                pass
            stop_profile(token, profile)
    rec.finalize()


if __name__ == "__main__":
    main()
