#!/usr/bin/env python3
"""TinyFish Web Agent: targets 1-5.

Each target is one synchronous agent run (POST /v1/automation/run) with the
fixed goal from common/ai_prompts.py. The agent decides the browser steps;
the step count is saved because TinyFish bills per step.

Target 5: every agent run is a fresh browser, so a session cannot persist
across 10 minutes. The test records whether the agent can log in within one
run (minute 0) and the exit IP at minute 0 and at the end.

Optional run settings (browser profile, proxy, etc.) go in TINYFISH_EXTRA_JSON
and are merged into every request body; check docs.tinyfish.ai for names.
"""
import json
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import requests  # noqa: E402

from common import cli, config  # noqa: E402
from common.ai_prompts import PROMPTS  # noqa: E402
from common.extract import parse_json_maybe  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import FetchResult, parse_ip, run_session_ticks, run_targets  # noqa: E402
from common.targets import session_urls  # noqa: E402

TOOL = "tinyfish"
API = "https://agent.tinyfish.ai/v1/automation/run"


def find_result(j: dict):
    for key in ("result", "resultJson", "result_json", "output", "data"):
        if isinstance(j, dict) and j.get(key) not in (None, ""):
            return parse_json_maybe(j[key]) if isinstance(j[key], str) else j[key]
    return None


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "TinyFish Web Agent against the five benchmark targets")
    p.set_defaults(timeout=180)
    args = p.parse_args()
    key = config.require("TINYFISH_API_KEY", tool_dir=TOOL_DIR)["TINYFISH_API_KEY"]
    extra = json.loads(config.env("TINYFISH_EXTRA_JSON", "{}") or "{}")
    targets = cli.parse_targets(args.targets)
    rec = Recorder(TOOL, args, {"endpoint": API, "extra": extra}, label=args.label, save_raw=not args.no_raw)
    headers = {"X-API-Key": key, "Content-Type": "application/json"}

    def run_agent(url: str, goal: str) -> tuple[int, dict]:
        body = {"url": url, "goal": goal, **extra}
        r = requests.post(API, json=body, headers=headers, timeout=args.timeout)
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, {"raw": r.text}

    def steps_of(j: dict):
        n = j.get("num_of_steps") or j.get("numSteps")
        if n is None and isinstance(j.get("steps"), list):
            n = len(j["steps"])
        return n

    def fetch(target, run_no):
        status, j = run_agent(target.url, PROMPTS[target.kind])
        result = find_result(j)
        run_status = j.get("status") if isinstance(j, dict) else None
        steps = steps_of(j) if isinstance(j, dict) else None
        return FetchResult(status=status, content=json.dumps(j, ensure_ascii=False), ctype="text",
                           data=result, vendor_cost=f"steps={steps}" if steps is not None else None,
                           params={"url": target.url, "goal": PROMPTS[target.kind],
                                   "run_status": run_status, **extra})

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

    if 5 in targets:
        urls = session_urls()
        login_state = {}

        def tick(i):
            note = []
            logged = None
            if i == 0:
                st, j = run_agent(urls["login"], PROMPTS["session_login"])
                res = find_result(j) or {}
                logged = bool(res.get("logged_in")) if isinstance(res, dict) else False
                login_state["ok"] = logged
                note.append(f"login run status={j.get('status')}")
            st, j = run_agent(urls["ip"], PROMPTS["ip"])
            res = find_result(j)
            ip = res.get("ip") if isinstance(res, dict) else parse_ip(json.dumps(j))
            note.append("fresh browser per agent run")
            return {"logged_in": logged, "ip": ip, "status": st, "note": "; ".join(note)}

        run_session_ticks(rec, tick, args.session_minutes, args.session_minutes * 60,
                          {"cookie_handling": "none across runs (each run is a new browser)",
                           "login_within_one_run": login_state})
    rec.finalize()


if __name__ == "__main__":
    main()
