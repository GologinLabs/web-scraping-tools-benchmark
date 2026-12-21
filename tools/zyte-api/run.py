#!/usr/bin/env python3
"""Zyte API: targets 1-5.

Target 1 uses an HTTP response (httpResponseBody, the cheaper rate);
targets 2-4 use a browser response (browserHtml, the browser rate), with a
scrollBottom action on target 2.

Target 5 stays in API mode: a client-managed session id asks Zyte to reuse
the same session, and cookies travel through requestCookies/responseCookies,
with the login sent as a POST (followRedirect=false, so the login cookie on the 302 is kept;
the redirect is then followed with a GET). Field names were taken from Zyte's API
reference; confirm them on test day if Zyte returns a 400.
"""
import base64
import sys
import uuid
from pathlib import Path
from urllib.parse import urlencode, urljoin

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import requests  # noqa: E402

from common import cli, config  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import FetchResult, cost_headers, run_targets  # noqa: E402
from common.session import requests_session_test  # noqa: E402

TOOL = "zyte-api"
API = "https://api.zyte.com/v1/extract"


class ZyteResponse:
    def __init__(self, status_code: int, text: str):
        self.status_code, self.text = status_code, text


class ZyteSession:
    """Minimal requests.Session look-alike that routes through Zyte API mode."""

    def __init__(self, key: str, geolocation: str, timeout: float):
        self.key, self.geo, self.timeout = key, geolocation, timeout
        self.session_id = str(uuid.uuid4())
        self.cookies: dict[str, dict] = {}

    def _call(self, url: str, method: str = "GET", data: dict | None = None) -> ZyteResponse:
        body = {"url": url, "httpResponseBody": True, "geolocation": self.geo,
                "responseCookies": True, "session": {"id": self.session_id}}
        if self.cookies:
            body["requestCookies"] = list(self.cookies.values())
        if method == "POST":
            # Zyte follows redirects itself, and cookies set on the redirect response (a login's
            # 302) are then missing from responseCookies. Stop at the redirect, keep its cookies,
            # and follow Location ourselves with a GET.
            body["followRedirect"] = False
            body["httpResponseHeaders"] = True
            body["httpRequestMethod"] = "POST"
            body["httpRequestText"] = urlencode(data or {})
            body["customHttpRequestHeaders"] = [
                {"name": "Content-Type", "value": "application/x-www-form-urlencoded"}]
        r = requests.post(API, auth=(self.key, ""), json=body, timeout=self.timeout)
        if r.status_code != 200:
            return ZyteResponse(r.status_code, r.text)
        j = r.json()
        for c in j.get("responseCookies") or []:
            self.cookies[c["name"]] = {k: c[k] for k in ("name", "value", "domain") if k in c}
        status = j.get("statusCode", 200)
        if method == "POST" and 300 <= status < 400:
            loc = next((h["value"] for h in j.get("httpResponseHeaders") or []
                        if h.get("name", "").lower() == "location"), None)
            if loc:
                return self._call(urljoin(url, loc))
        text = base64.b64decode(j.get("httpResponseBody", "")).decode("utf-8", "replace")
        return ZyteResponse(status, text)

    def get(self, url, timeout=None, verify=True, **_):
        return self._call(url)

    def post(self, url, timeout=None, verify=True, allow_redirects=True, data=None, **_):
        return self._call(url, "POST", data)


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Zyte API against the five benchmark targets")
    p.add_argument("--geolocation", default=config.env("ZYTE_GEOLOCATION", "US"))
    p.add_argument("--http-only", action="store_true",
                   help="Use httpResponseBody (no browser) on every target, to show the cheaper rate")
    args = p.parse_args()
    key = config.require("ZYTE_API_KEY", tool_dir=TOOL_DIR)["ZYTE_API_KEY"]
    targets = cli.parse_targets(args.targets)
    rec = Recorder(TOOL, args, {"endpoint": API, "geolocation": args.geolocation,
                                "mode": "http-only" if args.http_only else "http for T1, browser for T2-T4"},
                   label=args.label or ("http-only" if args.http_only else ""), save_raw=not args.no_raw)

    def fetch(target, run_no):
        body = {"url": target.url, "geolocation": args.geolocation}
        use_browser = target.kind != "static" and not args.http_only
        if use_browser:
            body["browserHtml"] = True
            if target.kind == "spa":
                body["actions"] = [{"action": "scrollBottom"}]
        else:
            body["httpResponseBody"] = True
        r = requests.post(API, auth=(key, ""), json=body, timeout=args.timeout)
        if r.status_code != 200:
            return FetchResult(status=r.status_code, content=r.text, ctype="text", params=body,
                               vendor_cost=cost_headers(r.headers))
        j = r.json()
        html = j.get("browserHtml") if use_browser else \
            base64.b64decode(j.get("httpResponseBody", "")).decode("utf-8", "replace")
        return FetchResult(status=j.get("statusCode", r.status_code), content=html, ctype="html",
                           params=body, vendor_cost=cost_headers(r.headers))

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=not args.http_only)

    if 5 in targets:
        zs = ZyteSession(key, args.geolocation, args.timeout)
        rec.log(f"T5 API mode, session.id={zs.session_id}")
        requests_session_test(rec, zs, args.session_minutes, args.session_interval, timeout=args.timeout,
                              note=f"API mode, client-managed session {zs.session_id}, cookies via requestCookies")
    rec.finalize()


if __name__ == "__main__":
    main()
