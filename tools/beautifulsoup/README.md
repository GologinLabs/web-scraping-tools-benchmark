# Beautiful Soup (with requests)

Beautiful Soup is an HTML parser, not a fetcher: `requests` downloads each page and Beautiful Soup reads it. No browser and no JavaScript, so this is the baseline for what a plain script gets.

## Credentials

None. Requests go out from your own IP.

## Run

From the repo root:

```bash
python bench.py beautifulsoup                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py beautifulsoup --targets 1,2,3,4        # skip the session test
python bench.py beautifulsoup --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py beautifulsoup --help                   # all options
```

The first run creates `.venv/` in the repo root and installs requests, beautifulsoup4 and lxml. Results go to `results/beautifulsoup/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | Plain GET with a Chrome User-Agent (`--library-ua` sends the requests default instead). |
| 2. Quotes scroll (SPA) | Fetches the HTML only. The quotes load by JavaScript, so the result is **unsupported** by design. |
| 3. Decathlon UK (Cloudflare) | Plain GET. In our runs Cloudflare's "Just a moment..." page came back (HTTP 403). |
| 4. Bayut (security check) | Plain GET. |
| 5. Quotes login (session, 10 min) | `requests.Session()` logs in (CSRF token + POST), keeps the cookie, and checks a quotes page and httpbin every minute. Requests use your own IP, so the IP should never change. |

## Notes

- Versions of requests and beautifulsoup4 are recorded in `meta.json`.
