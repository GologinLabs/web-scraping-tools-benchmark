# Firecrawl

Firecrawl's v2 `/scrape` endpoint. In the default `json` mode every target gets the fixed prompt and schema from `common/ai_prompts.py`, and the page HTML is requested too, so you can report whether the AI extraction was correct and whether the page itself came back.

## Credentials

Sign up at firecrawl.dev. API keys are under the dashboard's API Keys page.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `FIRECRAWL_API_KEY` | Your API key. |
| `FIRECRAWL_PROXY` | Firecrawl's proxy option. `auto` (default) is what the article's runs used. |
| `FIRECRAWL_COUNTRY` | `US` by default. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py firecrawl                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py firecrawl --targets 1,2,3,4        # skip the session test
python bench.py firecrawl --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py firecrawl --help                   # all options
```

Extra runs:

```bash
python bench.py firecrawl --mode html --label html   # HTML only, fewer credits
```

The first run creates `.venv/` in the repo root and installs only the shared packages (requests, beautifulsoup4, lxml, python-dotenv). Results go to `results/firecrawl/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | HTML + JSON extraction. |
| 2. Quotes scroll (SPA) | HTML + JSON with scroll and wait actions. |
| 3. Decathlon UK (Cloudflare) | HTML + JSON. |
| 4. Bayut (security check) | HTML + JSON. |
| 5. Quotes login (session, 10 min) | **Sticky-IP half only.** Firecrawl is stateless (one call, one page) with no session parameter, so the script scrapes httpbin every minute. |

## Notes

- `creditsUsed`, when Firecrawl returns it, is saved in `vendor_cost`.
- The full API response for each run is saved in `raw/` (`*_response.json`) so you can compare the AI's JSON with the page.
- If a field name changes in Firecrawl's v2 API, check docs.firecrawl.dev and adjust `scrape()` in `run.py`.
