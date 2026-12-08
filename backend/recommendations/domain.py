"""Plain Python only: this layer must not import Django (ADR-0006)."""

from dataclasses import dataclass, field
from datetime import date

class PreferenceValidationError(Exception):
    """Raised when a preference is invalid."""
    pass

# Store student recommendation preferences
@dataclass
class RecommendationPreferences:
    id: int | None
    student_id: int
    job_types: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    industries: list[str] = field(default_factory=list)
    experience_levels: list[str] = field(default_factory=list)

    # Validate preferences
    def validate(self):
        return True  # TODO: Implement validation logic

# Job posting from job api
@dataclass
class JobPosting:
    id: int
    title: str
    company: str
    location: str
    job_type: str
    industry: str
    experience_level: str
    description: str
    url: str

@dataclass(frozen=True)
class UpcomingDeadline:
    application_id: int
    job_title: str
    employer: str
    deadline: date


@dataclass(frozen=True)
class ProgressSummary:
    counts_by_stage: dict[str, int]
    response_rate: float
    upcoming_deadlines: list[UpcomingDeadline]


def calculate_progress(records, today):
    stages = {
        'Saved': 0,
        'Applied': 0,
        'Interview': 0,
        'Offer': 0,
        'Rejected': 0,
        'Withdrawn': 0,
    }

    for record in records:
        if record.status in stages:
            stages[record.status] += 1

    submitted = (
        stages['Applied']
        + stages['Interview']
        + stages['Offer']
        + stages['Rejected']
    )

    responses = (
        stages['Interview']
        + stages['Offer']
        + stages['Rejected']
    )

    response_rate = (
        round((responses / submitted) * 100, 1)
        if submitted
        else 0.0
    )

    upcoming_deadlines = [
        UpcomingDeadline(
            application_id=record.id,
            job_title=record.job_title,
            employer=record.employer,
            deadline=record.deadline,
        )
        for record in records
        if record.deadline is not None
        and record.deadline >= today
        and record.status not in ('Rejected', 'Withdrawn')
    ]

    upcoming_deadlines.sort(key=lambda item: item.deadline)

    return ProgressSummary(
        counts_by_stage=stages,
        response_rate=response_rate,
        upcoming_deadlines=upcoming_deadlines,
    )