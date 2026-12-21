import os
import sys

import requests

from targets import target_from_args

KEY = os.environ["SCRAPINGBEE_KEY"]
url = target_from_args(sys.argv)

r = requests.get("https://app.scrapingbee.com/api/v1/", timeout=60, params={
    "api_key": KEY, "url": url, "render_js": "true",
    "premium_proxy": "true", "country_code": "us"})
print(r.headers.get("Spb-cost"))      # credits charged for this request

print(r.status_code, "bytes:", len(r.text))
