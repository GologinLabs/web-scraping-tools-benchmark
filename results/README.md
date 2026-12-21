# Results used in the article

Tested in November 2026. Each folder is one run written by the harness, with these changes before publishing:

- exit IPs are replaced with labels (`IP A`, `IP B`, ...) so you can still see whether the IP changed
- profile IDs, local paths and machine details are removed
- `run.log` and `raw/` (page snapshots and screenshots) are not included

## Combined results

[benchmark-results-summary.csv](benchmark-results-summary.csv) has one row per tool, configuration and target for all 15 tools (Table A and Table B in the article), 84 rows. Each run folder below also has its own `runs.csv` (one row per request) and `session.csv` (one row per session check).

In the summary file, "challenge or error page" is the harness outcome `blocked`: a challenge page, an HTTP 403/429/503, an empty body or a vendor's "request failed" response came back in place of the page.

## Run folders

| Tool | Configuration | Run folder | Date (UTC) |
| --- | --- | --- | --- |
| Calibration | 20 plain requests + 20 headless Playwright runs per target | [calibration/20261107T150011Z](calibration/20261107T150011Z) | 7 Nov 2026 |
| Beautiful Soup (+ requests) | own IP | [beautifulsoup/20261108T134131Z_raw](beautifulsoup/20261108T134131Z_raw) | 8 Nov 2026 |
| Scrapy | own IP; `ROBOTSTXT_OBEY` was off in this run (see below) | [scrapy/20261108T154630Z_raw](scrapy/20261108T154630Z_raw) | 8 Nov 2026 |
| Selenium | headless Chrome, own IP | [selenium/20261108T154438Z_raw](selenium/20261108T154438Z_raw) | 8 Nov 2026 |
| Playwright | headless Chromium, own IP | [playwright/20261109T155403Z_raw](playwright/20261109T155403Z_raw) | 9 Nov 2026 |
| ScraperAPI | default tier | [scraperapi/20261118T082212Z_rerun-default](scraperapi/20261118T082212Z_rerun-default) | 18 Nov 2026 |
| ScraperAPI | premium tier, targets 3-4 | [scraperapi/20261118T085100Z_rerun-premium](scraperapi/20261118T085100Z_rerun-premium) | 18 Nov 2026 |
| ScrapingBee | default tier | [scrapingbee/20261109T140122Z_tier-none](scrapingbee/20261109T140122Z_tier-none) | 9 Nov 2026 |
| ScrapingBee | premium tier, targets 3-4 | [scrapingbee/20261109T142122Z_tier-premium](scrapingbee/20261109T142122Z_tier-premium) | 9 Nov 2026 |
| Zyte API | HTTP (target 1), browserHtml (targets 2-4) | [zyte-api/20261109T135009Z](zyte-api/20261109T135009Z) | 9 Nov 2026 |
| Gologin Web Unlocker | GET with `url` only | [gologin-web-unlocker/20261107T153019Z](gologin-web-unlocker/20261107T153019Z) | 7 Nov 2026 |
| Firecrawl | HTML + AI JSON, proxy `auto` | [firecrawl/20261109T142203Z_json](firecrawl/20261109T142203Z_json) | 9 Nov 2026 |
| Gologin Cloud Browser (scripted) | Playwright over CDP, profile with a residential proxy | [gologin-cloud-browser/20261108T130714Z_us-proxy](gologin-cloud-browser/20261108T130714Z_us-proxy) | 8 Nov 2026 |
| Gologin Cloud Browser + MCP | gologin-mcp + Playwright MCP, same setup | [gologin-cloud-browser-mcp/20261110T144654Z_us-proxy-final](gologin-cloud-browser-mcp/20261110T144654Z_us-proxy-final) | 10 Nov 2026 |

## Notes on individual runs

- **ScraperAPI** was rerun on 18 November 2026 because some requests in the 9 November run failed with network errors on the tester's own connection.
- **The MCP run** uses the scroll step as revised on 10 November 2026: the agent waits for each batch of quotes to load before pressing End again. Earlier MCP runs on 9 November loaded 30+ quotes on 0 to 2 of 3 runs.
- **Scrapy** had `ROBOTSTXT_OBEY` off in this run. On 21 November 2026 each site's robots.txt allowed every test URL (books.toscrape.com and quotes.toscrape.com have no robots.txt). The code now obeys robots.txt, and the same URLs are requested.
- **Zyte API** sets a price tier per website (five tiers). Its API responses carry no tier or cost header, so `vendor_cost` is empty for this run.
