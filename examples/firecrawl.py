import json
import os
import sys

import requests

from targets import target_from_args

KEY = os.environ["FIRECRAWL_API_KEY"]
url = target_from_args(sys.argv)

PROMPT = ("Extract every book listed on this page. For each book return its title "
          "and its price exactly as shown.")
SCHEMA = {
    "type": "object",
    "properties": {
        "books": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"title": {"type": "string"}, "price": {"type": "string"}},
            },
        }
    },
}

r = requests.post("https://api.firecrawl.dev/v2/scrape",
    headers={"Authorization": f"Bearer {KEY}"},
    json={"url": url, "proxy": "auto", "location": {"country": "US"},
          "formats": ["html", {"type": "json", "prompt": PROMPT, "schema": SCHEMA}]})
data = r.json()["data"]["json"]

print(json.dumps(data, indent=2)[:2000])
