# Browserbase

Browserbase's hosted browsers, driven with plain Playwright over CDP (the same script as the local Playwright and Gologin Cloud Browser runs). One Browserbase session per target run, plus one long session for target 5.

## Credentials

Sign up at browserbase.com. Settings shows the API key and project ID.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `BROWSERBASE_API_KEY` | Your API key. |
| `BROWSERBASE_PROJECT_ID` | Your project ID. |
| `BROWSERBASE_PROXIES` | `true` to use Browserbase proxies (paid plans only). The article's run used the Free plan, so this was `false`. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py browserbase                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py browserbase --targets 1,2,3,4        # skip the session test
python bench.py browserbase --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py browserbase --help                   # all options
```

The first run creates `.venv/` in the repo root and installs the Browserbase SDK and Playwright (no local browser download needed). Results go to `results/browserbase/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | Load the page. |
| 2. Quotes scroll (SPA) | Scroll until 30 quotes. |
| 3. Decathlon product | Load, wait 4 s. |
| 4. Bayut (security check) | Load, wait 4 s. |
| 5. Quotes login (session, 10 min) | Log in once, then check a quotes page and httpbin every minute in one session (session timeout set to 15 minutes). |

## Notes

- Driven with plain Playwright (the same script as the Playwright and Gologin Cloud Browser tests), so only the browser differs.
- Each run's Browserbase session ID is logged; open the replay in the Browserbase dashboard to watch the run.
- Record whether proxies were on (`params.proxies` in `meta.json`); it changes results and cost.
