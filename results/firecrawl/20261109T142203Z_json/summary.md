# firecrawl: run 20261109T142203Z_json

Tested: November 2026 (UTC 2026-11-09T14:22:03.200Z)

| Target | Passes | Average response time | Outcomes |
| --- | --- | --- | --- |
| 1. Books to Scrape (static) | 3/3 | 8.8 s | pass 3 |
| 2. Quotes scroll (SPA) | 0/3 | 17.87 s | partial 3 |
| 3. Decathlon UK: MT500 down jacket | 3/3 | 6.55 s | pass 3 |
| 4. Bayut: Marina Gate 2 listing | 0/3 | 2.15 s | blocked 3 |
| 5. Session | logged in n/a of 10.02 min | n/a | IP never changed |

_Re-scored 2026-11-09: run 1 of target 4 was first counted as a pass because the AI returned the string "/null" in every field on Bayut's HTTP 503 block page; placeholder strings now count as missing._
