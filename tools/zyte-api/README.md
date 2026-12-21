# Zyte API

Zyte API (`POST https://api.zyte.com/v1/extract`). Target 1 uses an HTTP response (cheaper rate); targets 2-4 use a browser response (browser rate).

## Credentials

Sign up at zyte.com. Zyte API > API access shows the key.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `ZYTE_API_KEY` | Your Zyte API key. |
| `ZYTE_GEOLOCATION` | `US` by default. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py zyte-api                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py zyte-api --targets 1,2,3,4        # skip the session test
python bench.py zyte-api --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py zyte-api --help                   # all options
```

Extra runs:

```bash
python bench.py zyte-api --targets 1,2,3,4 --http-only --label http-only   # everything at the HTTP rate
```

The first run creates `.venv/` in the repo root and installs only the shared packages (requests, beautifulsoup4, lxml, python-dotenv). Results go to `results/zyte-api/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | `httpResponseBody: true`. |
| 2. Quotes scroll (SPA) | `browserHtml: true` with a `scrollBottom` action. |
| 3. Decathlon UK (Cloudflare) | `browserHtml: true`, `geolocation: US`. |
| 4. Bayut (security check) | Same as target 3. |
| 5. Quotes login (session, 10 min) | Stays in API mode: a client-managed `session.id` asks Zyte to reuse one session; cookies travel through `responseCookies`/`requestCookies`; the login is sent as a POST (`httpRequestMethod`, `httpRequestText`). |

## Notes

- Field names for the session test come from Zyte's API reference. If Zyte answers 400 on target 5, check the current names there and adjust `ZyteSession` in `run.py`.
- Target 1 uses the HTTP rate and targets 2-4 the browser rate, so cost them separately.
