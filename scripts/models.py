"""Data structures: the raw postings of each source, and the job card read by the swipe page."""
from typing import Literal

from pydantic import BaseModel


Category = Literal["Institutions", "Legal Tech", "Public sector", "Law firms", "Finance", "Recruiters", "Companies"]


ContractType = Literal["Permanent", "Full-time", "Fixed-term", "Part-time", "Traineeship", "Not stated"]


class Contact(BaseModel):
    """Someone worth contacting to learn more about a posting (tmp/contacts_*.json, job id -> contacts)."""

    name: str
    role: str
    organization: str
    profile_url: str | None
    why: str
    source_url: str | None


class Job(BaseModel):
    """One card of the swipe page, as written to jobs.json."""

    id: str
    title: str
    organization: str
    category: Category
    city: str | None
    country: str
    place: str  # the city when it is a main city, else "Other": the entry of the location filter
    contract: str | None
    contract_type: ContractType
    salary: str | None  # in euros, for example "~€35k/year"
    salary_original: str | None  # same amount in the posting's currency, when it was converted
    salary_is_estimate: bool = False
    deadline: str | None = None  # YYYY-MM-DD
    posted: str | None = None  # YYYY-MM-DD
    url: str
    summary: str
    requirements: str | None = None
    fit: int  # 1 to 5
    fit_reason: str | None = None
    contacts: list[Contact] = []
    source: str


class InstitutionalVacancy(BaseModel):
    """A vacancy verified by hand on an institution's career page (tmp/institutional.json)."""

    title: str
    organization: str
    category: Category | None = None  # when absent, deduced from the organization name
    city: str | None
    country: str | None
    contract: str | None
    salary: str | None
    salary_original: str | None = None
    salary_is_estimate: bool
    deadline: str | None
    url: str
    summary: str
    requirements: str | None
    fit: int
    fit_reason: str | None
    source: str


class LinkedInSearch(BaseModel):
    """One input of the Bright Data LinkedIn jobs keyword discovery."""

    location: str
    keyword: str
    country: str
    time_range: str = "Past month"
    job_type: str = ""
    experience_level: str = ""
    remote: str = ""
    company: str = ""


class LinkedInPosting(BaseModel):
    """A posting returned by the Bright Data LinkedIn jobs dataset."""

    url: str
    job_title: str
    company_name: str
    job_location: str | None
    job_summary: str | None
    job_seniority_level: str | None
    job_employment_type: str | None
    job_base_pay_range: str | None = None
    job_posted_date: str | None


class LeverCategories(BaseModel):
    location: str
    commitment: str | None = None


class LeverPosting(BaseModel):
    text: str
    categories: LeverCategories
    hostedUrl: str
    descriptionPlain: str


class AshbyCompensation(BaseModel):
    scrapeableCompensationSalarySummary: str | None = None


class AshbyPosting(BaseModel):
    title: str
    location: str
    jobUrl: str
    descriptionPlain: str
    publishedAt: str
    employmentType: str
    compensation: AshbyCompensation


class GreenhouseLocation(BaseModel):
    name: str


class GreenhousePosting(BaseModel):
    title: str
    location: GreenhouseLocation
    absolute_url: str
    content: str
    updated_at: str


Board = Literal["lever", "ashby", "greenhouse"]
BOARD_POSTINGS: dict[Board, type[LeverPosting] | type[AshbyPosting] | type[GreenhousePosting]] = {
    "lever": LeverPosting,
    "ashby": AshbyPosting,
    "greenhouse": GreenhousePosting,
}


class BoardRow(BaseModel):
    """A raw posting fetched from a company hiring board (tmp/legaltech_raw.json)."""

    company: str
    board: Board
    posting: dict


class CardText(BaseModel):
    """Rewritten texts of a card, replacing the raw excerpt of a posting (tmp/summaries_*.json, by job id)."""

    summary: str
    requirements: str | None
