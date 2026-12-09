"""Trigger a Bright Data LinkedIn jobs keyword discovery and print the snapshot id."""
import itertools
import json
import os
import urllib.request

DATASET_ID = "gd_lpfll7v5hcqtkxl6l"
KEYWORDS: list[str] = [
    "legal officer",
    "associate legal officer",
    "legal analyst international law",
    "legal affairs officer",
    "legal engineer",
    "juriste droit international",
]
LOCATIONS: list[tuple[str, str]] = [
    ("Lyon", "FR"), ("Paris", "FR"), ("Strasbourg", "FR"),
    ("Geneva", "CH"), ("Lausanne", "CH"), ("Brussels", "BE"),
    ("The Hague", "NL"), ("Luxembourg", "LU"), ("Vienna", "AT"), ("Germany", "DE"),
]

inputs = [
    {"location": location, "keyword": keyword, "country": country, "time_range": "Past month",
     "job_type": "", "experience_level": "", "remote": "", "company": ""}
    for keyword, (location, country) in itertools.product(KEYWORDS, LOCATIONS)
]
request = urllib.request.Request(
    f"https://api.brightdata.com/datasets/v3/trigger?dataset_id={DATASET_ID}"
    "&include_errors=true&type=discover_new&discover_by=keyword&limit_per_input=25",
    data=json.dumps(inputs).encode(),
    headers={"Authorization": f"Bearer {os.environ['BRIGHTDATA_API_KEY']}", "Content-Type": "application/json"},
)
print(urllib.request.urlopen(request, timeout=60).read().decode())
