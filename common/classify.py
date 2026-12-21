"""Turn one response into one outcome, with the same rules for every tool.

Outcomes (as defined in the outline's Correctness section):
  pass         all required fields came back
  partial      some fields came back
  blocked      challenge page, 403, 429, CAPTCHA HTML, or an empty body
  unsupported  the tool cannot do this by design (e.g. no JavaScript on target 2)
  error        timeout, network error, or vendor-side error before any page arrived
"""
from __future__ import annotations

from .extract import MIN_SPA_QUOTES, Extraction

BLOCK_MARKERS = [
    # Walmart / HUMAN (PerimeterX)
    ("walmart-px", "Robot or human"),
    ("walmart-px", "px-captcha"),
    ("walmart-px", "Press & Hold"),
    ("walmart-px", "Activate and hold the button"),
    ("walmart-px", "/blocked?url="),
    # Amazon (robot check / automated-access page)
    ("amazon", "/errors/validateCaptcha"),
    ("amazon", "Enter the characters you see below"),
    ("amazon", "make sure you're not a robot"),
    ("amazon", "To discuss automated access to Amazon data"),
    ("amazon", "api-services-support@amazon.com"),
    # Scraping APIs that give up on a protected page (HTTP 500 with an explanation)
    ("scraperapi-failed", "Protected domains may require adding premium=true"),
    ("scrapingbee-failed", "you will not be charged for this request"),
    # Bayut's own challenge (HTTP 503 direct; some unlockers return it with HTTP 200)
    ("bayut-challenge", "Security check | Bayut"),
    ("bayut-challenge", "/.humbucker/"),
    # Cloudflare
    ("cloudflare", "Just a moment..."),
    ("cloudflare", "cf-chl"),
    ("cloudflare", "challenge-platform"),
    ("cloudflare", "cf-turnstile"),
    ("cloudflare", "Attention Required! | Cloudflare"),
    ("cloudflare", "Enable JavaScript and cookies to continue"),
    # Other WAFs / generic
    ("imperva", "Request unsuccessful. Incapsula"),
    ("akamai", "Access Denied"),
    ("datadome", "captcha-delivery.com"),
    ("generic", "Pardon Our Interruption"),
    ("generic", "unusual traffic"),
    ("generic", "verify you are a human"),
    ("generic", "captcha"),
]

BLOCK_STATUS = {401, 403, 407, 429, 503}


def detect_block(status: int | None, content: str | None) -> str | None:
    body = content or ""
    lowered = body.lower()
    for source, marker in BLOCK_MARKERS:
        if marker.lower() in lowered:
            return f"{source}: '{marker}'"
    if status in BLOCK_STATUS:
        return f"HTTP {status}"
    if status is not None and 200 <= status < 300 and len(body.strip()) < 200:
        return "empty or near-empty body"
    return None


def classify(ext: Extraction | None, status: int | None, content: str | None,
             js_capable: bool = True, error: str | None = None) -> tuple[str, str]:
    """Return (outcome, reason)."""
    if error and not content:
        return "error", error[:300]
    if ext and ext.passed:
        return "pass", ext.notes or ""
    if ext and ext.kind == "spa" and not js_capable:
        return "unsupported", "no JavaScript execution; quotes load via XHR"
    block = detect_block(status, content)
    if ext and ext.kind == "spa" and not (block and not block.startswith("empty")):
        n = ext.fields.get("quotes", 0)
        return "partial", f"{n} quotes loaded (need {MIN_SPA_QUOTES}); scrolling or rendering stopped early"
    if block and not block.startswith("generic") and not (ext and ext.found >= ext.total - 1):
        # A known challenge page (Walmart/HUMAN, Cloudflare, ...) can still match a stray
        # field such as its own <h1>; that is a block, not a partial result.
        return "blocked", block
    if ext and ext.found > 0:
        reason = f"missing: {', '.join(ext.missing)}" if ext.missing else ext.notes
        if block:
            reason += f" (block marker seen: {block})"
        return "partial", reason
    if block:
        return "blocked", block
    if status is not None and status >= 400:
        return "blocked", f"HTTP {status}"
    return "blocked", "no expected fields and no known marker (inspect raw file)"
