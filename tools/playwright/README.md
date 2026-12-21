# Playwright

Playwright for Python driving a local headless Chromium. A fresh browser context per run, so every attempt starts like a first-time visitor. The same script also drives Browserbase and Gologin Cloud Browser, so the three are directly comparable.

## Credentials

None. Requests go out from your own IP.

## Run

From the repo root:

```bash
python bench.py playwright                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py playwright --targets 1,2,3,4        # skip the session test
python bench.py playwright --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py playwright --help                   # all options
```

Extra runs:

```bash
python bench.py playwright --headed      # show the browser window
```

The first run creates `.venv/` in the repo root and installs Playwright and downloads Chromium (about 150 MB, once). Results go to `results/playwright/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | Load the page. |
| 2. Quotes scroll (SPA) | Load, then mouse-wheel scroll until 30 quotes or 8 scrolls. |
| 3. Decathlon UK (Cloudflare) | Load, wait 4 s for the page scripts. |
| 4. Bayut (security check) | Load, wait 4 s. |
| 5. Quotes login (session, 10 min) | Log in through the form, then load a quotes page and httpbin every minute in one context. |

## Notes

- Puppeteer is the Node-only equivalent; it is not tested separately.
- Linux only: if Chromium fails to start, run `.venv/bin/python -m playwright install-deps chromium` (uses sudo).
