"""The five fixed benchmark targets.

Every tool runs against exactly these URLs. URLs can be overridden in .env
(for example if the Bayut listing expires), and the override is written to
each run's meta.json so every result states exactly what was tested.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    id: int
    kind: str          # static | spa | decathlon | amazon | walmart | bayut | session
    name: str
    url: str
    pass_rule: str


def _url(env_name: str, default: str) -> str:
    return (os.getenv(env_name) or default).strip()


def _target3() -> Target:
    kind = (os.getenv("TARGET_3_KIND") or "decathlon").strip().lower()
    if kind == "decathlon":
        return Target(3, "decathlon", "Decathlon UK: MT500 down jacket",
                      _url("TARGET_DECATHLON_URL", "https://www.decathlon.co.uk/p/mens-mountain-and-trekking-"
                           "padded-and-hooded-jacket-mt500-10degc/331150/c98c98m8619766"),
                      "title, current price, star rating, review count")
    if kind == "walmart":
        return Target(3, "walmart", "Walmart: Apple AirPods 4",
                      _url("TARGET_WALMART_URL", "https://www.walmart.com/ip/11381374703"),
                      "title, current price, star rating, review count, pre-owned price")
    return Target(3, "amazon", "Amazon: Apple AirPods 4",
                  _url("TARGET_AMAZON_URL", "https://www.amazon.com/dp/B0DGHMNQ5Z"),
                  "title, current price, star rating, rating count")


def get_targets() -> dict[int, Target]:
    return {
        1: Target(1, "static", "Books to Scrape (static)",
                  _url("TARGET_STATIC_URL", "https://books.toscrape.com/catalogue/page-1.html"),
                  "20 titles and 20 prices"),
        2: Target(2, "spa", "Quotes scroll (SPA)",
                  _url("TARGET_SPA_URL", "https://quotes.toscrape.com/scroll"),
                  "30+ quotes (three XHR loads)"),
        # Target 3 was Walmart until calibration on 2026-11-06 showed plain requests passing 20/20;
        # Amazon was tried next (3/10 blocked). TARGET_3_KIND in .env: decathlon (default) | amazon | walmart.
        3: _target3(),
        4: Target(4, "bayut", "Bayut: Marina Gate 2 listing",
                  _url("TARGET_BAYUT_URL", "https://www.bayut.com/property/details-12407213.html"),
                  "title, price (AED and period), bedrooms, bathrooms, area"),
        5: Target(5, "session", "Quotes login (session, 10 min)",
                  _url("TARGET_LOGIN_URL", "https://quotes.toscrape.com/login"),
                  "every page shows Logout for 10 min; record minute the IP changes"),
    }


def session_urls() -> dict[str, str]:
    login = _url("TARGET_LOGIN_URL", "https://quotes.toscrape.com/login")
    base = login.rsplit("/login", 1)[0]
    return {
        "login": login,
        "page_tmpl": _url("TARGET_PAGE_TMPL", base + "/page/{n}/"),
        "ip": _url("IP_ECHO_URL", "https://httpbin.org/ip"),
    }


SESSION_USERNAME = "benchmark"
SESSION_PASSWORD = "benchmark"  # quotes.toscrape.com accepts any credentials
