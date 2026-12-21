# Calibration: Decathlon UK and Bayut

Run this **before any tool test**. It checks that targets 3 and 4 show their bot checks to plain scripts from your network, so the x/3 scores mean the same thing for everyone.

## What it does

For Decathlon UK (target 3) and Bayut (target 4) it sends:

- 20 plain `requests` calls with a Chrome User-Agent, and
- 20 headless Playwright runs (default context, no proxy),

then scores every attempt with the same rules the tools use. A target is **KEEP** when more than half of the attempts are **blocked**. Partial results (for example a page that loads with a field hidden) do not count as blocked, and network errors are left out of the total.

## Run

From the repo root (no credentials needed):

```bash
python bench.py calibrate                        # 20 + 20 attempts per target (about 10-15 minutes)
python bench.py calibrate --runs 5               # lighter: 5 + 5 per target
python bench.py calibrate --skip-playwright      # plain requests only
python bench.py calibrate --targets 4            # Bayut only
```

The first run installs Playwright and downloads Chromium (about 150 MB, once).

## Output

`results/calibration/<UTC timestamp>/`:

- `calibration.md`: the baseline table with the verdict per target.
- `runs.csv`: every attempt with its UTC time, HTTP status and outcome (`params_json` says which method).
- `raw/`: the pages that came back, including the challenge pages.

## If a target shows no bot check from your network

Results depend on where you run from. Target 3 started as a Walmart product page and then an Amazon product page; both let plain requests through from the original test network, so target 3 moved to Decathlon UK (see `../targets.md`).

- Set `TARGET_3_KIND` in the root `.env` to `decathlon` (default), `amazon` or `walmart`, or point `TARGET_DECATHLON_URL` at another product page.
- For Bayut, put another listing in `TARGET_BAYUT_URL`, or use a page you host behind Cloudflare with a Managed Challenge rule.

Keep the request rate low: the default 2-second delay is deliberate, and only public pages are requested. These checks are the sites' legitimate protections; the calibration only records whether they appear.
