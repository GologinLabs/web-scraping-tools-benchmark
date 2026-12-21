#!/usr/bin/env python3
"""Gologin Web Unlocker: targets 1-5.

Public docs (gologin.com/docs/scraping-api-sdk-and-cli) document one
parameter, url, on GET https://parsing.webunlocker.gologin.com/v1/scrape with
an `apikey` header. Gologin's product page also lists country, rendering and
sticky-session options; once Gologin confirms their parameter names, put
them in GOLOGIN_WU_EXTRA_PARAMS (sent on every request) and
GOLOGIN_WU_SESSION_PARAM (used for target 5). Every response's headers are
saved so you can see how Gologin reports each outcome.

Target 5: the endpoint is GET-only and Gologin states logins are out of
scope, so only the sticky-IP half runs (httpbin through the unlocker).
"""
import random
import sys
from pathlib import Path
from urllib.parse import parse_qsl

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import requests  # noqa: E402

from common import cli, config  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import FetchResult, response_text, cost_headers, run_targets  # noqa: E402
from common.session import ip_only_session_test  # noqa: E402
from common.targets import session_urls  # noqa: E402

TOOL = "gologin-web-unlocker"
API = "https://parsing.webunlocker.gologin.com/v1/scrape"


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Gologin Web Unlocker against the five benchmark targets")
    args = p.parse_args()
    key = config.require("GOLOGIN_WEBUNLOCKER_API_KEY", tool_dir=TOOL_DIR)["GOLOGIN_WEBUNLOCKER_API_KEY"]
    extra = dict(parse_qsl(config.env("GOLOGIN_WU_EXTRA_PARAMS", "") or ""))
    session_param = config.env("GOLOGIN_WU_SESSION_PARAM")
    targets = cli.parse_targets(args.targets)
    rec = Recorder(TOOL, args, {"endpoint": API, "extra_params": extra, "session_param": session_param},
                   label=args.label, save_raw=not args.no_raw)
    headers = {"apikey": key}

    def call(url: str, more: dict | None = None):
        q = {"url": url, **extra, **(more or {})}
        return requests.get(API, params=q, headers=headers, timeout=args.timeout), q

    def fetch(target, run_no):
        r, q = call(target.url)
        return FetchResult(status=r.status_code, content=response_text(r), ctype="html", params=q,
                           vendor_cost=cost_headers(r.headers),
                           extra_raw={"headers.json": dict(r.headers)})

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

    if 5 in targets:
        ip_url = session_urls()["ip"]
        more = {session_param: str(random.randint(100_000, 999_999))} if session_param else {}
        note = f"sticky via {session_param}={more.get(session_param)}" if more else \
            "no session parameter set (GOLOGIN_WU_SESSION_PARAM); measures default IP behaviour"
        rec.log(f"T5 IP-only test: {note}")

        def fetch_ip():
            r, _ = call(ip_url, more)
            return r.status_code, r.text

        ip_only_session_test(rec, fetch_ip, args.session_minutes, args.session_interval, note)
    rec.finalize()


if __name__ == "__main__":
    main()
