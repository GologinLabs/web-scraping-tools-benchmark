"""The fixed prompt and JSON schema per target, used by every AI tool.

These are published in the repo so readers can see exactly what each AI
tool was asked. Do not tune them per tool.
"""

PROMPTS = {
    "static": ("Extract every book listed on this page. For each book return its title and its price "
               "exactly as shown. Return JSON: {\"books\": [{\"title\": string, \"price\": string}]}."),
    "spa": ("This page loads more quotes as you scroll. Scroll down until at least 30 quotes are loaded, "
            "then return every quote. Return JSON: {\"quotes\": [{\"text\": string, \"author\": string}]}."),
    "walmart": ("From this product page, return JSON with: title (product name), current_price (the main "
                "price shown), rating (average star rating), review_count (number of reviews), and "
                "preowned_price (the price of the pre-owned/restored option, if shown). Use null for any "
                "value that is not on the page."),
    "decathlon": ("From this product page, return JSON with: title (product name), current_price (the "
                  "main price shown), rating (average star rating), and review_count (number of reviews). "
                  "Use null for any value that is not on the page."),
    "amazon": ("From this product page, return JSON with: title (product name), current_price (the main "
               "price shown in the buy box), rating (average star rating), and review_count (number of "
               "ratings). Use null for any value that is not on the page."),
    "bayut": ("From this property listing, return JSON with: title (listing headline), price (number in "
              "AED), period (Yearly, Monthly, etc.), bedrooms, bathrooms, and area (in sqft). Use null for "
              "any value that is not on the page."),
    "session_login": ("Log in on this page with username 'benchmark' and password 'benchmark'. Then open "
                      "page 2 of the quotes. Return JSON: {\"logged_in\": true if a Logout link is visible, "
                      "else false}."),
    "ip": "Return the IP address shown on this page as JSON: {\"ip\": string}.",
}

SCHEMAS = {
    "static": {"type": "object", "properties": {"books": {"type": "array", "items": {
        "type": "object", "properties": {"title": {"type": "string"}, "price": {"type": "string"}}}}}},
    "spa": {"type": "object", "properties": {"quotes": {"type": "array", "items": {
        "type": "object", "properties": {"text": {"type": "string"}, "author": {"type": "string"}}}}}},
    "walmart": {"type": "object", "properties": {
        "title": {"type": "string"}, "current_price": {"type": "string"}, "rating": {"type": "string"},
        "review_count": {"type": "string"}, "preowned_price": {"type": "string"}}},
    "decathlon": {"type": "object", "properties": {
        "title": {"type": "string"}, "current_price": {"type": "string"}, "rating": {"type": "string"},
        "review_count": {"type": "string"}}},
    "amazon": {"type": "object", "properties": {
        "title": {"type": "string"}, "current_price": {"type": "string"}, "rating": {"type": "string"},
        "review_count": {"type": "string"}}},
    "bayut": {"type": "object", "properties": {
        "title": {"type": "string"}, "price": {"type": "string"}, "period": {"type": "string"},
        "bedrooms": {"type": "string"}, "bathrooms": {"type": "string"}, "area": {"type": "string"}}},
}
