# Benchmark targets

The five fixed targets every tool runs against. Defaults live in `common/targets.py`; any URL can be overridden in `.env` (variable shown per target).

| # | Target | URL | Pass when | `.env` override |
| --- | --- | --- | --- | --- |
| 1 | Static baseline (Books to Scrape) | https://books.toscrape.com/catalogue/page-1.html | 20 titles and 20 prices | `TARGET_STATIC_URL` |
| 2 | Dynamic SPA (Quotes infinite scroll) | https://quotes.toscrape.com/scroll | 30+ quotes (three XHR loads) | `TARGET_SPA_URL` |
| 3 | E-commerce page that uses Cloudflare's bot check (Decathlon UK: men's MT500 -10°C padded hooded jacket) | https://www.decathlon.co.uk/p/mens-mountain-and-trekking-padded-and-hooded-jacket-mt500-10degc/331150/c98c98m8619766 | title, current price, star rating, review count | `TARGET_DECATHLON_URL` |
| 4 | Real estate listing that uses Bayut's own security check (Bayut: Marina Gate 2 listing) | https://www.bayut.com/property/details-12407213.html | title, price (AED and period), bedrooms, bathrooms, area | `TARGET_BAYUT_URL` |
| 5 | Session (Quotes login + IP echo) | https://quotes.toscrape.com/login and https://httpbin.org/ip | still logged in every minute for 10 minutes; minute the exit IP first changes | `TARGET_LOGIN_URL`, `IP_ECHO_URL` |

## Calibration baseline (November 2026)

20 plain `requests` calls and 20 headless Playwright runs (default settings) per target:

| # | Target | Plain requests blocked | Vanilla Playwright blocked | Verdict |
| --- | --- | --- | --- | --- |
| 3 | Decathlon UK | 20/20 (Cloudflare "Just a moment...", HTTP 403) | 20/20 | KEEP (40/40) |
| 4 | Bayut | 20/20 ("Security check", HTTP 503) | 20/20 | KEEP (40/40) |

## Why target 3 is Decathlon UK

Target 3 was first a Walmart product page (https://www.walmart.com/ip/11381374703), then an Amazon product page (https://www.amazon.com/dp/B0DGHMNQ5Z). Neither showed a consistent bot check from the test network: plain requests loaded Walmart 20/20 (headless Playwright got a challenge page), and Amazon challenged only 3 of 10 attempts. Decathlon's UK store showed its check on every plain attempt. Its US store (decathlon.com) did not, which is why the UK URL is used.

Set `TARGET_3_KIND=amazon` or `TARGET_3_KIND=walmart` in `.env` to test those pages instead.

The Decathlon page changed during testing (4.68 stars and 2,069 reviews on 7-8 November; 4.7 and 2,067 on 9 November). The extractor reads whatever the page shows, so pass/fail is unaffected.
