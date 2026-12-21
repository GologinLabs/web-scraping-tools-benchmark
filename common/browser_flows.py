"""Playwright (sync API) flows shared by every browser-based tool.

Used by: tools/playwright (local Chromium), tools/browserbase (remote),
tools/gologin-cloud-browser (remote Gologin profile). Same steps for all
three, so differences in results come from the browser, not the script.
"""
from __future__ import annotations

from .recorder import Recorder
from .runner import FetchResult, parse_ip, run_session_ticks
from .session import is_logged_in
from .targets import SESSION_PASSWORD, SESSION_USERNAME, Target, session_urls

SPA_MAX_SCROLLS = 8
SETTLE_MS = {"static": 0, "spa": 1500, "decathlon": 4000, "amazon": 4000, "walmart": 4000, "bayut": 4000}


def browser_fetch(page, target: Target, timeout_s: float, rec: Recorder, run_no: int) -> FetchResult:
    resp = page.goto(target.url, wait_until="domcontentloaded", timeout=int(timeout_s * 1000))
    status = resp.status if resp else None
    if target.kind == "spa":
        page.wait_for_timeout(SETTLE_MS["spa"])
        for _ in range(SPA_MAX_SCROLLS):
            if page.locator("div.quote").count() >= 30:
                break
            page.mouse.wheel(0, 5000)
            page.wait_for_timeout(1200)
    else:
        page.wait_for_timeout(SETTLE_MS.get(target.kind, 0))
    try:
        page.screenshot(path=str(rec.shot_path(f"t{target.id}_run{run_no}")), full_page=False)
    except Exception as exc:
        rec.log(f"screenshot failed: {exc}")
    return FetchResult(status=status, content=page.content(), ctype="html",
                       params={"wait_until": "domcontentloaded",
                               "settle_ms": SETTLE_MS.get(target.kind, 0),
                               "spa_scrolls_max": SPA_MAX_SCROLLS if target.kind == "spa" else 0})


def browser_login(page, timeout_s: float) -> bool:
    urls = session_urls()
    page.goto(urls["login"], wait_until="domcontentloaded", timeout=int(timeout_s * 1000))
    page.fill("#username", SESSION_USERNAME)
    page.fill("#password", SESSION_PASSWORD)
    page.click("input[type=submit]")
    page.wait_for_load_state("domcontentloaded")
    return is_logged_in(page.content())


def browser_session_test(page, rec: Recorder, minutes: int, interval: int, timeout_s: float,
                         note: str = "", extra: dict | None = None) -> dict:
    urls = session_urls()
    ok = browser_login(page, timeout_s)
    rec.log(f"T5 login: {'OK' if ok else 'FAILED'}")

    def tick(i: int) -> dict:
        n = (i % 10) + 1
        resp = page.goto(urls["page_tmpl"].format(n=n), wait_until="domcontentloaded",
                         timeout=int(timeout_s * 1000))
        logged = is_logged_in(page.content())
        page.goto(urls["ip"], wait_until="domcontentloaded", timeout=int(timeout_s * 1000))
        ip = parse_ip(page.inner_text("body"))
        return {"logged_in": logged, "ip": ip, "status": resp.status if resp else None,
                "note": f"page {n}"}

    summary_extra = {"login_ok": ok, "cookie_handling": "browser context", "note": note}
    summary_extra.update(extra or {})
    return run_session_ticks(rec, tick, minutes, interval, summary_extra)
