# Selenium

Selenium 4 driving headless Chrome. A fresh browser starts for every run so no cookies carry over.

## Credentials

None. Requests go out from your own IP.

## Run

From the repo root:

```bash
python bench.py selenium                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py selenium --targets 1,2,3,4        # skip the session test
python bench.py selenium --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py selenium --help                   # all options
```

Extra runs:

```bash
python bench.py selenium --headed      # show the browser window
```

The first run creates `.venv/` in the repo root and installs Selenium (Selenium Manager fetches the matching ChromeDriver, and Chrome for Testing if Chrome is not installed). Results go to `results/selenium/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | Load the page. |
| 2. Quotes scroll (SPA) | Load, then scroll to the bottom until 30 quotes or 8 scrolls. |
| 3. Decathlon UK (Cloudflare) | Load, wait 4 s for the page scripts. |
| 4. Bayut (security check) | Load, wait 4 s. |
| 5. Quotes login (session, 10 min) | Log in through the form, then load a quotes page and httpbin every minute in the same browser. |

## Notes

- Selenium does not expose the HTTP status code, so `http_status` is empty for this tool.
- Screenshots of every run are saved in `raw/`.
