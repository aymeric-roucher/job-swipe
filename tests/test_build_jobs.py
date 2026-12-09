import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from build_jobs import fit_score, is_relevant  # noqa: E402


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
