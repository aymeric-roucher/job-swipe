import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from build_jobs import fit_score, is_relevant, org_category, short_salary  # noqa: E402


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
        ("€30,000.00/yr - €40,000.00/yr", ("€30k-40k/year", None)),
        ("$99.2K - $181.3K", ("€91k-167k/year", "$99k-181k/year")),
        ("€3,559.06/mo - €5,339.33/mo", ("€3.6k-5.3k/month", None)),
        ("SEK\xa01,575,900 - SEK\xa01,854,000", ("€140k-165k/year", "SEK 1.6M-1.9M/year")),
        ("A$200K - A$250K", ("€121k-151k/year", "A$200k-250k/year")),
        ("€3,817.00/yr - €6,042.00/yr", ("€3.8k-6k/month", None)),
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
        ("Anthropic", "company hiring board", "Legal Tech"),
        ("Ville de Lyon", "LinkedIn", "Public sector"),
        ("CMS in Germany", "LinkedIn", "Law firms"),
        ("Amazon", "LinkedIn", "Companies"),
    ],
)
def test_org_category(organization: str, source: str, expected: str) -> None:
    assert org_category(organization, source) == expected
