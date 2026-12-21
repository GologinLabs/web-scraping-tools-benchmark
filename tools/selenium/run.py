#!/usr/bin/env python3
"""Selenium (headless Chrome): targets 1-5.

Selenium Manager (bundled with Selenium 4.11+) downloads a matching
ChromeDriver, and Chrome for Testing if Chrome is not installed, so no
manual driver setup is needed.
"""
import sys
import time
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR.parents[1]))

import selenium  # noqa: E402
from selenium import webdriver  # noqa: E402
from selenium.webdriver.common.by import By  # noqa: E402

from common import cli, config  # noqa: E402
from common.recorder import Recorder  # noqa: E402
from common.runner import DEFAULT_HEADERS, FetchResult, parse_ip, run_session_ticks, run_targets  # noqa: E402
from common.session import is_logged_in  # noqa: E402
from common.targets import SESSION_PASSWORD, SESSION_USERNAME, session_urls  # noqa: E402

TOOL = "selenium"
SETTLE_S = {"static": 0, "spa": 1.5, "decathlon": 4, "amazon": 4, "walmart": 4, "bayut": 4}


def make_driver(headless: bool, timeout: float):
    opts = webdriver.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1366,900")
    opts.add_argument(f"--user-agent={DEFAULT_HEADERS['User-Agent']}")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    driver = webdriver.Chrome(options=opts)
    driver.set_page_load_timeout(timeout)
    return driver


def main() -> None:
    config.load_env(TOOL_DIR)
    p = cli.base_parser(TOOL, "Selenium + headless Chrome against the five benchmark targets")
    p.add_argument("--headed", action="store_true", help="Show the browser window")
    args = p.parse_args()
    targets = cli.parse_targets(args.targets)

    params = {"library": f"selenium {selenium.__version__}", "browser": "Chrome (Selenium Manager)",
              "headless": not args.headed, "proxy": "none (own IP)"}
    label = args.label or "raw"
    rec = Recorder(TOOL, args, params, label=label, save_raw=not args.no_raw)

    def fetch(target, run_no):
        driver = make_driver(not args.headed, args.timeout)  # fresh browser per run
        try:
            driver.get(target.url)
            time.sleep(SETTLE_S.get(target.kind, 0))
            if target.kind == "spa":
                for _ in range(8):
                    if len(driver.find_elements(By.CSS_SELECTOR, "div.quote")) >= 30:
                        break
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(1.2)
            driver.save_screenshot(str(rec.shot_path(f"t{target.id}_run{run_no}")))
            # Selenium does not expose the HTTP status; None means "not reported".
            return FetchResult(status=None, content=driver.page_source, ctype="html", params=params)
        finally:
            driver.quit()

    run_targets(rec, fetch, targets, args.runs, args.delay, js_capable=True)

    if 5 in targets:
        urls = session_urls()
        driver = make_driver(not args.headed, args.timeout)
        try:
            driver.get(urls["login"])
            driver.find_element(By.ID, "username").send_keys(SESSION_USERNAME)
            driver.find_element(By.ID, "password").send_keys(SESSION_PASSWORD)
            driver.find_element(By.CSS_SELECTOR, "input[type=submit]").click()
            time.sleep(1)
            ok = is_logged_in(driver.page_source)
            rec.log(f"T5 login: {'OK' if ok else 'FAILED'}")

            def tick(i):
                n = (i % 10) + 1
                driver.get(urls["page_tmpl"].format(n=n))
                logged = is_logged_in(driver.page_source)
                driver.get(urls["ip"])
                ip = parse_ip(driver.find_element(By.TAG_NAME, "body").text)
                return {"logged_in": logged, "ip": ip, "status": None, "note": f"page {n}"}

            run_session_ticks(rec, tick, args.session_minutes, args.session_interval,
                              {"login_ok": ok, "cookie_handling": "browser session"})
        finally:
            driver.quit()
    rec.finalize()


if __name__ == "__main__":
    main()
