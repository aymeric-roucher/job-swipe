"""Trigger a Bright Data LinkedIn jobs keyword discovery and print the snapshot id."""
import itertools
import json
import os
import urllib.request

DATASET_ID = "gd_lpfll7v5hcqtkxl6l"
KEYWORDS: list[str] = [
    "legal officer", "legal analyst", "legal advisor international", "legal counsel junior", "human rights officer",
    "data protection legal", "compliance officer legal", "policy officer law", "legal researcher", "case officer legal",
    "international criminal law", "juriste junior", "legal engineer", "legal operations", "AI governance legal",
]
LOCATIONS: list[tuple[str, str]] = [
    ("European Union", ""), ("Switzerland", "CH"), ("France", "FR"), ("Belgium", "BE"), ("Netherlands", "NL"),
    ("Luxembourg", "LU"), ("Austria", "AT"), ("Germany", "DE"),
]
BAY_AREA_KEYWORDS: list[str] = ["legal engineer", "legal operations AI", "legal analyst AI", "forward deployed lawyer"]

inputs = [
    {"location": location, "keyword": keyword, "country": country, "time_range": "Past month",
     "job_type": "", "experience_level": "", "remote": "", "company": ""}
    for keyword, (location, country) in itertools.product(KEYWORDS, LOCATIONS)
] + [
    {"location": "San Francisco Bay Area", "keyword": keyword, "country": "US", "time_range": "Past month",
     "job_type": "", "experience_level": "", "remote": "", "company": ""}
    for keyword in BAY_AREA_KEYWORDS
]
request = urllib.request.Request(
    f"https://api.brightdata.com/datasets/v3/trigger?dataset_id={DATASET_ID}"
    "&include_errors=true&type=discover_new&discover_by=keyword&limit_per_input=40",
    data=json.dumps(inputs).encode(),
    headers={"Authorization": f"Bearer {os.environ['BRIGHTDATA_API_KEY']}", "Content-Type": "application/json"},
)
print(urllib.request.urlopen(request, timeout=60).read().decode())
