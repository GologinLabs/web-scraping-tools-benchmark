#!/usr/bin/env python3
"""MCP agent test: a Gologin profile driven only through MCP tools (targets 1-5).

This replays, deterministically, the tool calls an LLM agent (Claude Code,
Claude Desktop, Cursor) makes when it has two MCP servers:

  gologin-mcp      manages the browser profile: read it, stop it, read its cookies
  @playwright/mcp  drives pages inside that profile over the Gologin Cloud Browser CDP endpoint

gologin-mcp has no navigate/read-page tool, so page work goes through
Playwright MCP connected to the same profile. No LLM is involved here, so
results are reproducible; MCP_TEST.md shows how to run the same servers
from Claude or Cursor yourself. Every page is scored with common/extract.py and
common/classify.py, exactly like every other tool.

Target 5 also runs through MCP only: Playwright MCP logs in on
quotes.toscrape.com inside the profile, then every minute for 10 minutes loads
a quotes page and the IP echo. Afterwards gologin-mcp stops the profile, the
profile is started again, and Playwright MCP checks whether the login survived
(cookies saved in the profile), as the scripted Cloud Browser test does.

Run from the repo root:
  .venv/Scripts/python.exe tools/gologin-cloud-browser/mcp/agent_test.py           (Windows)
  .venv/bin/python tools/gologin-cloud-browser/mcp/agent_test.py                   (macOS/Linux)
Options: --targets 1,2,3,4,5 (default) --runs 3 --delay 2 --session-minutes 10 --label <name>
Needs Node.js 18+ (npx) and GOLOGIN_TOKEN + GOLOGIN_PROFILE_ID in tools/gologin-cloud-browser/.env.
"""
import asyncio
import json
import os
import sys
import tempfile
import time
from contextlib import AsyncExitStack
from pathlib import Path

MCP_DIR = Path(__file__).resolve().parent
TOOL_DIR = MCP_DIR.parent
ROOT = TOOL_DIR.parents[1]
sys.path.insert(0, str(ROOT))

import requests  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

from common import cli, config  # noqa: E402
from common.classify import classify  # noqa: E402
from common.extract import extract  # noqa: E402
from common.recorder import Recorder, now_utc  # noqa: E402
from common.runner import parse_ip  # noqa: E402
from common.targets import SESSION_PASSWORD, SESSION_USERNAME, get_targets, session_urls  # noqa: E402

TOOL = "gologin-cloud-browser-mcp"
GOLOGIN_MCP = "gologin-mcp@0.0.12"
PLAYWRIGHT_MCP = "@playwright/mcp@0.0.83"
CONNECT = "cloudbrowser.gologin.com/connect"
NPX = "npx.cmd" if os.name == "nt" else "npx"
CALL_TIMEOUT_S = 120
SETTLE_S = {"static": 0,"spa": 1.5, "decathlon": 4, "amazon": 4, "walmart": 4, "bayut": 4}

COUNT_JS = "() => document.querySelectorAll('div.quote').length"
STATUS_JS = "() => (performance.getEntriesByType('navigation')[0] || {}).responseStatus || null"
HTML_JS = "() => document.documentElement.outerHTML"
LOGGED_IN_JS = "() => !!document.querySelector('a[href=\"/logout\"]')"
BODY_TEXT_JS = "() => document.body ? document.body.innerText : ''"
LOGIN_JS = ("() => { document.querySelector('#username').value = '%s'; "
            "document.querySelector('#password').value = '%s'; "
            "document.querySelector('form').submit(); return true; }" % (SESSION_USERNAME, SESSION_PASSWORD))


def text_of(res) -> str:
    return "\n".join(getattr(c, "text", "") for c in res.content)


def result_value(res):
    """Playwright MCP puts the JS return value under '### Result' as JSON."""
    txt = text_of(res)
    if "### Result" not in txt:
        return None
    body = txt.split("### Result", 1)[1].lstrip("\n").split("\n### ", 1)[0].strip()
    try:
        return json.loads(body)
    except Exception:
        return body


class Transcript:
    """Every MCP tool call, in order, so a run can be audited."""

    def __init__(self, rec: Recorder):
        self.rec = rec
        self.path = rec.dir / "mcp_transcript.jsonl"

    async def call(self, server: str, session, tool: str, args: dict):
        t0 = time.perf_counter()
        # A time limit on every call: a dropped Cloud Browser connection once left a call
        # waiting forever (session check 8 of a run on 10 Nov hung for 25+ minutes).
        res = await session.call_tool(tool, args, read_timeout_seconds=CALL_TIMEOUT_S)
        secs = round(time.perf_counter() - t0, 2)
        shown = {k: (v if len(str(v)) < 120 else str(v)[:117] + "...") for k, v in args.items()}
        preview = text_of(res).replace("\n", " ")[:300]
        is_error = bool(getattr(res, "is_error", False) or getattr(res, "isError", False))
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at_utc": now_utc().isoformat(), "server": server, "tool": tool,
                                "args": config.redact(shown), "seconds": secs, "is_error": is_error,
                                "result_preview": config.scrub(preview)}) + "\n")
        self.rec.log(f"MCP {server}.{tool} ({secs}s)")
        if is_error:
            raise RuntimeError(f"{server}.{tool} returned an error: {preview[:200]}")
        return res


def gologin_body(res):
    txt = text_of(res)
    if "Response Body:" in txt:
        txt = txt.split("Response Body:", 1)[1]
    try:
        return json.loads(txt.strip())
    except Exception:
        return txt.strip()


async def run_targets_mcp(pw, rec, tx, targets, args) -> None:
    """Targets 1-4: navigate, wait or scroll, read status + HTML, screenshot."""
    # A standard 1280x720 window, as the scripted test uses. In a taller window all 10 first
    # quotes fit on screen, nothing can scroll, and the infinite scroll never loads more.
    try:
        await tx.call("playwright", pw, "browser_resize", {"width": 1280, "height": 720})
    except Exception as exc:
        rec.log(f"browser_resize failed: {exc}")
    for run_no in range(1, args.runs + 1):
        for t in targets:
            started, t0 = now_utc(), time.perf_counter()
            status = html = error = None
            try:
                await tx.call("playwright", pw, "browser_navigate", {"url": t.url})
                if t.kind == "spa":
                    # Scroll like an agent would: press End, wait, count quotes (max 8 times).
                    await asyncio.sleep(SETTLE_S["spa"])
                    for _ in range(8):
                        n = result_value(await tx.call("playwright", pw, "browser_evaluate", {"function": COUNT_JS}))
                        if isinstance(n, int) and n >= 30:
                            break
                        await tx.call("playwright", pw, "browser_press_key", {"key": "End"})
                        await tx.call("playwright", pw, "browser_wait_for", {"time": 1.2})
                elif SETTLE_S.get(t.kind, 0):
                    await tx.call("playwright", pw, "browser_wait_for", {"time": SETTLE_S[t.kind]})
                status = result_value(await tx.call("playwright", pw, "browser_evaluate", {"function": STATUS_JS}))
                html = result_value(await tx.call("playwright", pw, "browser_evaluate", {"function": HTML_JS}))
                await tx.call("playwright", pw, "browser_take_screenshot",
                              {"filename": f"t{t.id}_run{run_no}.png"})
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
            elapsed = time.perf_counter() - t0
            status = status if isinstance(status, int) else None
            html = html if isinstance(html, str) else None
            ext = extract(t.kind, html, "html") if html else None
            outcome, reason = classify(ext, status, html, error=error)
            raw = rec.save_raw(f"t{t.id}_run{run_no}", html, "html") if html else ""
            rec.record_target(target=t, run_no=run_no, started=started, finished=now_utc(),
                              elapsed=elapsed, status=status, outcome=outcome, reason=reason,
                              extraction=ext, raw_file=raw,
                              params={"via": "playwright-mcp browser_navigate/evaluate"})
            await asyncio.sleep(args.delay)


async def logged_in(pw, tx) -> bool:
    return result_value(await tx.call("playwright", pw, "browser_evaluate", {"function": LOGGED_IN_JS})) is True


async def run_session_mcp(pw, rec, tx, args) -> bool:
    """Target 5: log in through MCP, then check login + exit IP every interval for N minutes."""
    urls = session_urls()
    login_ok = False
    try:
        await tx.call("playwright", pw, "browser_navigate", {"url": urls["login"]})
        await tx.call("playwright", pw, "browser_evaluate", {"function": LOGIN_JS})
        await tx.call("playwright", pw, "browser_wait_for", {"time": 2})
        login_ok = await logged_in(pw, tx)
    except Exception as exc:
        rec.log(f"T5 login error: {exc}")
    rec.log(f"T5 login via MCP: {'OK' if login_ok else 'FAILED'}")

    ticks = int(args.session_minutes * 60 // args.session_interval) + 1
    start = time.perf_counter()
    for tick in range(ticks):
        wait = start + tick * args.session_interval - time.perf_counter()
        if wait > 0:
            await asyncio.sleep(wait)
        at, t0 = now_utc(), time.perf_counter()
        n = (tick % 10) + 1
        logged, ip, note = None, None, f"page {n}"

        async def check():
            await tx.call("playwright", pw, "browser_navigate", {"url": urls["page_tmpl"].format(n=n)})
            is_in = await logged_in(pw, tx)
            await tx.call("playwright", pw, "browser_navigate", {"url": urls["ip"]})
            return is_in, parse_ip(str(result_value(await tx.call("playwright", pw, "browser_evaluate",
                                                                  {"function": BODY_TEXT_JS}))))
        try:
            try:
                logged, ip = await check()
            except Exception as first:
                # The MCP link to the cloud browser dropped or timed out: reconnect once to the
                # same profile (its cookies persist, so this is fair) and repeat the check.
                rec.log(f"T5 tick {tick}: {type(first).__name__}; reconnecting Playwright MCP and retrying")
                await pw.reopen()
                logged, ip = await check()
                note += f" (retried after reconnect: {type(first).__name__})"
        except Exception as exc:
            logged = bool(logged)
            note = f"{type(exc).__name__}: {str(exc)[:200]}"
        rec.record_session_tick(tick=tick, minute=(time.perf_counter() - start) / 60, at=at,
                                elapsed=time.perf_counter() - t0, logged_in=logged, ip=ip,
                                status=None, note=note)
    return login_ok


class PlaywrightMCP:
    """A Playwright MCP connection to the Gologin profile that can be reopened if it drops."""

    def __init__(self, params, rec):
        self.params, self.rec, self.stack, self.session = params, rec, None, None

    async def open(self):
        self.stack = AsyncExitStack()
        r, w = await self.stack.enter_async_context(stdio_client(self.params))
        self.session = await self.stack.enter_async_context(ClientSession(r, w))
        await self.session.initialize()
        self.rec.log(f"playwright-mcp connected over CDP: {len((await self.session.list_tools()).tools)} tools")

    async def close(self):
        if self.stack:
            try:
                await self.stack.aclose()
            except BaseException as exc:  # a dead connection may fail to close cleanly
                self.rec.log(f"playwright-mcp close: {type(exc).__name__}")
            self.stack = self.session = None

    async def reopen(self):
        await self.close()
        await self.open()

    async def call_tool(self, name, args, read_timeout_seconds=None):
        return await self.session.call_tool(name, args, read_timeout_seconds=read_timeout_seconds)


async def with_playwright_mcp(pw_params, rec, fn):
    pw = PlaywrightMCP(pw_params, rec)
    await pw.open()
    try:
        return await fn(pw)
    finally:
        await pw.close()


class CloudBrowserError(RuntimeError):
    pass


def start_cloud_browser(token: str, profile: str, rec: Recorder, attempts: int = 3) -> None:
    """Start the profile in Gologin Cloud Browser; retry, and log Gologin's reason on failure."""
    last = ""
    for attempt in range(1, attempts + 1):
        try:
            r = requests.get(f"https://{CONNECT}?token={token}&profile={profile}", timeout=90)
            if r.ok:
                rec.log("Cloud Browser started for the profile"
                        + (f" (attempt {attempt})" if attempt > 1 else ""))
                return
            last = f"HTTP {r.status_code} {r.headers.get('X-Error-Reason') or r.text[:200]}"
        except requests.RequestException as exc:
            last = f"{type(exc).__name__}: {config.scrub(str(exc))[:200]}"
        rec.log(f"Cloud Browser start attempt {attempt}/{attempts} failed: {last}")
        if attempt < attempts:
            time.sleep(10)
    raise CloudBrowserError(f"Cloud Browser did not start after {attempts} attempts: {last}")


async def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Gologin profile driven through gologin-mcp + Playwright MCP")
    p.set_defaults(targets="1,2,3,4,5", timeout=180)
    args = p.parse_args()
    env = config.require("GOLOGIN_TOKEN", "GOLOGIN_PROFILE_ID", tool_dir=TOOL_DIR)
    token, profile = env["GOLOGIN_TOKEN"], env["GOLOGIN_PROFILE_ID"]
    wanted = [t.strip() for t in args.targets.split(",") if t.strip()]
    targets = [get_targets()[int(t)] for t in wanted if t in ("1", "2", "3", "4")]
    do_session = "5" in wanted
    rec = Recorder(TOOL, args, {"servers": [GOLOGIN_MCP, PLAYWRIGHT_MCP], "profile_id": profile,
                                "page_driver": "Playwright MCP --cdp-endpoint (Gologin Cloud Browser)",
                                "llm": "none (tool calls replayed deterministically)"},
                   label=args.label, save_raw=not args.no_raw)
    raw_dir = rec.dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    tx = Transcript(rec)

    # The CDP URL goes in a Playwright MCP config file, not on the command line: on Windows
    # npx.cmd runs through cmd, which splits URLs at '&'. The file holds the token, so it lives
    # in the OS temp folder and is deleted at the end.
    cfg = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump({"browser": {"cdpEndpoint": f"wss://{CONNECT}?token={token}&profile={profile}"}}, cfg)
    cfg.close()
    pw_params = StdioServerParameters(command=NPX, args=[
        "-y", PLAYWRIGHT_MCP, "--config", cfg.name, "--output-dir", str(raw_dir)])

    g_params = StdioServerParameters(command=NPX, args=["-y", GOLOGIN_MCP], env={**os.environ, "API_TOKEN": token})
    try:
        async with stdio_client(g_params) as (gr, gw), ClientSession(gr, gw) as g:
            await g.initialize()
            rec.log(f"gologin-mcp connected: {len((await g.list_tools()).tools)} tools")

            # 1. The agent looks up the profile it will use.
            info = gologin_body(await tx.call("gologin", g, "get_profile_id", {"id": profile}))
            if isinstance(info, dict):
                proxy = (info.get("proxy") or {}).get("mode")
                rec.log(f"profile '{info.get('name')}' os={info.get('os')} proxy={proxy} "
                        f"ua={(info.get('navigator') or {}).get('userAgent', '')[:60]}...")

            # 2. Start the profile in Gologin Cloud Browser (connect URL, as in Gologin's docs).
            start_cloud_browser(token, profile, rec)

            # 3. Playwright MCP drives pages inside that profile: targets 1-4, then the session test.
            async def pages(pw):
                if targets:
                    await run_targets_mcp(pw, rec, tx, targets, args)
                return await run_session_mcp(pw, rec, tx, args) if do_session else None

            login_ok = await with_playwright_mcp(pw_params, rec, pages)

            # 4. The agent stops the profile, then reads back the state it saved.
            await tx.call("gologin", g, "delete_profile_id_web", {"id": profile})
            await asyncio.sleep(10)
            cookies = gologin_body(await tx.call("gologin", g, "get_profile_id_cookies", {"id": profile}))
            if isinstance(cookies, list):
                domains = sorted({str(c.get("domain", "")).lstrip(".") for c in cookies if isinstance(c, dict)})
                names = {c.get("name") for c in cookies if isinstance(c, dict)}
                note = (f"{len(cookies)} cookies saved in the profile; domains: {', '.join(domains[:15])}; "
                        f"cf_clearance present: {'cf_clearance' in names}")
            else:
                note = f"cookie read returned: {str(cookies)[:200]}"
            rec.log("Profile state after stop: " + note)
            (rec.dir / "profile_cookies_after_stop.txt").write_text(note + "\n", encoding="utf-8")

            # 5. Target 5 persistence: start the profile again and check the login survived.
            if do_session:
                start_cloud_browser(token, profile, rec)
                still = await with_playwright_mcp(pw_params, rec,
                                                  lambda pw: check_login(pw, rec, tx))
                rec.log(f"T5 after stop + restart via MCP: "
                        f"{'STILL LOGGED IN' if still else 'LOGGED OUT' if still is False else 'check failed'}")
                (rec.dir / "summary_session_reconnect.txt").write_text(
                    f"still_logged_in_after_reconnect={still}\n", encoding="utf-8")
                await tx.call("gologin", g, "delete_profile_id_web", {"id": profile})
                rec.finish_session({"login_ok": login_ok, "cookie_handling": "Gologin profile (browser)",
                                    "still_logged_in_after_reconnect": still,
                                    "note": "MCP only: Playwright MCP for pages, gologin-mcp to stop the profile"})
    finally:
        os.unlink(cfg.name)
    rec.finalize()


async def check_login(pw, rec, tx):
    try:
        await tx.call("playwright", pw, "browser_navigate", {"url": session_urls()["page_tmpl"].format(n=1)})
        return await logged_in(pw, tx)
    except Exception as exc:
        rec.log(f"T5 reconnect check error: {exc}")
        return None


def _root_causes(exc: BaseException) -> list[BaseException]:
    """MCP's task groups wrap errors in ExceptionGroups; dig out the real ones."""
    if isinstance(exc, BaseExceptionGroup):
        out = []
        for e in exc.exceptions:
            out += _root_causes(e)
        return out
    return [exc]


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        raise
    except BaseException as exc:  # print the actual reason, not the task-group wrapper
        for cause in _root_causes(exc):
            print(f"\n[agent_test] FAILED: {type(cause).__name__}: {config.scrub(str(cause))[:500]}")
        sys.exit(1)
