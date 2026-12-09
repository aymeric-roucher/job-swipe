import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from build_jobs import is_relevant  # noqa: E402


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
