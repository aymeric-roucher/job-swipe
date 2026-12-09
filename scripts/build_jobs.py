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


POSITIVE: dict[str, int] = {
    r"international (criminal |humanitarian |public )?law|droit international|v[öo]lkerrecht": 3,
    r"criminal justice|extradition|mutual legal assistance|judicial cooperation|prosecut|tribunal|international court": 3,
    r"human rights|droits de l'homme|droits humains|rule of law|sanctions|asylum|refugee": 2,
    r"european union|eu law|droit (de l'union )?europ[ée]en|europarecht|european commission|council of europe": 2,
    r"intergovernmental|international organi[sz]ation|united nations|\bun\b|ngo|treaty|diploma": 2,
    r"data protection|gdpr|rgpd|protection des données|ai act|ai governance|privacy|regulatory|public law|droit public": 1,
    r"legal engineer|legal ai|legal tech|legaltech|\bllm|artificial intelligence|intelligence artificielle": 2,
    r"legal research|legal analys|legal officer|legal affairs|policy": 1,
    r"junior|associate|entry|early.career|d[ée]butant|graduate": 1,
}
NEGATIVE: dict[str, int] = {
    r"m&a|mergers|private equity|real estate|immobilier|tax\b|fiscal|banking|insurance|assurance|leasing": 2,
    r"commercial contracts|contrats commerciaux|droit des (affaires|sociétés)|corporate law|company secretar": 2,
    r"litigation|contentieux|notar|patent|brevets|employment law|droit social|arbeitsrecht": 1,
    r"volljurist|rechtsanwalt|avocat|barrister|solicitor|qualified lawyer|admitted to the bar": 1,
    r"\b([5-9]|1[0-9])\+? (years|ans|jahre)": 2,
}
PREFERRED_CITY = re.compile(r"lyon|paris|strasbourg|gen[eè]v[ea]|lausanne|brussels|bruxelles|hague|luxembourg|vienna|wien", re.I)


def fit_score(title: str, description: str, location: str) -> int:
    """Keyword score of how well a posting matches the target profile; the title counts double."""
    text = f"{title} {title} {description}"
    score = sum(weight for pattern, weight in POSITIVE.items() if re.search(pattern, text, re.I))
    score -= sum(weight for pattern, weight in NEGATIVE.items() if re.search(pattern, text, re.I))
    return score + (1 if PREFERRED_CITY.search(location) else 0)


# Units of each currency per euro: European Central Bank reference rates of 2026-12-09 (api.frankfurter.dev).
PER_EURO: dict[str, float] = {"€": 1, "$": 1.088, "£": 0.8339, "A$": 1.6507, "CA$": 1.5491, "CHF": 0.9303, "SEK": 11.243, "DKK": 7.4742, "SGD": 1.4064}


def short_amount(value: float) -> str:
    if value >= 1e6:
        return f"{value / 1e6:.1f}M"
    return f"{value / 1e3:.1f}k" if value < 1e4 else f"{value / 1e3:.0f}k"


def short_salary(raw: str | None) -> tuple[str | None, str | None]:
    """Salary in euros, and in its original currency when it was converted. A range is shown as "~" plus its midpoint.

    For example "$99.2K - $181.3K" becomes ("~€129k/year", "~$140k/year").
    """
    if raw is None:
        return None, None
    amounts = re.findall(r"([^\d\s,.\-–/]+)\s*([\d,.]+)\s*([KM]?)", raw)
    currency = amounts[0][0]
    values = [float(number.replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6}[unit] for _, number, unit in amounts]
    value = sum(values) / len(values)
    euros = value / PER_EURO[currency]
    # LinkedIn sometimes labels a monthly range as yearly: no full-time salary is under 10k euros a year.
    period = "month" if "/mo" in raw or euros < 1e4 else "year"
    approximate = "~" if len(values) > 1 else ""
    in_euros = f"{approximate}€{short_amount(euros)}/{period}"
    if currency == "€":
        return in_euros, None
    return in_euros, f"{approximate}{currency}{' ' if currency.isalpha() else ''}{short_amount(value)}/{period}"


def midpoint(text: str | None) -> str | None:
    """Replace a hand-written range such as "€4.4k-5k/month pre-tax" by "~" plus its midpoint."""
    match = re.search(r"([\d.]+)k-([\d.]+)k", text or "")
    if not match:
        return text
    middle = (float(match[1]) + float(match[2])) / 2 * 1e3
    return "~" + text.replace(match[0], short_amount(middle))


# Organization types, matched on the start of the lowercased organization name. Anything else is "Companies".
ORG_CATEGORIES: dict[str, tuple[str, ...]] = {
    "Legal Tech": (
        "doctrine", "harvey", "legora", "jus mundi", "tomorro", "mistral", "openai", "google deepmind", "hybridity", "rulemapping",
        "secjur", "septeo", "solve intelligence", "instaclause", "grubel", "helpcheck", "axelera ai", "nebius",
    ),
    "Institutions": (
        "esm - european stability", "european investment bank", "international committee of the red cross",
        "international fund for agricultural", "oecd", "world intellectual property", "the global fund",
    ),
    "Public sector": (
        "austrian agency", "autorité des marchés financiers", "bundesverwaltung", "chru ", "civils de la défense",
        "deutsche rentenversicherung", "eth zürich", "etat de vaud", "federal office", "fødevarestyrelsen", "grand paris aménagement",
        "hochschule", "kanton ", "luxembourg institute of science", "ministerie ", "provincie ", "syndicat des eaux", "university of",
        "universidad", "ville de", "cdg69", "publicjobs", "de lijn", "la gazette des communes", "alsace habitat", "forum réfugiés",
        "groupe sos", "udaf", "germans trias",
    ),
    "Law firms": (
        "a&o shearman", "arendt", "cms ", "cabinet klar", "deloitte legal", "dirkzwager", "fyr legal", "freshfields", "gide",
        "gleiss lutz", "greenberg traurig", "ictrecht", "liedekerke", "linklaters", "littler", "morgan, lewis", "osborne clarke",
        "pirola pennuto", "schoenherr", "schroeder & associés", "andersen in",
    ),
}


def org_category(organization: str, source: str) -> str:
    """Type of organization: Institutions, Legal Tech, Public sector, Law firms or Companies."""
    name = organization.lower()
    for category, prefixes in ORG_CATEGORIES.items():
        if name.startswith(prefixes):
            return category
    if source == "company hiring board":
        return "Legal Tech"
    return "Companies" if source == "LinkedIn" else "Institutions"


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
            contract = {"FullTime": "Full-time", "PartTime": "Part-time"}.get(contract, contract)
        else:
            title, location, url = posting["title"], posting["location"]["name"], posting["absolute_url"]
            description, salary, posted, contract = posting["content"], None, posting["updated_at"][:10], None
        if not is_relevant(title, location):
            continue
        jobs.append({
            "id": job_id(url), "title": title.strip(), "organization": company, "city": location, "country": None,
            "contract": contract, "salary": short_salary(salary)[0], "salary_original": short_salary(salary)[1], "salary_is_estimate": False, "deadline": None, "posted": posted, "url": url,
            "summary": excerpt(description), "requirements": None, "fit": 3,
            "fit_reason": "Legal Tech company", "source": "company hiring board",
        })
    return jobs


def load_linkedin(minimum_score: int = 2) -> list[dict]:
    rows = [row for path in sorted((ROOT / "tmp").glob("linkedin_raw*.json")) for row in json.loads(path.read_text())]
    jobs: dict[str, dict] = {}
    for row in rows:
        if not row.get("job_title") or not is_relevant(row["job_title"], row["job_location"] or ""):
            continue
        if row["job_seniority_level"] in ("Director", "Executive", "Internship"):
            continue
        score = fit_score(row["job_title"], row["job_summary"] or "", row["job_location"])
        if score < minimum_score:
            continue
        url = row["url"].split("?")[0]
        # The same role is often posted several times: keep one per title and company.
        jobs[f"{row['job_title'].lower()}|{row['company_name']}"] = {
            "id": job_id(url), "title": row["job_title"], "organization": row["company_name"], "city": row["job_location"],
            "country": None, "contract": " · ".join(part for part in (row["job_employment_type"], row["job_seniority_level"]) if part and part != "Not Applicable"),
            "salary": short_salary(row.get("job_base_pay_range"))[0], "salary_original": short_salary(row.get("job_base_pay_range"))[1], "salary_is_estimate": False, "deadline": None,
            "posted": row["job_posted_date"][:10] if row["job_posted_date"] else None, "url": url,
            "summary": excerpt(row["job_summary"] or ""), "requirements": None,
            "fit": min(5, 1 + score // 2), "fit_reason": None, "source": "LinkedIn",
        }
    return list(jobs.values())


def load_institutional() -> list[dict]:
    jobs = json.loads((ROOT / "tmp/institutional.json").read_text())
    return [
        {**job, "id": job_id(job["url"]), "posted": None, "salary": midpoint(job["salary"]), "salary_original": midpoint(job["salary_original"])}
        for job in jobs if job["fit"] >= 2
    ]


def main() -> None:
    jobs = load_institutional() + load_linkedin() + load_legaltech()
    unique = list({job["id"]: job for job in jobs}.values())
    for job in unique:
        job["category"] = org_category(job["organization"], job["source"])
    unique.sort(key=lambda job: -job["fit"])
    (ROOT / "jobs.json").write_text(json.dumps(unique, ensure_ascii=False, indent=1))
    print(f"{len(unique)} jobs written")


if __name__ == "__main__":
    main()
