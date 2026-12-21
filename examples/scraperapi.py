import os
import sys

import requests

from targets import target_from_args

KEY = os.environ["SCRAPERAPI_KEY"]
url = target_from_args(sys.argv)

r = requests.get("https://api.scraperapi.com/", timeout=60, params={
    "api_key": KEY, "url": url, "country_code": "us",
    "render": "true", "premium": "true"})        # premium only for the tier rerun

print(r.status_code, "credits:", r.headers.get("sa-credit-cost"), "bytes:", len(r.text))
