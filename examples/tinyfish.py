import json
import os
import sys

import requests

from targets import target_from_args

KEY = os.environ["TINYFISH_API_KEY"]
url = target_from_args(sys.argv)

GOAL = ('Extract every book listed on this page. For each book return its title and its price '
        'exactly as shown. Return JSON: {"books": [{"title": string, "price": string}]}.')

r = requests.post("https://agent.tinyfish.ai/v1/automation/run", timeout=180,
                  headers={"X-API-Key": KEY},
                  json={"url": url, "goal": GOAL})
data = r.json()["result"]

print(json.dumps(data, indent=2)[:2000])
