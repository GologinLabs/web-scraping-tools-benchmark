import os
import sys

from browserbase import Browserbase
from playwright.sync_api import sync_playwright

from targets import target_from_args

KEY = os.environ["BROWSERBASE_API_KEY"]
PROJECT_ID = os.environ["BROWSERBASE_PROJECT_ID"]
url = target_from_args(sys.argv)

with sync_playwright() as pw:
    bb = Browserbase(api_key=KEY)
    session = bb.sessions.create(project_id=PROJECT_ID)   # proxies=True needs a paid plan
    browser = pw.chromium.connect_over_cdp(session.connect_url)
    page = browser.contexts[0].pages[0]
    page.goto(url)
    print(page.title(), "bytes:", len(page.content()))
    browser.close()
