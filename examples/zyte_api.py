import os
import sys

import requests

from targets import target_from_args

KEY = os.environ["ZYTE_API_KEY"]
url = target_from_args(sys.argv)

r = requests.post("https://api.zyte.com/v1/extract", auth=(KEY, ""), timeout=60,
                  json={"url": url, "browserHtml": True, "geolocation": "US"})
html = r.json()["browserHtml"]

print(r.status_code, "bytes:", len(html))
