import os
import sys

import requests
from playwright.sync_api import sync_playwright

from targets import target_from_args

TOKEN = os.environ["GOLOGIN_API_TOKEN"]
PROFILE_ID = os.environ["GOLOGIN_PROFILE_ID"]
target = target_from_args(sys.argv)

url = f"cloudbrowser.gologin.com/connect?token={TOKEN}&profile={PROFILE_ID}"
requests.get(f"https://{url}", timeout=60)          # starts the cloud profile
with sync_playwright() as pw:
    browser = pw.chromium.connect_over_cdp(f"wss://{url}")
    page = browser.contexts[0].new_page()
    page.goto(target)
    page.wait_for_timeout(4000)
    html = page.content()
    print(page.title(), "bytes:", len(html))
    page.close()
