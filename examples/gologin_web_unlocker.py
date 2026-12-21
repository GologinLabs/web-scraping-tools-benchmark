import os
import sys

import requests

from targets import target_from_args

API_KEY = os.environ["GOLOGIN_WEB_UNLOCKER_KEY"]
url = target_from_args(sys.argv, default="decathlon")

r = requests.get("https://parsing.webunlocker.gologin.com/v1/scrape",
                 params={"url": url},
                 headers={"apikey": API_KEY}, timeout=60)
html = r.text

print(r.status_code, "bytes:", len(html))
