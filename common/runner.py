"""Run loops shared by all tools.

run_targets(): runs targets 1-4, interleaved (run 1 of every target, then
run 2, ...) so all targets are hit in the same time window.

run_session_ticks(): target 5. Calls tick_fn once per interval for N
minutes and records whether the session is still logged in and which exit
IP was used.
"""
from __future__ import annotations

import time
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable

from .classify import classify
from .extract import extract
from .recorder import Recorder, now_utc
from .targets import Target, get_targets

DEFAULT_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


@dataclass
class FetchResult:
    status: int | None
    content: str | None
    ctype: str = "html"                 # html | markdown | text
    data: Any = None                    # structured JSON from AI tools
    vendor_cost: str | None = None      # e.g. credits header returned by the API
    params: dict = field(default_factory=dict)
    extra_raw: dict = field(default_factory=dict)  # {"name.ext": content}


def response_text(r) -> str:
    """Decode a requests.Response; sites that omit the charset are not Latin-1 by default."""
    if "charset" not in r.headers.get("Content-Type", "").lower():
        r.encoding = r.apparent_encoding or "utf-8"
    return r.text


def cost_headers(headers) -> str | None:
    """Collect any vendor header that reports credits or cost for this request."""
    if not headers:
        return None
    found = {k: v for k, v in headers.items()
             if any(w in k.lower() for w in ("cost", "credit", "billed", "charge"))}
    return "; ".join(f"{k}={v}" for k, v in found.items()) or None


def run_targets(rec: Recorder, fetch: Callable[[Target, int], FetchResult], target_ids: list[int],
                runs: int, delay: float, js_capable: bool = True) -> None:
    targets = get_targets()
    ids = [t for t in target_ids if t != 5]
    for run_no in range(1, runs + 1):
        for tid in ids:
            target = targets[tid]
            started = now_utc()
            t0 = time.perf_counter()
            result: FetchResult | None = None
            error = None
            try:
                result = fetch(target, run_no)
            except Exception as exc:  # network errors, timeouts, vendor 5xx raised by SDKs
                error = f"{type(exc).__name__}: {exc}"
                rec.log(f"T{tid} run {run_no} raised {error}")
                if "--debug" in __import__("sys").argv:
                    traceback.print_exc()
            elapsed = time.perf_counter() - t0
            finished = now_utc()

            status = result.status if result else None
            content = result.content if result else None
            ext = None
            if result and (content or result.data is not None):
                ext = extract(target.kind, content, result.ctype, result.data)
            outcome, reason = classify(ext, status, content, js_capable=js_capable, error=error)

            raw_file = ""
            if result:
                suffix = {"html": "html", "markdown": "md", "text": "txt"}.get(result.ctype, "txt")
                raw_file = rec.save_raw(f"t{tid}_run{run_no}", content, suffix)
                if result.data is not None:
                    rec.save_raw(f"t{tid}_run{run_no}_data", result.data, "json")
                for name, extra in result.extra_raw.items():
                    stem, _, ext_name = name.rpartition(".")
                    rec.save_raw(f"t{tid}_run{run_no}_{stem}", extra, ext_name or "txt")

            rec.record_target(target=target, run_no=run_no, started=started, finished=finished,
                              elapsed=elapsed, status=status, outcome=outcome, reason=reason,
                              extraction=ext, raw_file=raw_file,
                              params=result.params if result else {},
                              vendor_cost=result.vendor_cost if result else None)
            time.sleep(delay)


LOCAL_DNS_ERRORS = ("NameResolutionError", "ERR_NAME_NOT_RESOLVED", "Failed to resolve",
                    "getaddrinfo failed", "Temporary failure in name resolution")


def run_session_ticks(rec: Recorder, tick_fn: Callable[[int], dict], minutes: int, interval: int,
                      extra_summary: dict | None = None, stateless: bool = False) -> dict:
    """tick_fn(tick) -> {"logged_in": bool|None, "ip": str|None, "status": int|None, "note": str}"""
    ticks = int(minutes * 60 // interval) + 1
    start = time.perf_counter()
    for tick in range(ticks):
        scheduled = start + tick * interval
        wait = scheduled - time.perf_counter()
        if wait > 0:
            time.sleep(wait)
        at = now_utc()
        t0 = time.perf_counter()
        try:
            try:
                res = tick_fn(tick) or {}
            except Exception as first:
                # A DNS failure on the tester's own connection says nothing about the tool:
                # wait 5 s and retry the check once, and say so in the note.
                if not any(m in str(first) for m in LOCAL_DNS_ERRORS):
                    raise
                time.sleep(5)
                res = tick_fn(tick) or {}
                res["note"] = (res.get("note", "") + " (retried once after a local DNS error)").strip()
        except Exception as exc:
            # A failed check is "logged out" only for tools that can hold a login at all.
            res = {"logged_in": None if stateless else False, "ip": None, "status": None,
                   "note": f"{type(exc).__name__}: {str(exc)[:200]}"}
        rec.record_session_tick(tick=tick, minute=(time.perf_counter() - start) / 60, at=at,
                                elapsed=time.perf_counter() - t0, logged_in=res.get("logged_in"),
                                ip=res.get("ip"), status=res.get("status"), note=res.get("note", ""))
    return rec.finish_session(extra_summary)


def parse_ip(text: str | None) -> str | None:
    """Pull the IP out of an httpbin /ip response (JSON, HTML-wrapped JSON or Markdown)."""
    import json
    import re
    if not text:
        return None
    m = re.search(r'"origin"\s*:\s*"([^"]+)"', text)
    if m:
        return m.group(1).split(",")[0].strip()
    try:
        return json.loads(text)["origin"].split(",")[0].strip()
    except Exception:
        pass
    m = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", text)
    return m.group(1) if m else None
