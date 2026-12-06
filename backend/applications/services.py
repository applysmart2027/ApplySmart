from . import repository
from .domain import ApplicationRecord, Contact, ExtractedPosting, check_posting_text
from .posting_rules import PostingRulesClient


def create_application_record(student, draft):
    """Raises ApplicationValidationError, with one message per field, if a rule fails."""
    record = _build_record(student, draft)
    record.validate()
    return repository.save(record)


def list_application_records(student):
    return repository.list_for_owner(student)


def get_posting_details(student, record_id):
    """The student's own record, with its posting text and skills, or None for anyone else's."""
    return repository.get_for_owner(student, record_id)


def import_job_posting(posting_text, client=PostingRulesClient()):
    """Raises PostingExtractionError with the reason of the use case extension that applies."""
    check_posting_text(posting_text)
    entities = client.detect_entities(posting_text)
    return ExtractedPosting.from_entities(posting_text, entities)


def _build_record(student, draft):
    return ApplicationRecord(
        id=None,
        owner_id=student.id,
        job_title=draft.job_title,
        employer=draft.employer,
        posting_url=draft.posting_url,
        status=draft.status,
        deadline=draft.deadline,
        contact=Contact(draft.contact_name, draft.contact_email),
        resume_id=draft.resume_id,
        resume_name=draft.resume_name,
        notes=draft.notes,
        location=draft.location,
        posting_text=draft.posting_text,
        skills=draft.skills,
    )
