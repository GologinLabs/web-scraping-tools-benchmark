# ScrapingBee

ScrapingBee's HTML API (`https://app.scrapingbee.com/api/v1/`) for targets 1-4, and its proxy mode for the session test.

## Credentials

Sign up at scrapingbee.com. The API key is on the dashboard.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `SCRAPINGBEE_API_KEY` | Your API key. |
| `SCRAPINGBEE_TIER` | Default tier for targets 3, 4 and the session test: `none` or `premium`. |
| `SCRAPINGBEE_COUNTRY` | `us`. ScrapingBee only applies a country with premium proxies. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py scrapingbee                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py scrapingbee --targets 1,2,3,4        # skip the session test
python bench.py scrapingbee --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py scrapingbee --help                   # all options
```

Extra runs:

```bash
python bench.py scrapingbee --targets 3,4 --tier premium --label premium   # the article's premium rows
```

The first run creates `.venv/` in the repo root and installs only the shared packages (requests, beautifulsoup4, lxml, python-dotenv). Results go to `results/scrapingbee/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | `render_js=false`. |
| 2. Quotes scroll (SPA) | `render_js=true` with a `js_scenario` that scrolls three times with waits. |
| 3. Decathlon UK (Cloudflare) | `render_js=true`, plus `premium_proxy=true` and `country_code` with `--tier premium`. |
| 4. Bayut (security check) | Same as target 3. |
| 5. Quotes login (session, 10 min) | Proxy mode (`proxy.scrapingbee.com:8886`) with `session_id`, so cookies and the login POST work. ScrapingBee documents about 5 minutes of IP stickiness; the test measures it. |

## Notes

- The `Spb-cost` header (credits charged for each request) is saved in `runs.csv` under `vendor_cost`.
- Proxy mode uses ScrapingBee's own TLS certificate, so certificate checks are off for that test only.
