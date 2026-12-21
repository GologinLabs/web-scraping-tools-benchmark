#!/usr/bin/env python3
"""Bright Data Web Unlocker: targets 1-5.

Targets 1-4 use the Direct API (POST https://api.brightdata.com/request).
No render flag is sent (Bright Data's optional rendering parameter was not
used), and there is no scroll option: target 2 shows what the default returns.

Target 5 uses the zone's native proxy access (needs the customer ID and zone
password from the zone's Overview tab) with a -session-<id> suffix to ask
for the same exit IP. Without those two values, target 5 is skipped.
"""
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

TOOL = "brightdata-web-unlocker"
API = "https://api.brightdata.com/request"
PROXY_HOST = "brd.superproxy.io:33335"


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Bright Data Web Unlocker against the five benchmark targets")
    p.add_argument("--country", default=config.env("BRIGHTDATA_COUNTRY", "us"))
    args = p.parse_args()
    creds = config.require("BRIGHTDATA_API_KEY", "BRIGHTDATA_ZONE", tool_dir=TOOL_DIR)
    targets = cli.parse_targets(args.targets)
    rec = Recorder(TOOL, args, {"endpoint": API, "zone": creds["BRIGHTDATA_ZONE"], "country": args.country,
                                "format": "raw"}, label=args.label, save_raw=not args.no_raw)
    headers = {"Authorization": f"Bearer {creds['BRIGHTDATA_API_KEY']}", "Content-Type": "application/json"}

    def fetch(target, run_no):
        body = {"zone": creds["BRIGHTDATA_ZONE"], "url": target.url, "format": "raw", "country": args.country}
        r = requests.post(API, json=body, headers=headers, timeout=args.timeout)
        status = r.status_code
        # Bright Data reports the target's own status in x-brd-* headers when available
        for h in ("x-brd-status-code", "x-response-code"):
            if h in r.headers and r.headers[h].isdigit():
                status = int(r.headers[h])
        return FetchResult(status=status, content=response_text(r), ctype="html",
                           params={k: v for k, v in body.items()},
                           vendor_cost=cost_headers(r.headers))

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

    if 5 in targets:
        cid, zpw = config.env("BRIGHTDATA_CUSTOMER_ID"), config.env("BRIGHTDATA_ZONE_PASSWORD")
        if not cid or not zpw or cid.startswith("your_") or zpw.startswith("your_"):
            rec.log("T5 skipped: set BRIGHTDATA_CUSTOMER_ID and BRIGHTDATA_ZONE_PASSWORD for proxy-mode sessions")
        else:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            sid = random.randint(100_000, 999_999)
            user = f"brd-customer-{cid}-zone-{creds['BRIGHTDATA_ZONE']}-country-{args.country}-session-{sid}"
            proxy = f"http://{user}:{zpw}@{PROXY_HOST}"
            sess = requests.Session()
            sess.proxies.update({"http": proxy, "https": proxy})
            rec.log(f"T5 native proxy access, session={sid}")
            requests_session_test(rec, sess, args.session_minutes, args.session_interval,
                                  timeout=args.timeout, verify=False,
                                  note=f"native proxy access, -session-{sid}")
    rec.finalize()


if __name__ == "__main__":
    main()
