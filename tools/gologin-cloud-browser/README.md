# Gologin Cloud Browser and MCP

Gologin Cloud Browser tested two ways, with one Gologin profile so its fingerprint, proxy and cookies stay the same across runs:

- **Scripted** (`run.py`): plain Playwright over CDP (`wss://cloudbrowser.gologin.com/connect`).
- **MCP agent** (`mcp/agent_test.py`): the same profile driven only through MCP tool calls (gologin-mcp + Playwright MCP).

## Credentials

Gologin app > Settings > API for the dev token. Create one profile, attach a residential proxy to it in **HTTP** mode (a proxy in Gologin's "geolocation" mode makes Cloud Browser refuse to start with "Proxy Error. Invalid URL"), and copy the profile ID.

Copy `.env.example` to `.env` in this folder and fill in:

| Variable | What to put |
| --- | --- |
| `GOLOGIN_TOKEN` | Your Gologin dev token. |
| `GOLOGIN_PROFILE_ID` | The profile to run in the cloud. Without it, every connection makes a throwaway profile and cookies cannot persist. |

`.env` is git-ignored; never commit it.

## Run

From the repo root:

```bash
python bench.py gologin-cloud-browser                          # 3 runs of targets 1-4, then the 10-minute session test
python bench.py gologin-cloud-browser --targets 1,2,3,4        # skip the session test
python bench.py gologin-cloud-browser --targets 3 --runs 20    # Decathlon rerun (only if several tools pass 3/3)
python bench.py gologin-cloud-browser --help                   # all options
```

The first run creates `.venv/` in the repo root and installs Playwright (no local browser download needed). Results go to `results/gologin-cloud-browser/<UTC timestamp>/` (see the main README for every file). `summary.md` has the results table and `runs.csv` has every request.


## What happens on each target

| Target | How this tool runs it |
| --- | --- |
| 1. Books to Scrape (static) | Load the page in a new tab. |
| 2. Quotes scroll (SPA) | Scroll until 30 quotes. |
| 3. Decathlon UK (Cloudflare) | Load, wait 4 s. |
| 4. Bayut (security check) | Load, wait 4 s. |
| 5. Quotes login (session, 10 min) | Log in, check every minute for 10 minutes, then **stop the profile, reconnect and check again**. `still_logged_in_after_reconnect` in `summary.json` shows whether the profile kept the login. |

## MCP agent test

Needs Node.js 18+ (`npx`) and the same `.env`. From the repo root:

```bash
python bench.py setup gologin-cloud-browser
.venv\Scripts\python.exe tools\gologin-cloud-browser\mcp\agent_test.py --label my-run     # Windows
.venv/bin/python tools/gologin-cloud-browser/mcp/agent_test.py --label my-run             # macOS/Linux
```

What it does, all through MCP tools:

1. gologin-mcp reads the profile (`get_profile_id`).
2. The profile starts in Cloud Browser; Playwright MCP connects to it over CDP and sets a 1280x720 window.
3. Targets 1-4: `browser_navigate`, wait or scroll (End key), read the status and HTML, take a screenshot.
4. Target 5: log in, then every minute for 10 minutes load a quotes page and the IP echo.
5. gologin-mcp stops the profile and reads the cookies saved in it; the profile is started again and Playwright MCP checks the login survived.

Results go to `results/gologin-cloud-browser-mcp/<UTC timestamp>_<label>/`, with every tool call in `mcp_transcript.jsonl`. MCP calls time out after 120 s, and a session check that loses the connection reconnects once and retries (noted in `session.csv`).

## Notes

- The profile is meant for your own automation and your own accounts: its fingerprint, cookies and logins persist between runs, which is what the session test measures.
- The script stops the cloud profile at the end (`DELETE /browser/<id>/web`) so it does not keep running.
- For the MCP test with Claude, follow `mcp/MCP_TEST.md` and record results in `mcp/mcp_results_template.csv`.
