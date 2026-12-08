"""Plain Python only: this layer must not import Django (ADR-0006)."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from urllib.parse import urlsplit

EMAIL = re.compile(r'[^\s@]+@[^\s@]+\.[^\s@]+')


class ApplicationStatus(Enum):
    SAVED = 'Saved'
    APPLIED = 'Applied'
    INTERVIEW = 'Interview'
    OFFER = 'Offer'
    REJECTED = 'Rejected'
    WITHDRAWN = 'Withdrawn'


@dataclass(frozen=True)
class Contact:
    """Both fields empty means the student recorded no contact."""

    name: str
    email: str


@dataclass(frozen=True)
class ApplicationDraft:
    """The form as the student sent it. A blank optional field is an empty string, not None."""

    job_title: str
    employer: str
    posting_url: str
    status: str
    deadline: date | None
    resume_id: str
    resume_name: str
    notes: str
    contact_name: str
    contact_email: str
    location: str
    posting_text: str
    skills: list[str]


class ApplicationValidationError(Exception):
    def __init__(self, field_errors):
        super().__init__(field_errors)
        self.field_errors = field_errors


@dataclass(frozen=True)
class ApplicationRecord:
    id: int | None
    owner_id: int
    job_title: str
    employer: str
    posting_url: str
    # One of the ApplicationStatus values; validate() rejects anything else.
    status: str
    deadline: date | None
    contact: Contact
    # Kept as the frontend sent them: resumes/ stores no resumes yet to look them up in.
    resume_id: str
    resume_name: str
    notes: str
    # Filled when the student imports a posting; Matching reads them through get_posting_details.
    location: str
    posting_text: str
    skills: list[str]

    # Same rules and messages as the frontend's validation.ts. Change both together.
    def validate(self):
        errors = {}
        if not self.job_title.strip():
            errors['job_title'] = 'Enter the job title.'
        if not self.employer.strip():
            errors['employer'] = 'Enter the employer.'
        if self.posting_url:
            url = urlsplit(self.posting_url)
            if url.scheme not in ('http', 'https') or not url.netloc:
                errors['posting_url'] = (
                    'Enter a full web address starting with https://, or leave this blank.'
                )
        if self.status not in ApplicationStatus:
            errors['status'] = 'Choose one of the listed statuses.'
        if self.contact.email and not EMAIL.fullmatch(self.contact.email):
            errors['contact_email'] = (
                'Enter an email address like name@example.com, or leave this blank.'
            )
        if errors:
            raise ApplicationValidationError(errors)


MAX_POSTING_LENGTH = 20_000

# A stand-in until matching publishes the shared skills list; switch to that list when it lands.
SKILLS = (
    'Python', 'Java', 'JavaScript', 'TypeScript', 'C#', 'C++', 'SQL', 'PostgreSQL', 'React',
    'Django', 'Node.js', 'HTML', 'CSS', 'AWS', 'Azure', 'Docker', 'Kubernetes', 'Terraform',
    'Linux', 'Git', 'Excel', 'Power BI', 'Tableau', 'Agile', 'Scrum',
)
DEADLINE_WORDS = ('deadline', 'apply by', 'apply before', 'closing', 'closes', 'advertised until')
DATE_FORMATS = ('%B %d, %Y', '%b %d, %Y', '%B %d %Y', '%b %d %Y', '%d %B %Y', '%Y-%m-%d')


class PostingExtractionError(Exception):
    """reason names the use case extension; message is what the student sees."""

    MESSAGES = {
        'empty': 'Paste the text of a job posting first.',
        'too long': f'This text is longer than {MAX_POSTING_LENGTH:,} characters. '
        'Paste only the job posting.',
        'no fields found': 'No job details were found in this text. Fill in the fields yourself.',
        'service unavailable': (
            "The posting can't be read right now. Try again, or fill in the fields yourself."
        ),
    }

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason
        self.message = self.MESSAGES[reason]


def check_posting_text(posting_text):
    if not posting_text.strip():
        raise PostingExtractionError('empty')
    if len(posting_text) > MAX_POSTING_LENGTH:
        raise PostingExtractionError('too long')


@dataclass(frozen=True)
class ExtractedPosting:
    """Fields found in a pasted posting. A field that was not found is '' or None."""

    job_title: str
    employer: str
    location: str
    deadline: date | None
    skills: list[str]

    @classmethod
    def from_entities(cls, posting_text, entities):
        """entities are Comprehend DetectEntities results: dicts with Type, Text and BeginOffset.

        Raises PostingExtractionError('no fields found') when the text holds no job details.
        """
        employer = _first_entity(entities, 'ORGANIZATION')
        location = _first_entity(entities, 'LOCATION')
        deadline = _deadline(posting_text, entities)
        skills = _skills(posting_text)
        # Any text has a first line, so a title alone is no sign that this is a job posting.
        if not (employer or location or deadline or skills):
            raise PostingExtractionError('no fields found')
        return cls(_job_title(posting_text), employer, location, deadline, skills)


def _first_entity(entities, entity_type):
    return next((e['Text'] for e in entities if e['Type'] == entity_type), '')


# Comprehend has no job title type, so the title is taken from the posting's opening line.
def _job_title(posting_text):
    first_line = posting_text.strip().splitlines()[0].strip()
    return first_line if len(first_line) <= 100 else ''


def _deadline(posting_text, entities):
    for entity in entities:
        if entity['Type'] != 'DATE':
            continue
        before = posting_text[max(0, entity['BeginOffset'] - 60) : entity['BeginOffset']].lower()
        if any(word in before for word in DEADLINE_WORDS):
            parsed = _parse_date(entity['Text'])
            if parsed:
                return parsed
    return None


def _parse_date(text):
    cleaned = re.sub(r'(\d)(st|nd|rd|th)\b', r'\1', text.replace('.', '')).strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, date_format).date()
        except ValueError:
            pass
    return None


def _skills(posting_text):
    # The lookarounds keep 'Java' out of 'JavaScript' and 'SQL' out of 'PostgreSQL'.
    return [
        skill
        for skill in SKILLS
        if re.search(rf'(?<![\w+#.]){re.escape(skill)}(?![\w+#])', posting_text, re.IGNORECASE)
    ]
