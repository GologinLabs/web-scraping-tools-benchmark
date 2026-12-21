#!/usr/bin/env python3
"""Firecrawl: targets 1-5.

Uses the v2 /scrape endpoint. In the default "json" mode each target is
sent with the fixed prompt and schema from common/ai_prompts.py, and the
page HTML is requested too, so the results show both whether the AI
extraction was right and whether the page itself came back.

Target 2 adds scroll actions. Target 5: Firecrawl is stateless (one call,
one page), so only the sticky-IP half runs, and no session parameter exists.
"""
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import requests  # noqa: E402

from common import cli, config  # noqa: E402
from common.ai_prompts import PROMPTS, SCHEMAS  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import FetchResult, run_targets  # noqa: E402
from common.session import ip_only_session_test  # noqa: E402
from common.targets import session_urls  # noqa: E402

TOOL = "firecrawl"
API = "https://api.firecrawl.dev/v2/scrape"
SPA_ACTIONS = [{"type": "scroll", "direction": "down"}, {"type": "wait", "milliseconds": 1500}] * 4


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Firecrawl against the five benchmark targets")
    p.set_defaults(timeout=180)
    p.add_argument("--mode", choices=["json", "html"], default="json",
                   help="json = AI extraction with the fixed prompt + HTML; html = HTML only (cheaper)")
    p.add_argument("--proxy", default=config.env("FIRECRAWL_PROXY", "auto"),
                   help="Firecrawl proxy option (the article's runs used auto)")
    p.add_argument("--country", default=config.env("FIRECRAWL_COUNTRY", "US"))
    args = p.parse_args()
    key = config.require("FIRECRAWL_API_KEY", tool_dir=TOOL_DIR)["FIRECRAWL_API_KEY"]
    targets = cli.parse_targets(args.targets)
    rec = Recorder(TOOL, args, {"endpoint": API, "mode": args.mode, "proxy": args.proxy,
                                "country": args.country}, label=args.label or args.mode,
                   save_raw=not args.no_raw)
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    def scrape(url: str, formats: list, actions: list | None = None) -> tuple[int, dict, dict]:
        body = {"url": url, "formats": formats, "onlyMainContent": False, "proxy": args.proxy,
                "location": {"country": args.country}, "timeout": int(args.timeout * 1000) - 5000}
        if actions:
            body["actions"] = actions
        r = requests.post(API, json=body, headers=headers, timeout=args.timeout)
        try:
            j = r.json()
        except ValueError:
            j = {"raw": r.text}
        return r.status_code, j, body

    def fetch(target, run_no):
        formats = ["html"]
        if args.mode == "json":
            formats.append({"type": "json", "prompt": PROMPTS[target.kind], "schema": SCHEMAS[target.kind]})
        api_status, j, body = scrape(target.url, formats, SPA_ACTIONS if target.kind == "spa" else None)
        data = j.get("data") or {}
        meta = data.get("metadata") or {}
        status = meta.get("statusCode") or api_status
        credits = meta.get("creditsUsed") or j.get("creditsUsed")
        content = data.get("html") or (j.get("error") if not j.get("success", True) else None)
        return FetchResult(status=status, content=content, ctype="html",
                           data=data.get("json") if args.mode == "json" else None,
                           vendor_cost=f"creditsUsed={credits}" if credits is not None else None,
                           params={k: v for k, v in body.items() if k != "formats"} |
                                  {"formats": ["html", "json"] if args.mode == "json" else ["html"]},
                           extra_raw={"response.json": j})

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

    if 5 in targets:
        ip_url = session_urls()["ip"]

        def fetch_ip():
            status, j, _ = scrape(ip_url, ["markdown"])
            data = j.get("data") or {}
            return (data.get("metadata") or {}).get("statusCode", status), data.get("markdown") or str(j)

        ip_only_session_test(rec, fetch_ip, args.session_minutes, args.session_interval,
                             "stateless API: no login, no session parameter")
    rec.finalize()


if __name__ == "__main__":
    main()
