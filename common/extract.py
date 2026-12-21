"""Extract the fields each target is judged on.

One extractor per target kind, used by every tool so the pass rule is
identical everywhere. Each extractor accepts HTML, Markdown/plain text, or
structured JSON (AI tools), and falls back to text regexes when the HTML
structure is not there.

Selectors were written against the live pages in November 2026. Sites change:
if a field stops matching, check the saved raw file in results/ and update
the selector here, once, for all tools.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup

STATIC_EXPECTED = 20
MIN_SPA_QUOTES = int(os.getenv("MIN_SPA_QUOTES", "30"))
WALMART_PREOWNED_REQUIRED = os.getenv("WALMART_PREOWNED_REQUIRED", "true").lower() in ("1", "true", "yes")

WALMART_FIELDS = ["title", "current_price", "rating", "review_count", "preowned_price"]
DECATHLON_FIELDS = ["title", "current_price", "rating", "review_count"]
AMAZON_FIELDS = ["title", "current_price", "rating", "review_count"]
BAYUT_FIELDS = ["title", "price", "bedrooms", "bathrooms", "area"]


@dataclass
class Extraction:
    kind: str
    fields: dict[str, Any]
    found: int
    total: int
    passed: bool
    notes: str = ""
    missing: list[str] = field(default_factory=list)


def _soup(html: str) -> BeautifulSoup:
    try:
        return BeautifulSoup(html or "", "lxml")
    except Exception:
        return BeautifulSoup(html or "", "html.parser")


def _looks_like_html(content: str) -> bool:
    head = (content or "")[:2000].lower()
    return "<html" in head or "<!doctype" in head or "<body" in head or "<div" in head


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        value = re.sub(r"\s+", " ", value).strip()
        return value or None
    return value


def _first(pattern: str, text: str, flags: int = re.I) -> str | None:
    m = re.search(pattern, text or "", flags)
    return _clean(m.group(1)) if m else None


# ---------------------------------------------------------------- target 1
def extract_static(content: str, ctype: str = "html") -> Extraction:
    titles, prices = [], []
    if ctype == "html" or _looks_like_html(content):
        s = _soup(content)
        for pod in s.select("article.product_pod"):
            a = pod.select_one("h3 a")
            p = pod.select_one(".price_color")
            if a:
                titles.append(a.get("title") or a.get_text(strip=True))
            if p:
                prices.append(p.get_text(strip=True))
    notes = ""
    if not prices:  # Markdown / text output: count prices, titles are the linked headings
        prices = re.findall(r"£\s?\d+\.\d{2}", content or "")
        titles = re.findall(r"\[([^\]]{3,})\]\([^)]*catalogue/[^)]*\)", content or "")
        titles = [t for t in titles if not t.lower().startswith(("image", "!"))]
        notes = "parsed from text/markdown"
    n_t, n_p = len(titles), len(prices)
    fields = {"titles": n_t, "prices": n_p,
              "sample_title": titles[0] if titles else None,
              "sample_price": prices[0] if prices else None}
    found = int(n_t >= STATIC_EXPECTED) + int(n_p >= STATIC_EXPECTED)
    missing = [k for k, ok in (("titles", n_t >= STATIC_EXPECTED), ("prices", n_p >= STATIC_EXPECTED)) if not ok]
    return Extraction("static", fields, found, 2, found == 2, notes, missing)


# ---------------------------------------------------------------- target 2
def extract_spa(content: str, ctype: str = "html") -> Extraction:
    n = 0
    sample = None
    if ctype == "html" or _looks_like_html(content):
        quotes = _soup(content).select("div.quote span.text")
        n = len(quotes)
        sample = quotes[0].get_text(strip=True) if quotes else None
    if n == 0:
        found_quotes = re.findall(r"“[^”]{8,}”", content or "")
        n = len(found_quotes)
        sample = found_quotes[0] if found_quotes else None
    passed = n >= MIN_SPA_QUOTES
    return Extraction("spa", {"quotes": n, "sample_quote": sample}, int(passed), 1, passed,
                      "" if passed else f"{n} quotes (need {MIN_SPA_QUOTES})",
                      [] if passed else ["quotes"])


# ---------------------------------------------------------------- target 3
def _iter_jsonld(soup: BeautifulSoup):
    for tag in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(tag.string or tag.get_text() or "")
        except Exception:
            continue
        stack = [data]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, dict):
                if "@graph" in item:
                    stack.extend(item["@graph"] if isinstance(item["@graph"], list) else [item["@graph"]])
                yield item


def extract_walmart(content: str, ctype: str = "html") -> Extraction:
    f: dict[str, Any] = {k: None for k in WALMART_FIELDS}
    raw = content or ""
    text = raw
    if ctype == "html" or _looks_like_html(raw):
        s = _soup(raw)
        for item in _iter_jsonld(s):
            types = item.get("@type")
            types = types if isinstance(types, list) else [types]
            if "Product" not in types:
                continue
            f["title"] = f["title"] or _clean(item.get("name"))
            offers = item.get("offers")
            offers = offers[0] if isinstance(offers, list) and offers else offers
            if isinstance(offers, dict):
                f["current_price"] = f["current_price"] or _clean(str(offers.get("price") or "")) or None
            agg = item.get("aggregateRating") or {}
            if isinstance(agg, dict):
                f["rating"] = f["rating"] or _clean(str(agg.get("ratingValue") or "")) or None
                f["review_count"] = f["review_count"] or _clean(str(agg.get("reviewCount") or agg.get("ratingCount") or "")) or None
        h1 = s.select_one("h1")
        f["title"] = f["title"] or (_clean(h1.get_text()) if h1 else None)
        price_el = s.select_one('[itemprop="price"]')
        if price_el and not f["current_price"]:
            f["current_price"] = _clean(price_el.get("content") or price_el.get_text())
        text = s.get_text(" ", strip=True)

    # Text / embedded-JSON fallbacks (also used for Markdown from AI tools)
    f["current_price"] = f["current_price"] or _first(r"current price is\s*(?:USD)?\s*\$?\s?([\d,]+(?:\.\d{2})?)", text) \
        or _first(r'"priceString"\s*:\s*"\$?([\d,]+(?:\.\d{2})?)"', raw) \
        or _first(r"(?:Now|Price)\s*\$\s?([\d,]+(?:\.\d{2})?)", text)
    f["rating"] = f["rating"] or _first(r"(\d(?:\.\d)?)\s*out of 5\s*stars", text) \
        or _first(r'"averageRating"\s*:\s*([\d.]+)', raw)
    f["review_count"] = f["review_count"] or _first(r'"numberOfReviews"\s*:\s*(\d+)', raw) \
        or _first(r"([\d,]+)\s*(?:reviews|ratings)\b", text)
    f["preowned_price"] = _first(r"(?:pre-?owned|restored)[^$]{0,160}?\$\s?([\d,]+(?:\.\d{2})?)", text) \
        or _first(r'(?:PRE_?OWNED|pre-?owned|Restored)[^$]{0,300}?\$([\d,]+(?:\.\d{2})?)', raw)
    if f["title"]:
        f["title"] = f["title"][:200]
    if f["title"] is None:
        f["title"] = _first(r"^#\s+(.+)$", raw, re.M)

    required = WALMART_FIELDS if WALMART_PREOWNED_REQUIRED else WALMART_FIELDS[:4]
    missing = [k for k in required if not f.get(k)]
    found = len(required) - len(missing)
    notes = "" if f["preowned_price"] else "pre-owned price not found on page"
    return Extraction("walmart", f, found, len(required), not missing, notes, missing)


# ---------------------------------------------------------------- target 3 (Decathlon UK)
# Written before a real (unchallenged) page was seen: JSON-LD Product first, then text fallbacks.
# Check the first passing tool's raw file and tighten these selectors if needed.
def extract_decathlon(content: str, ctype: str = "html") -> Extraction:
    f: dict[str, Any] = {k: None for k in DECATHLON_FIELDS}
    raw = content or ""
    text = raw
    if ctype == "html" or _looks_like_html(raw):
        s = _soup(raw)
        for item in _iter_jsonld(s):
            types = item.get("@type")
            types = types if isinstance(types, list) else [types]
            if "Product" not in types and "ProductGroup" not in types:
                continue
            f["title"] = f["title"] or _clean(item.get("name"))
            offers = item.get("offers")
            offers = offers[0] if isinstance(offers, list) and offers else offers
            if isinstance(offers, dict):
                price = offers.get("price") or offers.get("lowPrice")
                f["current_price"] = f["current_price"] or (_clean(str(price)) if price else None)
            agg = item.get("aggregateRating") or {}
            if isinstance(agg, dict):
                f["rating"] = f["rating"] or _clean(str(agg.get("ratingValue") or "")) or None
                f["review_count"] = f["review_count"] or _clean(str(agg.get("reviewCount") or agg.get("ratingCount") or "")) or None
        h1 = s.select_one("h1")
        f["title"] = f["title"] or (_clean(h1.get_text(" ")) if h1 else None)
        el = s.select_one('[itemprop="price"]')
        if el and not f["current_price"]:
            f["current_price"] = _clean(el.get("content") or el.get_text())
        text = s.get_text(" ", strip=True)
    f["title"] = f["title"] or _first(r"^#\s+(.+)$", raw, re.M)
    f["current_price"] = f["current_price"] or _first(r"(£\s?[\d,]+\.\d{2})", text)
    f["rating"] = f["rating"] or _first(r"(\d(?:\.\d{1,2})?)\s*(?:/\s*5|out of 5)", text)
    f["review_count"] = f["review_count"] or _first(r"([\d,]+)\s*(?:reviews|ratings)\b", text)
    if f["title"]:
        f["title"] = f["title"][:200]
    missing = [k for k in DECATHLON_FIELDS if not f.get(k)]
    return Extraction("decathlon", f, len(DECATHLON_FIELDS) - len(missing), len(DECATHLON_FIELDS),
                      not missing, "", missing)


# ---------------------------------------------------------------- target 3 (Amazon)
AMAZON_PRICE_SELECTORS = [
    "#corePrice_feature_div .a-price .a-offscreen",
    "#corePriceDisplay_desktop_feature_div .priceToPay .a-offscreen",
    "#corePriceDisplay_desktop_feature_div .a-price .a-offscreen",
    "#apex_desktop .priceToPay .a-offscreen",
    "#apex_desktop .a-price .a-offscreen",
    "#price_inside_buybox", "#priceblock_ourprice", "#priceblock_dealprice",
]


def extract_amazon(content: str, ctype: str = "html") -> Extraction:
    f: dict[str, Any] = {k: None for k in AMAZON_FIELDS}
    raw = content or ""
    text = raw
    notes = ""
    if ctype == "html" or _looks_like_html(raw):
        s = _soup(raw)
        el = s.select_one("#productTitle")
        f["title"] = _clean(el.get_text(" ")) if el else None
        for sel in AMAZON_PRICE_SELECTORS:
            el = s.select_one(sel)
            if el and re.search(r"\d", el.get_text()):
                f["current_price"] = _clean(el.get_text())
                break
        el = s.select_one("#acrPopover") or s.select_one("#averageCustomerReviews .a-icon-alt")
        if el:
            f["rating"] = _first(r"(\d(?:\.\d)?)\s*out of 5", el.get("title") or el.get_text(" "))
        el = s.select_one("#acrCustomerReviewText")
        if el:
            f["review_count"] = _first(r"([\d,]+)", el.get_text())
        avail = s.select_one("#availability")
        if not f["current_price"] and avail and "cannot be shipped" in avail.get_text():
            notes = "no price: Amazon says the item cannot ship to the detected location (geo, not a block)"
        text = s.get_text(" ", strip=True)
    # Text / Markdown fallbacks (AI tools)
    f["title"] = f["title"] or _first(r"^#\s+(.+)$", raw, re.M)
    f["current_price"] = f["current_price"] or _first(r'"priceAmount"\s*:\s*([\d.]+)', raw) \
        or _first(r"(\$\s?[\d,]+\.\d{2})", text)
    f["rating"] = f["rating"] or _first(r"(\d(?:\.\d)?)\s*out of 5\s*stars", text)
    f["review_count"] = f["review_count"] or _first(r"([\d,]+)\s*(?:global\s+)?ratings\b", text)
    if f["title"]:
        f["title"] = f["title"][:200]
    missing = [k for k in AMAZON_FIELDS if not f.get(k)]
    return Extraction("amazon", f, len(AMAZON_FIELDS) - len(missing), len(AMAZON_FIELDS), not missing,
                      notes, missing)


# ---------------------------------------------------------------- target 4
def _aria(soup: BeautifulSoup, label: str) -> str | None:
    el = soup.select_one(f'[aria-label="{label}"]')
    return _clean(el.get_text(" ")) if el else None


def extract_bayut(content: str, ctype: str = "html") -> Extraction:
    raw = content or ""
    title = price = period = beds = baths = area = None
    text = raw
    if ctype == "html" or _looks_like_html(raw):
        s = _soup(raw)
        h1 = s.select_one("h1")
        title = _clean(h1.get_text()) if h1 else None
        if not title:
            og = s.select_one('meta[property="og:title"]')
            title = _clean(og.get("content")) if og else None
        price = _aria(s, "Price")
        period = _aria(s, "Frequency")
        beds = _aria(s, "Beds")
        baths = _aria(s, "Baths")
        area = _aria(s, "Area")
        text = s.get_text(" ", strip=True)
    # First occurrence in the page is the main listing; recommendations come later.
    price = price or _first(r"AED\s*([\d,]{4,})", text)
    period = period or _first(r"\b(Yearly|Monthly|Weekly|Daily)\b", text)
    beds = beds or _first(r"\b(\d+|Studio)\s*Beds?\b", text)
    baths = baths or _first(r"\b(\d+)\s*Baths?\b", text)
    area = area or _first(r"([\d,]+(?:\.\d+)?)\s*sq\.?\s*ft", text)
    title = title or _first(r"^#\s+(.+)$", raw, re.M)
    f = {
        "title": title[:200] if title else None,
        "price": " ".join(x for x in [f"AED {price}" if price and "AED" not in str(price) else price, period] if x) or None,
        "bedrooms": beds,
        "bathrooms": baths,
        "area": area,
    }
    missing = [k for k in BAYUT_FIELDS if not f.get(k)]
    notes = "" if period else "period (Yearly/Monthly) not found"
    return Extraction("bayut", f, 5 - len(missing), 5, not missing, notes, missing)


# ---------------------------------------------------------------- JSON (AI tools)
SYNONYMS = {
    "walmart": {
        "title": ["title", "name", "product_title", "product_name"],
        "current_price": ["current_price", "price", "currentprice", "sale_price", "current"],
        "rating": ["rating", "star_rating", "average_rating", "stars", "averagerating"],
        "review_count": ["review_count", "reviews", "reviewcount", "number_of_reviews", "num_reviews", "ratings_count"],
        "preowned_price": ["preowned_price", "pre_owned_price", "pre-owned_price", "used_price", "restored_price", "refurbished_price"],
    },
    "decathlon": {
        "title": ["title", "name", "product_title", "product_name"],
        "current_price": ["current_price", "price", "currentprice", "sale_price", "current"],
        "rating": ["rating", "star_rating", "average_rating", "stars", "averagerating"],
        "review_count": ["review_count", "reviews", "reviewcount", "number_of_reviews", "ratings_count", "ratings"],
    },
    "amazon": {
        "title": ["title", "name", "product_title", "product_name"],
        "current_price": ["current_price", "price", "currentprice", "sale_price", "current"],
        "rating": ["rating", "star_rating", "average_rating", "stars", "averagerating"],
        "review_count": ["review_count", "reviews", "reviewcount", "number_of_reviews", "ratings_count", "ratings"],
    },
    "bayut": {
        "title": ["title", "listing_title", "name"],
        "price": ["price", "rent", "price_aed"],
        "period": ["period", "frequency", "rent_frequency", "price_period"],
        "bedrooms": ["bedrooms", "beds"],
        "bathrooms": ["bathrooms", "baths"],
        "area": ["area", "area_sqft", "size", "size_sqft"],
    },
}


def _norm(k: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(k).lower())


# Placeholders an AI model may write instead of leaving a field empty (seen: Firecrawl returned
# "/null" in every field on Bayut's block page). They are not data, so they count as missing.
_PLACEHOLDERS = {"null", "none", "nil", "n/a", "na", "undefined", "unknown", "not found", "not available", "-"}


def _is_placeholder(v: Any) -> bool:
    if not isinstance(v, str):
        return False
    s = v.strip().lower()
    return not s.strip("/ ") or s.strip("/ ") in _PLACEHOLDERS or all(
        part.strip("/ ") in _PLACEHOLDERS for part in s.split() if part)


def _find_value(data: Any, keys: list[str]) -> Any:
    wanted = {_norm(k) for k in keys}
    stack = [data]
    while stack:
        item = stack.pop(0)
        if isinstance(item, dict):
            for k, v in item.items():
                if (_norm(k) in wanted and v not in (None, "", [], {}) and not isinstance(v, (dict, list))
                        and not _is_placeholder(v)):
                    return v
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return None


def _find_list(data: Any, must_have: list[str]) -> list:
    stack = [data]
    best: list = []
    while stack:
        item = stack.pop(0)
        if isinstance(item, list):
            dicts = [x for x in item if isinstance(x, dict)]
            if dicts and all(any(_norm(k) in {_norm(m) for m in must_have} for k in d) for d in dicts):
                if len(dicts) > len(best):
                    best = dicts
            stack.extend(item)
        elif isinstance(item, dict):
            stack.extend(item.values())
    return best


def parse_json_maybe(data: Any) -> Any:
    if isinstance(data, str):
        txt = data.strip()
        m = re.search(r"```(?:json)?\s*(.+?)```", txt, re.S)
        if m:
            txt = m.group(1)
        try:
            return json.loads(txt)
        except Exception:
            return None
    return data


def extract_from_json(kind: str, data: Any) -> Extraction:
    data = parse_json_maybe(data)
    if data is None:
        return Extraction(kind, {}, 0, 1, False, "no JSON returned", ["json"])
    if kind == "static":
        books = _find_list(data, ["title", "price"])
        n_t = sum(1 for b in books if _find_value(b, ["title", "name"]))
        n_p = sum(1 for b in books if _find_value(b, ["price"]))
        found = int(n_t >= STATIC_EXPECTED) + int(n_p >= STATIC_EXPECTED)
        return Extraction(kind, {"titles": n_t, "prices": n_p}, found, 2, found == 2, "from JSON")
    if kind == "spa":
        quotes = _find_list(data, ["text", "quote", "author"])
        n = len(quotes)
        return Extraction(kind, {"quotes": n}, int(n >= MIN_SPA_QUOTES), 1, n >= MIN_SPA_QUOTES, "from JSON")
    syn = SYNONYMS[kind]
    f = {k: _find_value(data, v) for k, v in syn.items()}
    if kind == "bayut":
        price = " ".join(str(x) for x in [f.pop("price"), f.pop("period")] if x) or None
        f = {"title": f["title"], "price": price, "bedrooms": f["bedrooms"],
             "bathrooms": f["bathrooms"], "area": f["area"]}
        required = BAYUT_FIELDS
    elif kind == "amazon":
        required = AMAZON_FIELDS
    elif kind == "decathlon":
        required = DECATHLON_FIELDS
    else:
        required = WALMART_FIELDS if WALMART_PREOWNED_REQUIRED else WALMART_FIELDS[:4]
    missing = [k for k in required if f.get(k) in (None, "")]
    return Extraction(kind, f, len(required) - len(missing), len(required), not missing, "from JSON", missing)


# ---------------------------------------------------------------- dispatcher
EXTRACTORS = {
    "static": extract_static,
    "spa": extract_spa,
    "decathlon": extract_decathlon,
    "amazon": extract_amazon,
    "walmart": extract_walmart,
    "bayut": extract_bayut,
}


def extract(kind: str, content: str | None, ctype: str = "html", data: Any = None) -> Extraction:
    """Use structured data when a tool returns it, else parse the page content."""
    if data is not None:
        result = extract_from_json(kind, data)
        if result.passed or not content:
            return result
        fallback = EXTRACTORS[kind](content, ctype)
        if fallback.found > result.found:
            fallback.notes = (fallback.notes + "; JSON incomplete, used page content").strip("; ")
            return fallback
        return result
    return EXTRACTORS[kind](content or "", ctype)
