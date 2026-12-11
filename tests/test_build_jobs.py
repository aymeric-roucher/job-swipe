import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from build_jobs import contract_type, fit_score, is_relevant, locate, place_of, midpoint, org_category, short_salary  # noqa: E402


@pytest.mark.parametrize(
    ("title", "location", "expected"),
    [
        ("Associate Legal Officer", "The Hague, Netherlands", True),
        ("Legal Engineer, Law Firms", "Paris", True),
        ("Juriste droit international H/F", "Lyon, Auvergne-Rhône-Alpes, France", True),
        ("Legal Engineer", "New York City", False),
        ("Legal Engineer", "London", True),
        ("Associate Legal Engineer", "San Francisco", True),
        ("Forward Deployed Lawyer", "Palo Alto, CA", True),
        ("Senior Legal Counsel", "Brussels, Belgium", False),
        ("Head of Legal", "Paris", False),
        ("Legal Engineer (Immigration)", "Remote - US", False),
        ("Software Engineer - Privacy & Compliance", "San Francisco", False),
        ("Legal Intake Specialist (Bilingual)", "Paris", False),
        ("Executive Assistant", "Geneva, Switzerland", False),
        ("Legal Secretary", "Luxembourg", False),
        ("Stagiaire juriste", "Paris, France", False),
        ("Account Executive - SMB (law/corporate)", "Paris", False),
    ],
)
def test_is_relevant(title: str, location: str, expected: bool) -> None:
    assert is_relevant(title, location) is expected


@pytest.mark.parametrize(
    ("better", "worse"),
    [
        (("Associate Legal Officer", "Support international criminal law and extradition requests, human rights.", "The Hague, Netherlands"),
         ("Legal Counsel", "Negotiate commercial contracts and M&A transactions.", "Ghent, Belgium")),
        (("Legal Engineer", "Legal AI platform for lawyers.", "Paris, France"),
         ("Legal Counsel Real Estate", "Real estate leases and tax.", "Paris, France")),
        (("Juriste droit européen", "Droit de l'Union européenne, protection des données.", "Strasbourg, France"),
         ("Juriste droit des affaires", "Droit des sociétés, contrats commerciaux.", "Nantes, France")),
    ],
)
def test_fit_score_ranks_target_roles_higher(better: tuple[str, str, str], worse: tuple[str, str, str]) -> None:
    assert fit_score(*better) > fit_score(*worse)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("€30,000.00/yr - €40,000.00/yr", ("~€2.9k/month", None)),
        ("€50,000.00/yr", ("€4.2k/month", None)),
        ("$99.2K - $181.3K", ("~€10.7k/month", "~$11.7k/month")),
        ("€3,559.06/mo - €5,339.33/mo", ("~€4.4k/month", None)),
        ("SEK\xa01,575,900 - SEK\xa01,854,000", ("~€12.7k/month", "~SEK 143k/month")),
        ("€3,817.00/yr - €6,042.00/yr", ("~€4.9k/month", None)),
        (None, (None, None)),
    ],
)
def test_short_salary(raw: str | None, expected: tuple[str | None, str | None]) -> None:
    assert short_salary(raw) == expected


@pytest.mark.parametrize(
    ("organization", "source", "expected"),
    [
        ("OECD - OCDE", "LinkedIn", "Institutions"),
        ("European Central Bank", "ECB careers", "Institutions"),
        ("Legora", "Legora careers", "Legal Tech"),
        ("Harvey", "LinkedIn", "Legal Tech"),
        ("Ville de Lyon", "LinkedIn", "Public sector"),
        ("CMS in Germany", "LinkedIn", "Law firms"),
        ("Amazon", "LinkedIn", "Companies"),
        ("Hays", "LinkedIn", "Recruiters"),
        ("Vialegis - Legal Staffing Solutions", "LinkedIn", "Recruiters"),
        ("UBS", "LinkedIn", "Finance"),
        ("EY", "LinkedIn", "Law firms"),
        ("SIG", "LinkedIn", "Public sector"),
        ("beLab", "LinkedIn", "Legal Tech"),
        ("Helsing", "company hiring board", "Companies"),
        ("Anthropic", "company hiring board", "Companies"),
    ],
)
def test_org_category(organization: str, source: str, expected: str) -> None:
    assert org_category(organization, source) == expected


def test_org_category_uses_the_title_for_unknown_organizations() -> None:
    assert org_category("Silvernova GmbH", "LinkedIn", "Legal Engineer (Jurist:in) – Legal AI Scaleup") == "Legal Tech"
    assert org_category("Amazon", "LinkedIn", "Associate Corporate Counsel") == "Companies"


@pytest.mark.parametrize(
    ("text", "expected"),
    [("€4.4k-5k/month pre-tax", "~€4.7k/month pre-tax"), ("$9k-10k/month", "~$9.5k/month"), ("€6k/month, tax-exempt", "€6k/month, tax-exempt"), (None, None)],
)
def test_midpoint(text: str | None, expected: str | None) -> None:
    assert midpoint(text) == expected


@pytest.mark.parametrize(
    ("city", "country", "expected"),
    [
        ("Geneva, Geneva, Switzerland", None, ("Geneva", "Switzerland")),
        ("Betzdorf, Grevenmacher, Luxembourg", None, ("Betzdorf", "Luxembourg")),
        ("Innere Stadt, Vienna, Austria", None, ("Vienna", "Austria")),
        ("Courbevoie, Île-de-France, France", None, ("Paris", "France")),
        ("Neuilly-sur-Seine", "France", ("Paris", "France")),
        ("Courbevoie", "France", ("Paris", "France")),
        ("Brussels Metropolitan Area", None, ("Brussels", "Belgium")),
        ("San Francisco, CA | New York City, NY", None, ("San Francisco", "United States")),
        ("Vienna, VA", None, ("Vienna", "United States")),
        ("Stockholm HQ", None, ("Stockholm", "Sweden")),
        ("Flemish Region, Belgium", None, (None, "Belgium")),
        ("Germany", None, (None, "Germany")),
        ("Pristina", "Kosovo", ("Pristina", "Kosovo")),
        ("Frankfurt am Main", "Germany", ("Frankfurt", "Germany")),
    ],
)
def test_locate(city: str, country: str | None, expected: tuple[str | None, str]) -> None:
    assert locate(city, country) == expected


@pytest.mark.parametrize(
    ("title", "contract", "expected"),
    [
        ("Legal Counsel", "Full-time · Mid-Senior level", "Full-time"),
        ("Legal Engineer", "Permanent", "Permanent"),
        ("Compliance Officer – CDD 3 à 6 mois", "Full-time", "Fixed-term"),
        ("Associate Legal Officer, P2", "P-2, fixed-term", "Fixed-term"),
        ("Legal Counsel (Maternity Leave Cover)", "Contract · Associate", "Fixed-term"),
        ("Traineeships in Banking Supervision", "Paid traineeship, 6 to 12 months", "Traineeship"),
        ("Juriste droit foncier à 80%", "Part-time", "Part-time"),
        ("Legal Counsel", None, "Not stated"),
    ],
)
def test_contract_type(title: str, contract: str | None, expected: str) -> None:
    assert contract_type(title, contract) == expected


@pytest.mark.parametrize(
    ("city", "country", "expected"),
    [("Paris", "France", "Paris"), ("Ghent", "Belgium", "Other"), (None, "Germany", "Other"), ("Palo Alto", "United States", "Bay Area"),
     ("Vienna", "United States", "Other"), ("Bratislava", "Slovakia", "Bratislava")],
)
def test_place_of(city: str | None, country: str, expected: str) -> None:
    assert place_of(city, country) == expected
