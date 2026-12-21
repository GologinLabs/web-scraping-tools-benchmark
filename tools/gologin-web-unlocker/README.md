# Gologin Web Unlocker

Gologin's Web Unlocker (`GET https://parsing.webunlocker.gologin.com/v1/scrape?url=...`, `apikey` header). Same rules and run counts as every other API.

## Credentials

The key (starts with `wu_`) is issued by Gologin.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `GOLOGIN_WEBUNLOCKER_API_KEY` | Your Web Unlocker key. |
| `GOLOGIN_WU_EXTRA_PARAMS` | Extra query parameters for every request, once Gologin confirms their names (e.g. country). Leave empty for defaults. |
| `GOLOGIN_WU_SESSION_PARAM` | Name of the sticky-session parameter for target 5, once confirmed. Leave empty to measure default IP behaviour. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py gologin-web-unlocker                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py gologin-web-unlocker --targets 1,2,3,4        # skip the session test
python bench.py gologin-web-unlocker --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py gologin-web-unlocker --help                   # all options
```

The first run creates `.venv/` in the repo root and installs only the shared packages (requests, beautifulsoup4, lxml, python-dotenv). Results go to `results/gologin-web-unlocker/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | `url` only. |
| 2. Quotes scroll (SPA) | `url` only (Gologin renders JavaScript by default; no scroll option is documented). |
| 3. Decathlon UK (Cloudflare) | `url` only. |
| 4. Bayut (security check) | `url` only. |
| 5. Quotes login (session, 10 min) | **Sticky-IP half only.** The endpoint is GET-only and Gologin says logins are out of scope, so the script checks httpbin through the unlocker every minute, with the session parameter if set. |

## Notes

- Gologin's public docs list only `url`. Ask Gologin for the country, rendering and sticky-session parameter names and put them in `.env`.
- Every response's headers are saved in `raw/` so you can see how Gologin reports each outcome (it returns HTTP 200 even when the body is a challenge page).
- Gologin bills only successful pages; confirm on the account's usage view.
