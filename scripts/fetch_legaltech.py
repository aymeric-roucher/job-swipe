"""Fetch open positions from the public hiring boards of Legal Tech companies and save the raw postings."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.request
from pathlib import Path

from models import Board, BoardRow

# Legal Tech companies that raised the most in 2025 and 2026 (Tech.eu, Artificial Lawyer and Crunchbase funding trackers),
# plus a few Artificial Intelligence companies with legal or policy teams.
NAMES: list[str] = [
    "Harvey", "Legora", "Clio", "Filevine", "Eve", "Blue J", "Norm AI", "Noxtua", "Xayn", "Enter", "Laurel", "EvenUp",
    "Fieldguide", "Finch", "Finch Legal", "Luminance", "LegalPlace", "Factify", "Wordsmith", "Lawhive", "Crosby", "Orbital",
    "GC AI", "Supio", "Ivo", "Summize", "Lexroom", "Icertis", "Spellbook", "LegalOn", "LegalOn Technologies", "Checkbox",
    "Steno", "DeepJudge", "Justpoint", "Patlytics", "Solve Intelligence", "SpotDraft", "Syllo", "Definely", "Sandstone",
    "Eudia", "Tomorro", "Trust and Will", "DeepIP", "Nexl", "Paxton", "FirmPilot", "Chamelio", "Avvoka", "Alecto", "Arceus",
    "Longeye", "Ankar", "Pandektes", "JUPUS", "Tavrn", "Newcode", "Flank", "Stilta", "Aloi", "August", "LawX", "OmniLex",
    "Midpage", "Marveri", "Zeno", "Saga", "Ordalie", "Emma Legal", "Jurimesh", "JUNE", "Relativity", "Everlaw", "Ironclad",
    "Juro", "Robin AI", "Doctrine", "Bryter", "Jimini", "Dastra", "Darrow", "Hebbia", "Legalfly", "Henchman", "Libra",
    "Qonto", "Dust", "Xapien", "Anthropic", "OpenAI", "Mistral", "Mistral AI", "Cohere", "Hugging Face", "DeepL",
    "Aleph Alpha", "Helsing", "OneTrust", "Didomi", "Predictice", "Leeway", "Covenant", "Trellis", "Theorem",
]


def slugs(name: str) -> set[str]:
    """Plausible hiring board identifiers for a company name."""
    words = name.lower().split()
    base = {"".join(words), "-".join(words)}
    return base | {slug + suffix for slug in base for suffix in ("ai", "-ai", "legal", "hq")} if len(words) == 1 else base


BOARDS: dict[Board, str] = {
    "lever": "https://api.lever.co/v0/postings/{slug}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true",
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
}


def fetch(url: str, attempts: int = 4) -> list[dict] | None:
    """Return the postings of a board, or None when the company has no board on that platform."""
    request = urllib.request.Request(url, headers={"User-Agent": "curl/8.7.1"})
    try:
        payload = json.loads(urllib.request.urlopen(request, timeout=60).read())
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        if error.code >= 500 and attempts > 1:  # transient gateway errors on the boards: wait and retry
            time.sleep(5)
            return fetch(url, attempts - 1)
        raise
    return payload if isinstance(payload, list) else payload["jobs"]


def fetch_company(name: str) -> list[BoardRow]:
    rows: list[BoardRow] = []
    for slug in sorted(slugs(name)):
        for board, template in BOARDS.items():
            postings = fetch(template.format(slug=slug))
            if postings:
                print(f"{name} ({board}/{slug}): {len(postings)}", flush=True)
                rows += [BoardRow(company=name, board=board, posting=posting) for posting in postings]
    return rows


with ThreadPoolExecutor(max_workers=8) as pool:
    results = [row for rows in pool.map(fetch_company, NAMES) for row in rows]
Path("tmp/legaltech_raw.json").write_text(json.dumps([row.model_dump() for row in results]))
print(f"{len(results)} postings saved")
