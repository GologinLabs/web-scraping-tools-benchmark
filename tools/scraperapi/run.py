#!/usr/bin/env python3
"""ScraperAPI: targets 1-5.

Targets 1-4 use the standard API endpoint. Target 5 uses ScraperAPI's proxy
mode, because a login needs a cookie jar and a POST, which the GET API does
not give you; the session_number keeps the same exit IP.

Tiers: the article reports the default tier for targets 1-5 and the premium
tier for targets 3 and 4 (--targets 3,4 --tier premium). Each tier costs more
credits per request; the sa-credit-cost header is saved in runs.csv.
"""
import json
import random
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import requests  # noqa: E402
import urllib3  # noqa: E402

from common import cli, config  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import FetchResult, response_text, cost_headers, run_targets  # noqa: E402
from common.session import requests_session_test  # noqa: E402

TOOL = "scraperapi"
API = "https://api.scraperapi.com/"
PROXY_HOST = "proxy-server.scraperapi.com:8001"
# Verify on test day: ScraperAPI "Rendering Instruction Set" (sent as headers).
SPA_INSTRUCTIONS = [{"type": "scroll", "direction": "y", "value": "bottom"}, {"type": "wait", "value": 2}] * 3


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "ScraperAPI against the five benchmark targets")
    p.add_argument("--tier", choices=["none", "premium", "ultra_premium"],
                   default=config.env("SCRAPERAPI_TIER", "none"),
                   help="Proxy tier for targets 3 (Decathlon) and 4 (Bayut)")
    p.add_argument("--country", default=config.env("SCRAPERAPI_COUNTRY", "us"))
    p.add_argument("--no-spa-scroll", action="store_true", help="Do not send scroll instructions on target 2")
    args = p.parse_args()
    key = config.require("SCRAPERAPI_API_KEY", tool_dir=TOOL_DIR)["SCRAPERAPI_API_KEY"]
    targets = cli.parse_targets(args.targets)
    rec = Recorder(TOOL, args, {"endpoint": API, "tier": args.tier, "country_code": args.country},
                   label=args.label or f"tier-{args.tier}", save_raw=not args.no_raw)

    def fetch(target, run_no):
        q = {"api_key": key, "url": target.url, "country_code": args.country}
        headers = {}
        if target.kind in ("spa", "decathlon", "amazon", "walmart", "bayut"):
            q["render"] = "true"
        if target.kind in ("decathlon", "amazon", "walmart", "bayut") and args.tier != "none":
            q[args.tier] = "true"
        if target.kind == "spa" and not args.no_spa_scroll:
            headers = {"x-sapi-render": "true", "x-sapi-instruction_set": json.dumps(SPA_INSTRUCTIONS)}
        r = requests.get(API, params=q, headers=headers, timeout=args.timeout)
        shown = {k: v for k, v in q.items() if k != "api_key"}
        if headers:
            shown["x-sapi-instruction_set"] = SPA_INSTRUCTIONS
        return FetchResult(status=r.status_code, content=response_text(r), ctype="html", params=shown,
                           vendor_cost=cost_headers(r.headers))

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

    if 5 in targets:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        session_number = random.randint(10_000, 99_999)
        user = f"scraperapi.session_number={session_number}.country_code={args.country}"
        proxy = f"http://{user}:{key}@{PROXY_HOST}"
        sess = requests.Session()
        sess.proxies.update({"http": proxy, "https": proxy})
        rec.log(f"T5 proxy mode, session_number={session_number}")
        requests_session_test(rec, sess, args.session_minutes, args.session_interval,
                              timeout=args.timeout, verify=False,
                              note=f"proxy mode, session_number={session_number}")
    rec.finalize()


if __name__ == "__main__":
    main()
