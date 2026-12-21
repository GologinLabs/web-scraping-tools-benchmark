# Web Scraping Tools Benchmark: Request Examples

Request examples for the tools compared in [15 Best Web Scraping Tools & Services in 2026](https://gologin.com/blog/web-scraping-tools-services/) on the Gologin blog. The tests ran on November 6–10, 2026, 3 runs per target per tool.

- **What this is:** the request each tool received in the test, as shown in the article, made runnable with your own API key.
- **What this is not:** the full benchmark harness and raw results. The author's scripts and CSV results will be added to this repository.
- **Disclosure:** Gologin publishes this repository and makes two of the tested tools (Web Unlocker and Cloud Browser).
- **License:** MIT, see [LICENSE](LICENSE).

API keys are read from environment variables. No keys are stored in this repository.

## The five targets

| Key | Target | Pass when |
|---|---|---|
| `static` | [Books to Scrape](https://books.toscrape.com/catalogue/page-1.html) | 20 titles and 20 prices |
| `spa` | [Quotes infinite scroll](https://quotes.toscrape.com/scroll) | 30+ quotes |
| `decathlon` | [Decathlon UK product page](https://www.decathlon.co.uk/p/mens-mountain-and-trekking-padded-and-hooded-jacket-mt500-10degc/331150/c98c98m8619766) (Cloudflare bot check) | title, current price, star rating, review count |
| `bayut` | [Bayut listing](https://www.bayut.com/property/details-12407213.html) (Bayut's own security check) | title, price (AED + period), bedrooms, bathrooms, area |
| `login` + `ip` | [Quotes login](https://quotes.toscrape.com/login) and [httpbin.org/ip](https://httpbin.org/ip) | still logged in every minute for 10 minutes; the minute the exit IP first changes |

Outcome rules:

- **Pass:** every required field came back and matched the live page.
- **Partial:** some fields came back (on the SPA: fewer than 30 quotes).
- **Not loaded:** a challenge page, HTTP 403/429/503, CAPTCHA HTML, an empty body, or a vendor's "request failed / not charged" response.
- **Unsupported:** the tool cannot do the task by design.
- **Error:** a timeout or network failure before any page arrived.

## Examples

| Tool | File | Environment variables |
|---|---|---|
| ScraperAPI | [`examples/scraperapi.py`](examples/scraperapi.py) | `SCRAPERAPI_KEY` |
| ScrapingBee | [`examples/scrapingbee.py`](examples/scrapingbee.py) | `SCRAPINGBEE_KEY` |
| Zyte API | [`examples/zyte_api.py`](examples/zyte_api.py) | `ZYTE_API_KEY` |
| Gologin Web Unlocker | [`examples/gologin_web_unlocker.py`](examples/gologin_web_unlocker.py) | `GOLOGIN_WEB_UNLOCKER_KEY` |
| Firecrawl | [`examples/firecrawl.py`](examples/firecrawl.py) | `FIRECRAWL_API_KEY` |
| Browserbase | [`examples/browserbase_playwright.py`](examples/browserbase_playwright.py) | `BROWSERBASE_API_KEY`, `BROWSERBASE_PROJECT_ID` |
| TinyFish | [`examples/tinyfish.py`](examples/tinyfish.py) | `TINYFISH_API_KEY` |
| Gologin Cloud Browser (Playwright over CDP) | [`examples/gologin_cloud_browser.py`](examples/gologin_cloud_browser.py) | `GOLOGIN_API_TOKEN`, `GOLOGIN_PROFILE_ID` |
| Gologin Cloud Browser through MCP | [`mcp/mcp.json`](mcp/mcp.json), [`mcp/pw-gologin.json`](mcp/pw-gologin.json) | your token and profile ID in both files |

Run an example from the `examples` folder with a target key or any URL:

```bash
pip install -r requirements.txt
python -m playwright install chromium
cd examples
export SCRAPERAPI_KEY=...
python scraperapi.py decathlon
```

Some options in the examples need a paid plan or a specific tier: ScraperAPI and ScrapingBee premium proxies, Browserbase proxies. Check each vendor's pricing before you run them at volume.

## Scrape responsibly

Both protected pages in the test allowed these URLs in their robots.txt when we checked in December 2026. Before you scrape a site, look for an official API or data feed, read its terms and robots.txt, add delays between requests, collect only public pages, and skip personal data you don't need.
