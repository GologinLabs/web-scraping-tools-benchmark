#!/usr/bin/env python3
"""Calibration: check that Decathlon UK (target 3) and Bayut (target 4) run bot checks before testing.

Sends N plain `requests` calls and N headless Playwright runs (default
settings, no proxy) to targets 3 and 4. A target is KEPT if most attempts
got a challenge page. The article's "How I ran the tests" section reports
this baseline.

If Bayut does not show its check from your network, use a page you host
behind Cloudflare with a Managed Challenge rule: point TARGET_BAYUT_URL at
it and rerun.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import requests  # noqa: E402

from common import config  # noqa: E402
from common.classify import classify  # noqa: E402
from common.cli import base_parser  # noqa: E402
from common.extract import extract  # noqa: E402
from common.recorder import Recorder, iso, now_utc  # noqa: E402
from common.runner import DEFAULT_HEADERS  # noqa: E402
from common.targets import get_targets  # noqa: E402

TOOL = "calibration"


def attempt(rec, target, i, method, fetch):
    started = now_utc()
    t0 = time.perf_counter()
    status = content = error = None
    try:
        status, content = fetch(target)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    elapsed = time.perf_counter() - t0
    ext = extract(target.kind, content, "html") if content else None
    outcome, reason = classify(ext, status, content, error=error)
    raw = rec.save_raw(f"{method}_t{target.id}_{i}", content, "html") if content else ""
    rec.record_target(target=target, run_no=i, started=started, finished=now_utc(), elapsed=elapsed,
                      status=status, outcome=outcome, reason=reason, extraction=ext, raw_file=raw,
                      params={"method": method})
    return outcome


def main() -> None:
    config.load_env(ROOT / "calibration")
    p = base_parser("calibrate", "Calibrate target 3 (e-commerce) and Bayut (4) with plain requests and vanilla Playwright")
    p.set_defaults(targets="3,4", runs=20)
    p.add_argument("--skip-playwright", action="store_true", help="Only run plain requests")
    args = p.parse_args()
    targets = [get_targets()[int(t)] for t in args.targets.split(",") if t.strip() in ("3", "4")]
    tallies = {t.id: {"requests": {}, "playwright": {}} for t in targets}

    rec = Recorder(TOOL, args, {"methods": ["requests", "playwright"], "attempts_per_method": args.runs},
                   label=args.label, save_raw=not args.no_raw)

    def fetch_requests(t):
        r = requests.get(t.url, headers=DEFAULT_HEADERS, timeout=args.timeout)
        return r.status_code, r.text

    rec.log(f"Plain requests: {args.runs} attempts per target")
    for i in range(1, args.runs + 1):
        for t in targets:
            o = attempt(rec, t, i, "requests", fetch_requests)
            tallies[t.id]["requests"][o] = tallies[t.id]["requests"].get(o, 0) + 1
            time.sleep(args.delay)

    if not args.skip_playwright:
        from playwright.sync_api import sync_playwright
        rec.log(f"Vanilla headless Playwright: {args.runs} attempts per target")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)

            def fetch_pw(t):
                ctx = browser.new_context()  # default Playwright context, no UA change
                page = ctx.new_page()
                try:
                    resp = page.goto(t.url, wait_until="domcontentloaded", timeout=int(args.timeout * 1000))
                    page.wait_for_timeout(4000)
                    return (resp.status if resp else None), page.content()
                finally:
                    ctx.close()

            for i in range(1, args.runs + 1):
                for t in targets:
                    o = attempt(rec, t, i, "playwright", fetch_pw)
                    tallies[t.id]["playwright"][o] = tallies[t.id]["playwright"].get(o, 0) + 1
                    time.sleep(args.delay)
            browser.close()

    lines = [f"# Calibration baseline ({iso(rec.started)})", "",
             "| Target | Method | Attempts | Pass | Partial | Blocked | Error | Verdict |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    verdicts = {}
    for t in targets:
        total = hostile = 0
        for method, counts in tallies[t.id].items():
            n = sum(counts.values())
            if not n:
                continue
            # A target counts as protected by blocks only: partials (e.g. a geo-hidden price)
            # got through, and network errors say nothing about the site.
            total += n - counts.get("error", 0)
            hostile += counts.get("blocked", 0)
            lines.append(f"| {t.id}. {t.name} | {method} | {n} | {counts.get('pass', 0)} | "
                         f"{counts.get('partial', 0)} | {counts.get('blocked', 0)} | {counts.get('error', 0)} | |")
        keep = total > 0 and hostile / total > 0.5
        verdicts[t.id] = keep
        lines.append(f"| {t.id}. {t.name} | all | {total} | | | | | "
                     f"**{'KEEP' if keep else 'NOT PROTECTED: use fallback'}** ({hostile}/{total} blocked, network errors excluded) |")
    (rec.dir / "calibration.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rec.log("CALIBRATION\n" + "\n".join(lines))
    rec.finalize()


if __name__ == "__main__":
    main()
