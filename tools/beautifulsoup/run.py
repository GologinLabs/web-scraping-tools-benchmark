#!/usr/bin/env python3
"""Beautiful Soup (with requests): targets 1-5.

Beautiful Soup is a parser, not a fetcher: requests downloads the page and
Beautiful Soup reads it (the shared extractors in common/extract.py use it).
No JavaScript runs, so target 2 is recorded as "unsupported".
"""
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import bs4  # noqa: E402
import requests  # noqa: E402

from common import cli, config  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import DEFAULT_HEADERS, FetchResult, response_text, run_targets  # noqa: E402
from common.session import requests_session_test  # noqa: E402

TOOL = "beautifulsoup"


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "requests + Beautiful Soup against the five benchmark targets")
    p.add_argument("--library-ua", action="store_true",
                   help="Send requests' default User-Agent instead of a Chrome one")
    args = p.parse_args()
    targets = cli.parse_targets(args.targets)

    headers = {} if args.library_ua else dict(DEFAULT_HEADERS)
    params = {"library": f"requests {requests.__version__} + beautifulsoup4 {bs4.__version__}",
              "user_agent": headers.get("User-Agent", "python-requests default"),
              "proxy": "none (own IP)"}
    label = args.label or "raw"
    rec = Recorder(TOOL, args, params, label=label, save_raw=not args.no_raw)

    def fetch(target, run_no):
        r = requests.get(target.url, headers=headers, timeout=args.timeout)
        return FetchResult(status=r.status_code, content=response_text(r), ctype="html", params=params)

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=False)

    if 5 in targets:
        sess = requests.Session()
        sess.headers.update(headers)
        requests_session_test(rec, sess, args.session_minutes, args.session_interval, args.timeout,
                              note="requests.Session keeps cookies; requests use your own IP")
    rec.finalize()


if __name__ == "__main__":
    main()
