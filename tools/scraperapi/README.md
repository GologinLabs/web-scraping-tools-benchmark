# ScraperAPI

ScraperAPI's standard endpoint (`https://api.scraperapi.com/`) for targets 1-4, and its proxy mode for the session test.

## Credentials

Sign up at scraperapi.com. The key is on the dashboard home page.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `SCRAPERAPI_API_KEY` | Your API key. |
| `SCRAPERAPI_TIER` | Default tier for targets 3 and 4: `none`, `premium` or `ultra_premium`. Override with `--tier`. |
| `SCRAPERAPI_COUNTRY` | `us` by default. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py scraperapi                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py scraperapi --targets 1,2,3,4        # skip the session test
python bench.py scraperapi --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py scraperapi --help                   # all options
```

Extra runs:

```bash
python bench.py scraperapi --targets 3,4 --tier premium --label premium   # the article's premium rows
python bench.py scraperapi --targets 3,4 --tier ultra_premium --label ultra   # paid plans only; not in the article
```

The first run creates `.venv/` in the repo root and installs only the shared packages (requests, beautifulsoup4, lxml, python-dotenv). Results go to `results/scraperapi/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | `country_code=us`, no rendering. |
| 2. Quotes scroll (SPA) | `render=true` plus scroll instructions sent as the `x-sapi-instruction_set` header (`--no-spa-scroll` turns them off). **Verify on test day** that ScraperAPI accepts the instruction set; if not, rerun with `--no-spa-scroll`. |
| 3. Decathlon UK (Cloudflare) | `render=true`, plus `premium=true` or `ultra_premium=true` when `--tier` is set. |
| 4. Bayut (security check) | Same as target 3. |
| 5. Quotes login (session, 10 min) | Proxy mode (`proxy-server.scraperapi.com:8001`) with `session_number` in the username, so the cookie jar and login POST work and the exit IP should stay the same. |

## Notes

- Proxy mode uses ScraperAPI's own TLS certificate, so the script turns off certificate checks for that test only.
- Credits per request depend on the tier and rendering; the `sa-credit-cost` header in `runs.csv` (vendor_cost) shows what each request was charged.
