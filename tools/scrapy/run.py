#!/usr/bin/env python3
"""Scrapy: targets 1-5 in one spider.

Plain Scrapy (no scrapy-playwright), so target 2 is recorded as
"unsupported". Retries are off so each run is one real attempt, and robots.txt is obeyed.
Requests run one at a time, in the same interleaved order as other tools.
"""
import asyncio
import sys
import time
from datetime import timedelta
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import scrapy  # noqa: E402
from scrapy.crawler import CrawlerProcess  # noqa: E402
from scrapy.http import FormRequest  # noqa: E402

from common import cli, config  # noqa: E402
from common.classify import classify  # noqa: E402
from common.extract import extract  # noqa: E402
from common.recorder import Recorder, now_utc  # noqa: E402
from common.runner import DEFAULT_HEADERS, parse_ip  # noqa: E402
from common.session import is_logged_in  # noqa: E402
from common.targets import SESSION_PASSWORD, SESSION_USERNAME, get_targets, session_urls  # noqa: E402

TOOL = "scrapy"


class BenchmarkSpider(scrapy.Spider):
    name = "benchmark"

    def __init__(self, rec, args, target_ids, proxy, params, **kw):
        super().__init__(**kw)
        self.rec, self.args, self.target_ids = rec, args, target_ids
        self.proxy, self.params = proxy, params
        self.urls = session_urls()
        self.session_start = None
        self.tick = 0
        self.ticks_total = int(args.session_minutes * 60 // args.session_interval) + 1

    def _meta(self, **extra):
        meta = dict(extra)
        if self.proxy:
            meta["proxy"] = self.proxy
        return meta

    async def start(self):  # Scrapy >= 2.13
        for req in self.start_requests():
            yield req

    def start_requests(self):
        targets = get_targets()
        priority = 10_000
        for run_no in range(1, self.args.runs + 1):
            for tid in [t for t in self.target_ids if t != 5]:
                t = targets[tid]
                yield scrapy.Request(t.url, callback=self.parse_target, errback=self.on_error,
                                     dont_filter=True, priority=priority,
                                     meta=self._meta(target=t, run_no=run_no, cookiejar=f"t{tid}r{run_no}"))
                priority -= 1
        if 5 in self.target_ids:
            yield scrapy.Request(self.urls["login"], callback=self.do_login, dont_filter=True,
                                 priority=-10_000, meta=self._meta(cookiejar="session"))

    # ------------------------------------------------------------ targets 1-4
    def _record(self, target, run_no, status, body, error=None, latency=0.0):
        finished = now_utc()
        started = finished - timedelta(seconds=latency)
        ext = extract(target.kind, body, "html") if body else None
        outcome, reason = classify(ext, status, body, js_capable=False, error=error)
        raw = self.rec.save_raw(f"t{target.id}_run{run_no}", body, "html") if body else ""
        self.rec.record_target(target=target, run_no=run_no, started=started, finished=finished,
                               elapsed=latency, status=status, outcome=outcome, reason=reason,
                               extraction=ext, raw_file=raw, params=self.params)

    def parse_target(self, response):
        self._record(response.meta["target"], response.meta["run_no"], response.status,
                     response.text, latency=response.meta.get("download_latency", 0.0))

    def on_error(self, failure):
        req = failure.request
        self._record(req.meta["target"], req.meta["run_no"], None, None,
                     error=f"{failure.type.__name__}: {failure.value}",
                     latency=req.meta.get("download_latency", 0.0))

    # ------------------------------------------------------------ target 5
    def do_login(self, response):
        token = response.css('input[name="csrf_token"]::attr(value)').get(default="")
        yield FormRequest(self.urls["login"], callback=self.after_login, dont_filter=True,
                          formdata={"csrf_token": token, "username": SESSION_USERNAME,
                                    "password": SESSION_PASSWORD},
                          meta=self._meta(cookiejar="session"))

    def after_login(self, response):
        ok = is_logged_in(response.text)
        self.rec.log(f"T5 login: {'OK' if ok else 'FAILED'}")
        self.login_ok = ok
        self.session_start = time.perf_counter()
        yield self._page_request()

    def _page_request(self):
        n = (self.tick % 10) + 1
        return scrapy.Request(self.urls["page_tmpl"].format(n=n), callback=self.check_page,
                              dont_filter=True, meta=self._meta(cookiejar="session", page=n,
                                                                tick_t0=time.perf_counter()))

    def check_page(self, response):
        logged = is_logged_in(response.text)
        yield scrapy.Request(self.urls["ip"], callback=self.check_ip, dont_filter=True,
                             meta=self._meta(cookiejar="session", logged=logged, status=response.status,
                                             page=response.meta["page"], tick_t0=response.meta["tick_t0"]))

    async def check_ip(self, response):
        m = response.meta
        self.rec.record_session_tick(
            tick=self.tick, minute=(time.perf_counter() - self.session_start) / 60, at=now_utc(),
            elapsed=time.perf_counter() - m["tick_t0"], logged_in=m["logged"],
            ip=parse_ip(response.text), status=m["status"], note=f"page {m['page']}")
        self.tick += 1
        if self.tick < self.ticks_total:
            next_at = self.session_start + self.tick * self.args.session_interval
            await asyncio.sleep(max(0.0, next_at - time.perf_counter()))
            yield self._page_request()
        else:
            self.rec.finish_session({"login_ok": getattr(self, "login_ok", None),
                                     "cookie_handling": "Scrapy cookies middleware"})


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Plain Scrapy against the five benchmark targets")
    args = p.parse_args()
    target_ids = cli.parse_targets(args.targets)

    proxy = None  # requests use your own IP

    params = {"library": f"scrapy {scrapy.__version__}", "retries": "off", "robots_txt": "obeyed",
              "concurrency": 1, "user_agent": DEFAULT_HEADERS["User-Agent"],
              "proxy": "none (own IP)"}
    label = args.label or "raw"
    rec = Recorder(TOOL, args, params, label=label, save_raw=not args.no_raw)

    process = CrawlerProcess(settings={
        "TWISTED_REACTOR": "twisted.internet.asyncioreactor.AsyncioSelectorReactor",
        "ROBOTSTXT_OBEY": True,  # check each site's robots.txt first
        "CONCURRENT_REQUESTS": 1,
        "DOWNLOAD_DELAY": args.delay,
        "DOWNLOAD_TIMEOUT": args.timeout,
        "RETRY_ENABLED": False,
        "HTTPERROR_ALLOW_ALL": True,
        "COOKIES_ENABLED": True,
        "USER_AGENT": DEFAULT_HEADERS["User-Agent"],
        "DEFAULT_REQUEST_HEADERS": {k: v for k, v in DEFAULT_HEADERS.items() if k != "User-Agent"},
        "LOG_LEVEL": "WARNING",
        "TELNETCONSOLE_ENABLED": False,
    })
    process.crawl(BenchmarkSpider, rec=rec, args=args, target_ids=target_ids, proxy=proxy, params=params)
    process.start()
    rec.finalize()


if __name__ == "__main__":
    main()
