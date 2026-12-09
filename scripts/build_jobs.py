"""Merge the raw job sources in tmp/ into jobs.json, the file read by the swipe page."""
import hashlib
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
LEGAL_TITLE = re.compile(r"\b(legal|lawyer|jurist\w*|juriste|counsel|law|droit|rechts\w*|compliance|data protection|human rights)\b", re.I)
EXCLUDED_TITLE = re.compile(
    r"\b(senior|sr|head|director|directeur|directrice|manager|lead|principal|chief|partner|secretary|secr[ée]taire|assistante?|"
    r"intern|internship|stagiaire|stage|praktik\w*|alternance|apprenti\w*|werkstudent\w*|account executive|sales|recruiter|paralegal|software engineer|full stack|security|intake)\b",
    re.I,
)
TARGET_AREA = re.compile(
    r"france|paris|lyon|strasbourg|switzerland|suisse|gen[eè]v[ea]|lausanne|belgium|brussels|bruxelles|netherlands|hague|amsterdam|"
    r"luxembourg|austria|vienna|wien|germany|deutschland|berlin|munich|münchen|frankfurt|hamburg|cologne|köln|bonn|"
    r"stockholm|copenhagen|madrid|milan|dublin|italy|spain|sweden|denmark|ireland|europe|emea|"
    r"london|edinburgh|united kingdom|san francisco|palo alto|bay area|mountain view|oakland|san jose|california",
    re.I,
)


def is_relevant(title: str, location: str) -> bool:
    """Keep junior legal roles located in the target European area."""
    return bool(LEGAL_TITLE.search(title)) and not EXCLUDED_TITLE.search(title) and bool(TARGET_AREA.search(location))


def job_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def excerpt(text: str, length: int = 420) -> str:
    """First sentences of a description, cut at a sentence end before `length` characters."""
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()
    if len(text) <= length:
        return text
    cut = text[:length]
    return cut[: cut.rfind(". ") + 1] if ". " in cut else cut.rsplit(" ", 1)[0] + "…"


def load_legaltech() -> list[dict]:
    jobs: list[dict] = []
    for row in json.loads((ROOT / "tmp/legaltech_raw.json").read_text()):
        posting, company = row["posting"], row["company"]
        if row["board"] == "lever":
            title, location, url = posting["text"], posting["categories"]["location"], posting["hostedUrl"]
            description, salary, posted, contract = posting["descriptionPlain"], None, None, posting["categories"].get("commitment")
        elif row["board"] == "ashby":
            title, location, url = posting["title"], posting["location"], posting["jobUrl"]
            description, posted, contract = posting["descriptionPlain"], posting["publishedAt"][:10], posting["employmentType"]
            salary = (posting.get("compensation") or {}).get("scrapeableCompensationSalarySummary")
        else:
            title, location, url = posting["title"], posting["location"]["name"], posting["absolute_url"]
            description, salary, posted, contract = posting["content"], None, posting["updated_at"][:10], None
        if not is_relevant(title, location):
            continue
        jobs.append({
            "id": job_id(url), "title": title.strip(), "organization": company, "city": location, "country": None,
            "contract": contract, "salary": salary, "salary_is_estimate": False, "deadline": None, "posted": posted, "url": url,
            "summary": excerpt(description), "requirements": None, "fit": 3,
            "fit_reason": "Legal Tech company", "source": "company hiring board",
        })
    return jobs


def load_institutional() -> list[dict]:
    jobs = json.loads((ROOT / "tmp/institutional.json").read_text())
    return [{**job, "id": job_id(job["url"]), "posted": None} for job in jobs if job["fit"] >= 3]


def main() -> None:
    jobs = load_institutional() + load_legaltech()
    unique = list({job["id"]: job for job in jobs}.values())
    unique.sort(key=lambda job: -job["fit"])
    (ROOT / "jobs.json").write_text(json.dumps(unique, ensure_ascii=False, indent=1))
    print(f"{len(unique)} jobs written")


if __name__ == "__main__":
    main()
