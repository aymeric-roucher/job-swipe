"""Merge the raw job sources in tmp/ into jobs.json, the file read by the swipe page."""
import hashlib
import html
import json
import re
from pathlib import Path

from models import BOARD_POSTINGS, AshbyPosting, BoardRow, CardText, Contact, GreenhousePosting, InstitutionalVacancy, Job, LeverPosting, LinkedInPosting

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
    return f"{value / 1e3:.1f}k" if value < 1e5 else f"{value / 1e3:.0f}k"


def short_salary(raw: str | None) -> tuple[str | None, str | None]:
    """Monthly salary in euros, and in its original currency when it was converted. A range becomes "~" plus its midpoint.

    For example "$99.2K - $181.3K" (per year) becomes ("~€10.7k/month", "~$11.7k/month").
    """
    if raw is None:
        return None, None
    amounts = re.findall(r"([^\d\s,.\-–/]+)\s*([\d,.]+)\s*([KM]?)", raw)
    currency = amounts[0][0]
    values = [float(number.replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6}[unit] for _, number, unit in amounts]
    value = sum(values) / len(values)
    # A figure is yearly unless marked monthly. LinkedIn sometimes labels a monthly range as yearly:
    # no full-time salary is under 10k euros a year.
    if "/mo" not in raw and value / PER_EURO[currency] >= 1e4:
        value /= 12
    approximate = "~" if len(values) > 1 else ""
    in_euros = f"{approximate}€{short_amount(value / PER_EURO[currency])}/month"
    if currency == "€":
        return in_euros, None
    return in_euros, f"{approximate}{currency}{' ' if currency.isalpha() else ''}{short_amount(value)}/month"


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
        "doctrine", "harvey", "legora", "jus mundi", "tomorro", "hybridity", "rulemapping",
        "secjur", "septeo", "solve intelligence", "instaclause", "grubel", "helpcheck",
        "belab", "silvernova", "silima", "struck",
    ),
    # General Artificial Intelligence and technology companies found on hiring boards, which default to Legal Tech.
    "Companies": ("mistral", "openai", "anthropic", "google deepmind", "helsing", "axelera ai", "nebius", "dust"),
    "Institutions": (
        "esm - european stability", "european investment bank", "international committee of the red cross",
        "international fund for agricultural", "oecd", "world intellectual property", "the global fund",
    ),
    "Public sector": (
        "austrian agency", "autorité des marchés financiers", "bundesverwaltung", "chru ", "civils de la défense",
        "deutsche rentenversicherung", "eth zürich", "etat de vaud", "federal office", "fødevarestyrelsen", "grand paris aménagement",
        "hochschule", "kanton ", "luxembourg institute of science", "ministerie ", "provincie ", "syndicat des eaux", "university of",
        "universidad", "ville de", "cdg69", "publicjobs", "de lijn", "la gazette des communes", "alsace habitat", "forum réfugiés",
        "groupe sos", "udaf", "germans trias", "fednot", "cm - christelijke mutualiteit", "i-mens", "ao foundation", "sig ",
    ),
    "Law firms": (
        "a&o shearman", "arendt", "cms ", "cabinet klar", "deloitte legal", "dirkzwager", "fyr legal", "freshfields", "gide",
        "gleiss lutz", "greenberg traurig", "ictrecht", "liedekerke", "linklaters", "littler", "morgan, lewis", "osborne clarke",
        "pirola pennuto", "schoenherr", "schroeder & associés", "andersen in", "deloitte ", "ey ", "pkf attest", "vgd ",
    ),
    "Recruiters": (
        "abl recruitment", "aeneas", "anderson wise", "angove partners", "atorus executive", "austin bright", "axl spa",
        "b-recruited", "chess recruitment", "flex suisse", "gruppo proper", "hays", "jobster", "kingfisher recruitment",
        "lexton stanley", "lhh", "michael page", "morgan philips", "randstad", "select hr", "taylor root", "vialegis",
        "vivid resourcing", "winmatch", "youconnect", "eiffel", "empiric", "brandmr",
    ),
    "Finance": (
        "airwallex", "apex group", "arag ", "argenta", "avega", "axa ", "banca ifis", "bcge", "belasko", "bny ", "bybit",
        "capital fund management", "coinbase", "coni+partner", "corpay", "de vereende", "ebury", "generali", "hsbc",
        "julius baer", "keytrade", "lloyds bank", "munich re", "oddo bhf", "p&v group", "peaks", "pictet", "pluxee", "ramp ",
        "riverty", "rothschild", "satispay", "swissquote", "tokio marine", "ubp ", "ubs ", "unipol", "xb luxembourg",
        "ārya banque",
    ),
}


def org_category(organization: str, source: str, title: str = "") -> str:
    """Type of organization: Institutions, Legal Tech, Public sector, Law firms, Finance, Recruiters or Companies.

    An organization that is not in the lists counts as Legal Tech when the job title itself is a Legal Tech role.
    """
    name = organization.lower() + " "  # so that a short name such as "ey " only matches the whole word
    for category, prefixes in ORG_CATEGORIES.items():
        if name.startswith(prefixes):
            return category
    if source == "company hiring board":
        return "Legal Tech"
    if source != "LinkedIn":
        return "Institutions"
    return "Legal Tech" if re.search(r"legal engineer|legal ?tech|legal (ai|ia)\b", title, re.I) else "Companies"


COUNTRIES: set[str] = {
    "France", "Luxembourg", "Netherlands", "Belgium", "Switzerland", "Germany", "Italy", "Austria", "Spain", "Sweden", "Ireland",
    "Denmark", "United Kingdom", "United States", "Estonia", "Poland", "Czechia", "Slovakia", "Finland", "Norway", "Portugal",
}
CITIES: dict[str, tuple[str, str]] = {
    name.lower(): (name, country)
    for country, names in {
        "France": ("Paris", "Lyon", "Strasbourg"), "Switzerland": ("Geneva", "Lausanne", "Zurich", "Basel", "Bern"),
        "Belgium": ("Brussels",), "Netherlands": ("The Hague", "Amsterdam", "Rotterdam"), "Luxembourg": ("Luxembourg",),
        "Austria": ("Vienna",), "Germany": ("Munich", "Berlin", "Frankfurt", "Hamburg", "Cologne", "Bonn"),
        "Sweden": ("Stockholm",), "Denmark": ("Copenhagen",), "Spain": ("Madrid", "Valencia", "Barcelona"), "Italy": ("Milan", "Rome"),
        "United Kingdom": ("London", "Edinburgh", "Manchester"), "Ireland": ("Dublin",), "Estonia": ("Tallinn",),
        "Poland": ("Warsaw",), "Czechia": ("Prague",), "Finland": ("Helsinki",), "Slovakia": ("Bratislava", "Kosice"),
        "United States": ("San Francisco", "Palo Alto", "San Mateo", "Mountain View", "Oakland", "San Jose", "New York"),
    }.items()
    for name in names
}


PARIS_SUBURBS = ("Courbevoie", "Neuilly-sur-Seine", "La Défense", "Levallois-Perret", "Puteaux", "Boulogne-Billancourt", "Issy-les-Moulineaux")


def locate(city: str | None, country: str | None = None) -> tuple[str | None, str]:
    """Normalized (city, country) of a free-text location such as "Geneva, Geneva, Switzerland" or "Stockholm HQ"."""
    text = re.split(r"[|;]", city or "")[0].strip()  # several locations: keep the first
    parts = [part.strip() for part in text.split(",")]
    if re.fullmatch(r"[A-Z]{2}|California", parts[-1]) and len(parts) > 1:  # "Vienna, VA": a state of the United States
        return parts[0], "United States"
    if len(parts) >= 3 and parts[1] == "Île-de-France" or parts[0] in PARIS_SUBURBS:  # the Paris suburbs count as Paris
        return "Paris", "France"
    if len(parts) >= 3 and parts[-1] in COUNTRIES:  # LinkedIn's "City, Region, Country"; a district when the region is a city
        return CITIES[parts[1].lower()][0] if parts[1].lower() in CITIES and parts[0] != parts[1] else parts[0], parts[-1]
    known = [CITIES[name] for name in sorted(CITIES, key=lambda name: text.lower().find(name)) if name in text.lower()]
    if known:
        return known[0]
    if parts[-1] in COUNTRIES:  # "Flemish Region, Belgium" or "Germany": no city
        return None, parts[-1]
    return text or None, country or "Other"


CONTRACT_TYPES: dict[str, str] = {
    "Traineeship": r"trainee|intern\b|internship|\bstage\b|stagiaire|praktik|referendar",
    "Fixed-term": r"fixed|temporary|\bcontract\b|\bcdd\b|maternity|parental|until|\d+ (to \d+ )?(years?|months?|monate|mois)|"
                  r"secondment|befristet|defined duration|interim|roster|contract agent|temporary agent",
    "Permanent": r"permanent|open-ended|\bcdi\b|unbefristet",
    "Part-time": r"part-time|teilzeit|\b[5-8]0 ?%",
    "Full-time": r"full-time",
}


def contract_type(title: str, contract: str | None) -> str:
    """Kind of contract read from the title and the contract text. "Full-time" means full-time with no stated duration."""
    text = f"{title} {contract or ''}"
    return next((kind for kind, pattern in CONTRACT_TYPES.items() if re.search(pattern, text, re.I)), "Not stated")


BAY_AREA: set[str] = {"San Francisco", "Palo Alto", "San Mateo", "Mountain View", "Oakland", "San Jose"}


def place_of(city: str | None, country: str) -> str:
    """Entry of the location filter: a main city, "Bay Area", or "Other" (minor towns are grouped per country)."""
    if country == "United States" and city in BAY_AREA:
        return "Bay Area"
    return city if city and CITIES.get(city.lower()) == (city, country) else "Other"


# Jobs posted by a recruiter, filed under the type of the real employer as described in the posting (by job id).
# A recruiter posting that is not listed here stays under "Recruiters".
RECRUITER_DESTINATIONS: dict[str, list[str]] = {
    "Institutions": ["f7ba0480f0c9"],
    "Legal Tech": ["fd9dabf672f8"],
    "Law firms": ["6725c66a232e", "c0756bf80cde", "b3cd3bf83c01", "0d74548c8a33", "72e57f47acc4"],
    "Public sector": [
        "67d81128de35", "3ff9188b34f9", "b6b6c68f221b", "a438366703b0", "74040a832a54", "0dccb2095058", "4f04f81dc2da",
        "93bbc4c94d4c", "c97d1d26dec9", "a4ccafad3d35", "5aabe9b08b8c", "e2c51aa50ffc", "f93c31692c86", "a3867be0b91f",
        "6d33d60df593",
    ],
    "Finance": [
        "6e46de01379c", "2c268ff62fa2", "e548cceb85d8", "d384743a5413", "ba41ca2e3ef1", "eb2a62b1d43a", "f75ea5627829",
        "b44bb8c51141", "b28f34932050", "a0a105f614d4", "900ea514f4b1",
    ],
    "Companies": [
        "82047e726466", "d50a78be460c", "d11bce2a383d", "cf0549f04efe", "eae304f1ba28", "370766dd2add", "1a4adddb1b5b",
        "c55d83f6be46", "1b7298adf5ed", "16d8a3f1694a", "f569c1be4b38", "915a0029c32b",
    ],
}
DESTINATION_OF: dict[str, str] = {job: category for category, jobs in RECRUITER_DESTINATIONS.items() for job in jobs}


def job_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def excerpt(text: str, length: int = 420) -> str:
    """First sentences of a description, cut at a sentence end before `length` characters."""
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()
    if len(text) <= length:
        return text
    cut = text[:length]
    return cut[: cut.rfind(". ") + 1] if ". " in cut else cut.rsplit(" ", 1)[0] + "…"


def board_job(company: str, posting: LeverPosting | AshbyPosting | GreenhousePosting) -> Job | None:
    """Card of a company hiring board posting, or None when the posting is not relevant."""
    salary, posted = None, None
    match posting:
        case LeverPosting():
            title, location, url = posting.text, posting.categories.location, posting.hostedUrl
            description, contract = posting.descriptionPlain, posting.categories.commitment
        case AshbyPosting():
            title, location, url = posting.title, posting.location, posting.jobUrl
            description, posted = posting.descriptionPlain, posting.publishedAt[:10]
            salary = posting.compensation.scrapeableCompensationSalarySummary
            contract = {"FullTime": "Full-time", "PartTime": "Part-time"}.get(posting.employmentType, posting.employmentType)
        case GreenhousePosting():
            title, location, url = posting.title, posting.location.name, posting.absolute_url
            description, posted, contract = posting.content, posting.updated_at[:10], None
    if not is_relevant(title, location):
        return None
    source = "company hiring board"
    in_euros, original = short_salary(salary)
    return Job(
        id=job_id(url), title=title.strip(), organization=company, category=org_category(company, source),
        city=locate(location)[0], country=locate(location)[1], place=place_of(*locate(location)),
        contract=contract, contract_type=contract_type(title, contract), salary=in_euros, salary_original=original, posted=posted, url=url, summary=excerpt(description),
        fit=3, fit_reason="Legal Tech company", source=source,
    )


def load_legaltech() -> list[Job]:
    rows = [BoardRow.model_validate(row) for row in json.loads((ROOT / "tmp/legaltech_raw.json").read_text())]
    jobs = [board_job(row.company, BOARD_POSTINGS[row.board].model_validate(row.posting)) for row in rows]
    return [job for job in jobs if job]


def load_linkedin(minimum_score: int = 2) -> list[Job]:
    rows = [row for path in sorted((ROOT / "tmp").glob("linkedin_raw*.json")) for row in json.loads(path.read_text())]
    jobs: dict[str, Job] = {}
    for row in rows:
        if not row.get("job_title"):  # Bright Data returns an error row for a search without result
            continue
        posting = LinkedInPosting.model_validate(row)
        if not is_relevant(posting.job_title, posting.job_location or ""):
            continue
        if posting.job_seniority_level in ("Director", "Executive", "Internship"):
            continue
        score = fit_score(posting.job_title, posting.job_summary or "", posting.job_location)
        if score < minimum_score:
            continue
        url = posting.url.split("?")[0]
        in_euros, original = short_salary(posting.job_base_pay_range)
        levels = (posting.job_employment_type, posting.job_seniority_level)
        # The same role is often posted several times: keep one per title and company.
        jobs[f"{posting.job_title.lower()}|{posting.company_name}"] = Job(
            id=job_id(url), title=posting.job_title, organization=posting.company_name,
            category=org_category(posting.company_name, "LinkedIn", posting.job_title),
            city=locate(posting.job_location)[0], country=locate(posting.job_location)[1],
            place=place_of(*locate(posting.job_location)),
            contract=" · ".join(level for level in levels if level and level != "Not Applicable"),
            contract_type=contract_type(posting.job_title, posting.job_employment_type),
            salary=in_euros, salary_original=original, posted=posting.job_posted_date[:10] if posting.job_posted_date else None,
            url=url, summary=excerpt(posting.job_summary or ""), fit=min(5, 1 + score // 2), source="LinkedIn",
        )
    return list(jobs.values())


def load_institutional() -> list[Job]:
    """Vacancies collected by hand or by agents on the organizations' own career pages (tmp/institutional*.json)."""
    rows = [row for path in sorted((ROOT / "tmp").glob("institutional*.json")) for row in json.loads(path.read_text())]
    jobs: list[Job] = []
    for vacancy in map(InstitutionalVacancy.model_validate, rows):
        if vacancy.fit < 2:
            continue
        city, country = locate(vacancy.city, vacancy.country)
        jobs.append(Job(
            **vacancy.model_dump(exclude={"salary", "salary_original", "category", "city", "country"}), id=job_id(vacancy.url),
            category=vacancy.category or org_category(vacancy.organization, vacancy.source), city=city, country=country, place=place_of(city, country),
            contract_type=contract_type(vacancy.title, vacancy.contract),
            salary=midpoint(vacancy.salary), salary_original=midpoint(vacancy.salary_original),
        ))
    return jobs


# Venture-backed companies left out because their valuation stagnates: no round since June 2025 that raised the
# valuation by at least 50% (listed companies: share price not up 50%), or a down round. Checked on 2026-12-11.
STAGNATING: frozenset[str] = frozenset({
    "Palantir", "Scale AI", "Perplexity", "H Company", "Luminance", "Everlaw", "Ontra", "Eudia", "Jus Mundi", "Tomorro",
    "Legartis", "SECJUR", "helpcheck", "Consilio", "Qonto", "OneTrust", "AMBOSS", "Mirakl", "Riot", "commercetools", "Booking.com",
})


def main() -> None:
    jobs = [job for job in load_institutional() + load_linkedin() + load_legaltech() if job.organization not in STAGNATING]
    # The highlight of each card: a few words on where the candidate's background matches the posting, written by
    # reading each posting against the resume (tmp/labels_*.json, job id -> label or null). No label, no highlight.
    labels: dict[str, str | None] = {}
    for path in sorted((ROOT / "tmp").glob("labels_*.json")):
        labels |= json.loads(path.read_text())
    # One card per posting, and per title at an organization and city (the same job found through two sources).
    by_id = {job.id: job for job in jobs}.values()
    by_title = {(job.title.lower().strip(), job.organization, job.city): job for job in reversed(list(by_id))}.values()
    unique = sorted(by_title, key=lambda job: -job.fit)
    # Card texts rewritten from the full posting, replacing the raw excerpt, where available.
    texts: dict[str, CardText] = {}
    for path in sorted((ROOT / "tmp").glob("summaries_*.json")):
        texts |= {job_id_: CardText.model_validate(text) for job_id_, text in json.loads(path.read_text()).items()}
    contacts: dict[str, list[Contact]] = {}
    for path in sorted((ROOT / "tmp").glob("contacts_*.json")):
        contacts |= {job_id_: [Contact.model_validate(person) for person in people] for job_id_, people in json.loads(path.read_text()).items()}
    assert contacts.keys() <= {job.id for job in unique}, "contacts for unknown jobs"
    for job in unique:
        job.fit_reason = labels.get(job.id)
        job.contacts = contacts.get(job.id, [])
        if job.category == "Recruiters" and job.id in DESTINATION_OF:
            job.category = DESTINATION_OF[job.id]
        if job.id in texts:
            job.summary, job.requirements = texts[job.id].summary, texts[job.id].requirements
    (ROOT / "jobs.json").write_text(json.dumps([job.model_dump() for job in unique], ensure_ascii=False, indent=1))
    print(f"{len(unique)} jobs written")


if __name__ == "__main__":
    main()
