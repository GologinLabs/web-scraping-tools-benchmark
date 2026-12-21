#!/usr/bin/env python3
"""ScrapingBee: targets 1-5.

Targets 1-4 use the HTML API. Target 5 also uses the HTML API: ScrapingBee's
proxy mode dropped the login POST body in testing ("please, provide your
username"), while the API forwards POST bodies. Cookies come back in
Spb-Set-Cookie headers and are passed back by hand with the `cookies`
parameter; session_id keeps the same exit IP (ScrapingBee documents about
5 minutes; the test measures it).

Tiers: the article reports the default tier for targets 1-5 and the premium
tier for targets 3 and 4 (--targets 3,4 --tier premium). The Spb-cost header
with the credits charged per request is saved in runs.csv (vendor_cost).
"""
import json
import random
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import requests  # noqa: E402

from common import cli, config  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import FetchResult, response_text, cost_headers, run_targets  # noqa: E402
from common.session import requests_session_test  # noqa: E402

TOOL = "scrapingbee"
API = "https://app.scrapingbee.com/api/v1/"
PROXY_HOST = "proxy.scrapingbee.com:8886"
SPA_SCENARIO = {"instructions": [{"scroll_y": 3000}, {"wait": 1500}] * 3}
TIER_PARAM = {"premium": "premium_proxy"}


class BeeSession:
    """Minimal requests.Session look-alike over ScrapingBee's HTML API, cookies passed by hand."""

    def __init__(self, key: str, extra: dict):
        self.base = {"api_key": key, "render_js": "false", **extra}
        self.jar: dict[str, str] = {}

    def _keep(self, r) -> None:
        for h, v in r.headers.items():
            if h.lower() in ("spb-set-cookie", "set-cookie") and "=" in v:
                name, val = v.split(";", 1)[0].split("=", 1)
                self.jar[name.strip()] = val.strip()

    def _params(self, url: str) -> dict:
        q = {**self.base, "url": url}
        if self.jar:
            q["cookies"] = ";".join(f"{k}={v}" for k, v in self.jar.items())
        return q

    def get(self, url, timeout=None, verify=True, **_):
        r = requests.get(API, params=self._params(url), timeout=timeout)
        self._keep(r)
        return r

    def post(self, url, timeout=None, verify=True, allow_redirects=True, data=None, **_):
        r = requests.post(API, params=self._params(url), data=data, timeout=timeout)
        self._keep(r)
        return r


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "ScrapingBee against the five benchmark targets")
    p.add_argument("--tier", choices=["none", "premium"],
                   default=config.env("SCRAPINGBEE_TIER", "none"),
                   help="Proxy tier for targets 3 (Decathlon) and 4 (Bayut) and the session test")
    p.add_argument("--country", default=config.env("SCRAPINGBEE_COUNTRY", "us"),
                   help="Only applied with the premium tier (ScrapingBee requirement)")
    args = p.parse_args()
    key = config.require("SCRAPINGBEE_API_KEY", tool_dir=TOOL_DIR)["SCRAPINGBEE_API_KEY"]
    targets = cli.parse_targets(args.targets)
    rec = Recorder(TOOL, args, {"endpoint": API, "tier": args.tier, "country_code": args.country},
                   label=args.label or f"tier-{args.tier}", save_raw=not args.no_raw)

    def fetch(target, run_no):
        q = {"api_key": key, "url": target.url,
             "render_js": "false" if target.kind == "static" else "true"}
        if target.kind == "spa":
            q["js_scenario"] = json.dumps(SPA_SCENARIO)
            # ScrapingBee blocks images/CSS by default, which keeps the page too short for the
            # infinite scroll to fire (10 quotes). block_resources=false loads 40; same credit cost.
            q["block_resources"] = "false"
        if target.kind in ("decathlon", "amazon", "walmart", "bayut") and args.tier != "none":
            q[TIER_PARAM[args.tier]] = "true"
            q["country_code"] = args.country
        r = requests.get(API, params=q, timeout=args.timeout)
        return FetchResult(status=r.status_code, content=response_text(r), ctype="html",
                           params={k: v for k, v in q.items() if k != "api_key"},
                           vendor_cost=cost_headers(r.headers))

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

    if 5 in targets:
        session_id = random.randint(1, 10_000_000)
        extra = {"session_id": str(session_id)}
        if args.tier != "none":
            extra.update({TIER_PARAM[args.tier]: "true", "country_code": args.country})
        sess = BeeSession(key, extra)
        rec.log(f"T5 API mode, session_id={session_id}, cookies passed back by hand")
        requests_session_test(rec, sess, args.session_minutes, args.session_interval,
                              timeout=args.timeout,
                              note=f"API mode, session_id={session_id}, cookies by hand, tier={args.tier}")
    rec.finalize()


if __name__ == "__main__":
    main()
