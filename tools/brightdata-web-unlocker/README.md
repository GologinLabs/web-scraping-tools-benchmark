# Bright Data Web Unlocker

Bright Data's Web Unlocker through the Direct API (`POST https://api.brightdata.com/request`, `format: raw`). This script sends no `render` flag (Bright Data's optional rendering parameter was not used in the article's run), and the Web Unlocker API has no scroll option.

The benchmark used Bright Data's free tier. This integration calls the Direct API rather than a version-pinned Bright Data SDK, so no client-library version is specified.

## Credentials

In the Bright Data control panel, create a Web Unlocker zone. Its **Overview** tab shows the API key, zone name, customer ID and zone password.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `BRIGHTDATA_API_KEY` | API key from the zone's Overview tab. |
| `BRIGHTDATA_ZONE` | The Web Unlocker zone name. |
| `BRIGHTDATA_COUNTRY` | `us` by default. |
| `BRIGHTDATA_CUSTOMER_ID` | Only for target 5 (native proxy access). |
| `BRIGHTDATA_ZONE_PASSWORD` | Only for target 5. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py brightdata-web-unlocker                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py brightdata-web-unlocker --targets 1,2,3,4        # skip the session test
python bench.py brightdata-web-unlocker --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py brightdata-web-unlocker --help                   # all options
```

The first run creates `.venv/` in the repo root and installs only the shared packages (requests, beautifulsoup4, lxml, python-dotenv). Results go to `results/brightdata-web-unlocker/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | Direct API. |
| 2. Quotes scroll (SPA) | Direct API; no scroll is possible, so expect the first 10 quotes at most (**partial**). |
| 3. Decathlon product | Direct API. |
| 4. Bayut (security check) | Direct API. |
| 5. Quotes login (session, 10 min) | Native proxy access (`brd.superproxy.io:33335`) with `-session-<id>` in the username. Skipped, with a log line, if the customer ID and zone password are not set. |

## Notes

- Bright Data states that failed requests are not billed; confirm against the zone's usage stats during the run.
- Native proxy access uses Bright Data's certificate, so certificate checks are off for target 5 only.
