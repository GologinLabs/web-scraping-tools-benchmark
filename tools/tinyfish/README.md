# TinyFish Web Agent

TinyFish's goal-based agent (`POST https://agent.tinyfish.ai/v1/automation/run`, `X-API-Key` header). Each target is one agent run with the fixed goal from `common/ai_prompts.py`; the agent decides the browser steps.

## Credentials

Create a key at agent.tinyfish.ai/api-keys.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `TINYFISH_API_KEY` | Your API key. |
| `TINYFISH_EXTRA_JSON` | Optional JSON merged into every request (browser profile, proxy, etc.). Check names at docs.tinyfish.ai. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py tinyfish                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py tinyfish --targets 1,2,3,4        # skip the session test
python bench.py tinyfish --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py tinyfish --help                   # all options
```

The first run creates `.venv/` in the repo root and installs only the shared packages (requests, beautifulsoup4, lxml, python-dotenv). Results go to `results/tinyfish/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | Goal: list every book's title and price. |
| 2. Quotes scroll (SPA) | Goal: scroll until 30 quotes, then return them. |
| 3. Decathlon product | Goal: return the product title and current price; include rating and review count when shown. |
| 4. Bayut (security check) | Goal: return the listing fields. |
| 5. Quotes login (session, 10 min) | Each agent run is a fresh browser, so a login cannot persist for 10 minutes. The script checks whether the agent can log in within one run (minute 0) and the exit IP at minute 0 and minute 10. |

## Notes

- TinyFish bills per step; the step count is saved in `vendor_cost` when the API returns it.
- The full agent response is saved in `raw/` for the "where the agent stalled" notes.
- Default timeout is 180 s per run, as set in the methodology for agents.
