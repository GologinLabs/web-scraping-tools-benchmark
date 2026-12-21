# Scrapy

Plain Scrapy in a single spider, run from a script (no Scrapy project needed). No scrapy-playwright, so no JavaScript.

## Credentials

None. Requests go out from your own IP.

## Run

From the repo root:

```bash
python bench.py scrapy                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py scrapy --targets 1,2,3,4        # skip the session test
python bench.py scrapy --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py scrapy --help                   # all options
```

The first run creates `.venv/` in the repo root and installs Scrapy. Results go to `results/scrapy/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | Plain request. |
| 2. Quotes scroll (SPA) | **Unsupported** by design (no JavaScript). Use the scrapy-playwright add-on to render JavaScript. |
| 3. Decathlon UK (Cloudflare) | Plain request. |
| 4. Bayut (security check) | Plain request. |
| 5. Quotes login (session, 10 min) | Scrapy's cookie middleware keeps the login; the spider waits 60 s between checks using asyncio. |

## Notes

- Settings: one request at a time, retries off (each run is one real attempt), `ROBOTSTXT_OBEY` on, Chrome User-Agent.
- The article's Scrapy run (8 November 2026) had `ROBOTSTXT_OBEY` off for all five targets. On 21 November 2026 each site's robots.txt allowed every test URL (books.toscrape.com and quotes.toscrape.com have no robots.txt), so the setting is now on and the requests are the same.
- A `ScrapyDeprecationWarning` or a `publicsuffix.org` message on some machines is harmless.
