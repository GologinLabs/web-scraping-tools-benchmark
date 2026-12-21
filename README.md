# Web Scraping Tools Benchmark (2026)

The test harness and results behind Gologin's article [15 Best Web Scraping Tools & Services in 2026](https://gologin.com/blog/web-scraping-tools-services/). Tests and code by Ifedolapo Ojo. Every tool runs against the same five target pages, with the same extraction code and the same pass rules. Each run writes timestamped results you can inspect, compare or reproduce.

- **13 tools are scripted here:** Beautiful Soup, Scrapy, Selenium, Playwright, ScraperAPI, ScrapingBee, Bright Data Web Unlocker, Zyte API, Gologin Web Unlocker, Firecrawl, Browserbase, TinyFish and Gologin Cloud Browser.
- **Gologin Cloud Browser also has an MCP agent test** (`tools/gologin-cloud-browser/mcp/agent_test.py`): the same profile driven only through MCP tool calls, the way Claude or Cursor drives it.
- **Apify and Octoparse** are no-code tools. They were tested by hand in their own apps, against the same targets and pass rules.
- **The article's results** are in [`results/`](results/README.md), with a combined CSV file.

## The five targets

| # | Target | URL | Pass when |
| --- | --- | --- | --- |
| 1 | Static baseline (Books to Scrape) | `https://books.toscrape.com/catalogue/page-1.html` | 20 titles and 20 prices |
| 2 | Dynamic SPA (Quotes infinite scroll) | `https://quotes.toscrape.com/scroll` | 30+ quotes (three XHR loads) |
| 3 | E-commerce page that uses Cloudflare's bot check (Decathlon UK, MT500 jacket) | `https://www.decathlon.co.uk/p/mens-mountain-and-trekking-padded-and-hooded-jacket-mt500-10degc/331150/c98c98m8619766` | title, current price, star rating, review count |
| 4 | Real estate listing that uses Bayut's own security check | `https://www.bayut.com/property/details-12407213.html` | title, price (AED + period), bedrooms, bathrooms, area |
| 5 | Session (Quotes login + IP echo) | `https://quotes.toscrape.com/login` + `https://httpbin.org/ip` | still logged in every minute for 10 minutes; the minute the exit IP first changes |

Every URL can be overridden in `.env` (see `.env.example`), for example if the Bayut listing expires. The URLs used are written to each run's `meta.json`. More detail and the target history are in [targets.md](targets.md).

### About targets 3 and 4

Decathlon UK uses [Cloudflare's challenge platform](https://developers.cloudflare.com/cloudflare-challenges/), and Bayut runs its own security check page with an hCaptcha checkbox. Sites use checks like these to protect prices and listings from high-volume copying, to keep fake accounts out and to reduce fraud. They look at signals such as the browser fingerprint, IP reputation, whether the browser runs the page's JavaScript, and request rate and timing. When the signals look automated, the site serves a challenge page in place of the content.

These are legitimate protections. This benchmark records whether each tool received the page with the required data or the challenge page. It contains no code for solving challenges or CAPTCHAs.

### Outcomes

Each request is scored by the shared rules in `common/classify.py`:

- **pass:** every required field came back (a response with every field counts as a pass whatever its HTTP status)
- **partial:** some fields came back (for the SPA: fewer than 30 quotes)
- **blocked:** a challenge page, HTTP 403/429/503, CAPTCHA HTML, an empty body, or a vendor's "request failed / not charged" response came back in place of the page
- **unsupported:** the tool cannot do it by design (no JavaScript on target 2)
- **error:** a timeout or network failure before any page arrived

AI tools are scored on their JSON output first, with the page HTML as a fallback. Placeholder values such as `"null"`, `"/null"` or `"n/a"` count as missing.

## Use it responsibly

- Run at low volume. The defaults are 3 runs per target with a 2-second delay, one request at a time.
- Respect each site's terms and robots.txt. Scrapy obeys robots.txt (`ROBOTSTXT_OBEY` is on).
- Collect only public pages. The session test logs in to quotes.toscrape.com, a practice site that accepts any username and password.
- If a site blocks your own legitimate job, use its official API where one exists, or ask the site owner for permission.

## Requirements

- **Python 3.10 or newer** ([download](https://www.python.org/downloads/); on Windows tick "Add Python to PATH"). On Windows, use `py` if `python` is not found; on macOS/Linux, use `python3`.
- **Google Chrome** for the Selenium tests (Selenium Manager downloads the matching driver).
- **Node.js 18 or newer** for the MCP agent test only (`npx` starts the MCP servers).
- An account and API key for each paid tool you want to test. The open-source tools and the calibration need none.

Everything else installs itself: the first run of each tool creates `.venv/`, installs that tool's packages and, for local browsers, downloads Chromium.

## Quick start

```bash
git clone <this-repo-url>
cd <repo-folder>

# 1. Shared settings (optional)
cp .env.example .env              # Windows: copy .env.example .env

# 2. Check that targets 3 and 4 show their bot checks from your network
python bench.py calibrate

# 3. Run a tool that needs no key
python bench.py playwright

# 4. Run a paid tool: copy its .env.example and add your key first
cp tools/scrapingbee/.env.example tools/scrapingbee/.env
python bench.py scrapingbee
```

## Commands

```bash
python bench.py list                           # all tools
python bench.py calibrate                      # Decathlon UK + Bayut baseline (run this first)
python bench.py calibrate --runs 5             # quicker baseline: 5 + 5 attempts per target
python bench.py <tool>                         # 3 runs of targets 1-4, then the 10-minute session test
python bench.py <tool> --targets 1,2,3,4       # skip the session test
python bench.py <tool> --help                  # every option for that tool
python bench.py setup all                      # install everything without running
python bench.py all --targets 1,2,3,4          # every tool that has credentials
```

Options every tool accepts: `--targets`, `--runs` (default 3), `--delay` (seconds between requests, default 2), `--timeout`, `--session-minutes` (default 10), `--session-interval` (default 60 s), `--label` (added to the results folder name) and `--no-raw`.

Tool-specific options:

| Tool | Option | What it does |
| --- | --- | --- |
| ScraperAPI | `--tier premium` / `--tier ultra_premium` | Proxy tier for targets 3 and 4 (the article reports default and premium; ultra_premium needs a paid plan) |
| ScrapingBee | `--tier premium` | Proxy tier for targets 3 and 4 (the article reports default and premium) |
| Zyte API | `--http-only` | HTTP responses on every target (cheaper; no JavaScript) |
| Firecrawl | `--mode html` | HTML only, without AI JSON extraction |
| Playwright, Selenium | `--headed` | Show the browser window |

## Test plan (as run for the article)

1. **Calibrate:** `python bench.py calibrate`. Decathlon and Bayut should come back **KEEP** (most attempts got a challenge page). In our runs, both showed their check on 40 of 40 plain attempts.
2. **Run every tool:** 3 runs per target in the same time window: `python bench.py <tool>`.
3. **Premium tiers:** for ScraperAPI and ScrapingBee the article also reports the premium tier on targets 3 and 4: `python bench.py scraperapi --targets 3,4 --tier premium --label premium` (same for `scrapingbee`). The credits charged per request are saved in `runs.csv` (`vendor_cost`).
4. **Gologin Cloud Browser, scripted and agent:** see below.

## Gologin Cloud Browser: scripted and MCP agent tests

Gologin Cloud Browser runs a persistent browser profile in Gologin's cloud. The profile keeps its fingerprint, cookies and logins between runs, for your own automation on your own accounts. The session test (target 5) measures this: it logs in, checks the login every minute for 10 minutes, then stops the profile, starts it again and checks that it is still logged in.

Both tests use one Gologin profile. Set it up in `tools/gologin-cloud-browser/.env` (`GOLOGIN_TOKEN`, `GOLOGIN_PROFILE_ID`). The article's profile had a residential proxy attached in **HTTP** mode (a proxy in Gologin's "geolocation" mode stops Cloud Browser from starting).

**Scripted:** Playwright connects to the profile over CDP and runs the shared browser script.

```bash
python bench.py gologin-cloud-browser
```

**MCP agent:** the same profile driven only through MCP tools. gologin-mcp reads, stops and inspects the profile, and Playwright MCP (connected to the profile's Cloud Browser address) opens and reads the pages. No language model chooses the steps, so the results are reproducible; every tool call is logged in `mcp_transcript.jsonl`.

```bash
python bench.py setup gologin-cloud-browser            # installs Playwright and the MCP client
# Windows
.venv\Scripts\python.exe tools\gologin-cloud-browser\mcp\agent_test.py --label my-run
# macOS / Linux
.venv/bin/python tools/gologin-cloud-browser/mcp/agent_test.py --label my-run
```

It takes about 18 minutes for all five targets (`--targets 1,2,3,4` skips the session test). To let Claude or Cursor drive the profile yourself, see `tools/gologin-cloud-browser/mcp/MCP_TEST.md`.

## Where results go

```
results/<tool>/<UTC timestamp>_<label>/
  summary.md      results table (passes, average response time, outcomes)
  summary.json    the same, machine-readable
  runs.csv        one row per request: UTC start/end, seconds, HTTP status, outcome, fields, credits
  runs.jsonl      same rows as JSON lines
  session.csv     one row per minute of the session test: logged in?, exit IP (masked), IP changed?
  meta.json       tool version, parameters (secrets removed), target URLs, Python, OS
  run.log         the console output with timestamps
  raw/            page snapshots, API responses and screenshots (git-ignored)
```

`vendor_cost` in `runs.csv` holds any credit or cost header the vendor returned (for example ScraperAPI's `sa-credit-cost`, ScrapingBee's `Spb-cost` or Firecrawl's `creditsUsed`). To check whether failed requests are billed, compare the run with the vendor's dashboard usage counter.

## How the harness handles your network

- **One retry after a local DNS failure.** A session check or login that fails on a DNS error on your own connection waits 5 seconds and retries once; the retry is noted in `session.csv`.
- **Timeouts:** 60 s for HTTP APIs, 180 s for browsers and AI tools (change with `--timeout`).

## Keeping credentials safe

- Real `.env` files are git-ignored; only `.env.example` files with placeholders are committed.
- Anything that looks like a key, token or password is replaced with `***` before results are written, including inside error messages.
- Exit IPs are masked (`a.b.x.x`) in `session.csv`; IP changes are still detected through a hash. Set `MASK_IPS=false` to keep full IPs.
- Run `git status` before committing and make sure no `.env` file is listed.

## Repository layout

```
bench.py                  installer + launcher
requirements.txt          shared Python packages
.env.example              shared settings (tester location, target overrides, pass rules)
targets.md                the five targets and why target 3 changed
common/                   targets, extractors, outcome rules, results recorder, shared browser flows
calibration/              Decathlon UK + Bayut baseline
tools/<tool>/             run.py, requirements.txt, .env.example, README.md for each tool
tools/gologin-cloud-browser/mcp/   MCP agent test and the manual Claude/Cursor guide
results/                  the article's runs and combined CSVs (your own runs are added here)
```

Every tool uses the same extractors (`common/extract.py`) and outcome rules (`common/classify.py`), so a difference in results comes from the tool, not the script. If a site changes its HTML and a field stops matching, fix the selector once in `common/extract.py`; check the saved page in `raw/` first.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Missing credentials: ...` | Copy the tool's `.env.example` to `.env` and fill in the values. |
| `Python 3.10+ is required` | Install a newer Python and rerun with it. |
| `python` not found on Windows | Use `py bench.py ...`. |
| Playwright says the browser is missing | `python bench.py setup playwright` (re-downloads Chromium). On Linux you may also need `.venv/bin/python -m playwright install-deps chromium`. |
| Selenium cannot start Chrome | Install Google Chrome, or let Selenium Manager download Chrome for Testing (needs internet on first run). |
| Cloud Browser fails to start with "Proxy Error. Invalid URL" | The profile's proxy is in "geolocation" mode; attach it as an HTTP proxy with the same host, port and login. |
| A field is always missing on a page that looks fine | Open the saved page in `results/.../raw/` and update the selector in `common/extract.py`. |
| The Bayut listing says "no longer available" | Put a live listing URL in `TARGET_BAYUT_URL` in `.env` and calibrate again. |

## Disclosure

Gologin publishes the article and provided the account used for its Web Unlocker and Cloud Browser. Gologin's tools ran through the same scripts, targets, run counts and pass rules as every other tool.
