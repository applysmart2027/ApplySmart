import logging
from types import SimpleNamespace

from django.db import transaction

from applications import services as application_services
from resumes import services as resume_services

from . import repository
from .analysis import has_usable_text
from .domain import ComparisonResult, MatchStatus

logger = logging.getLogger(__name__)


class ComparisonValidationError(Exception):
    def __init__(self, field_errors):
        super().__init__(field_errors)
        self.field_errors = field_errors


class ComparisonNotFoundError(Exception):
    pass


class ComparisonInputUnavailable(Exception):
    """Carries a fixed, safe message for the student."""


def _owned_posting(student, posting_id):
    if not (posting_id.isascii() and posting_id.isdecimal()):
        return None
    return application_services.get_posting_details(student, posting_id)


def _confirmed_resume_text(student, resume_id):
    invalid_selection = 'Choose one of your resumes to compare.'
    if not (resume_id.isascii() and resume_id.isdecimal()):
        raise ComparisonInputUnavailable(invalid_selection)
    version_id = int(resume_id)
    if not 0 < version_id <= 2**63 - 1:
        raise ComparisonInputUnavailable(invalid_selection)

    # SCRUM-415 may arrive after this branch. Until then, reject the comparison explicitly.
    get_resume = getattr(resume_services, 'get_resume_for_matching', None)
    if get_resume is None:
        raise ComparisonInputUnavailable('Resume matching is temporarily unavailable.')

    try:
        content = get_resume(student, version_id)
    except resume_services.ResumeNotFoundError as error:
        raise ComparisonInputUnavailable(invalid_selection) from error
    except resume_services.ResumeNotConfirmedError as error:
        raise ComparisonInputUnavailable('Review and confirm the selected resume before comparing.') from error

    if not has_usable_text(content.text):
        raise ComparisonInputUnavailable('The selected resume has no readable text.')
    return content.text


def create_comparison(student, resume_id, job_posting_id):
    from .queue import enqueue_comparison

    resume_id = resume_id.strip()
    job_posting_id = job_posting_id.strip()
    errors = {}
    if not resume_id:
        errors['resumeId'] = 'Choose a resume to compare.'
    else:
        try:
            _confirmed_resume_text(student, resume_id)
        except ComparisonInputUnavailable as error:
            errors['resumeId'] = str(error)

    if not job_posting_id:
        errors['jobPostingId'] = 'Choose a job posting to compare.'
    else:
        posting = _owned_posting(student, job_posting_id)
        if posting is None:
            errors['jobPostingId'] = 'Choose one of your saved job postings to compare.'
        elif not has_usable_text(posting.posting_text):
            errors['jobPostingId'] = 'Choose a saved job posting that includes the posting text.'

    if errors:
        raise ComparisonValidationError(errors)

    saved = repository.save_queued_comparison(ComparisonResult(
        id=None,
        owner_id=student.id,
        resume_id=resume_id,
        job_posting_id=job_posting_id,
        status=MatchStatus.READY,
    ))

    def dispatch():
        try:
            enqueue_comparison(saved.id)
        except Exception as error:
            logger.error('Could not queue comparison %s (%s)', saved.id, type(error).__name__)
            repository.fail_queued_comparison(saved.id, 'The comparison could not be queued. Try again.')

    transaction.on_commit(dispatch)
    return saved


def get_comparison_result(student, comparison_id):
    result = repository.find_by_id(student, comparison_id)
    if result is None:
        raise ComparisonNotFoundError()
    return result


def retry_comparison(student, comparison_id):
    previous = get_comparison_result(student, comparison_id)
    if previous.status != MatchStatus.FAILED:
        return previous
    return create_comparison(student, previous.resume_id, previous.job_posting_id)


def get_comparison_texts(result):
    # Both public lookups use the authenticated owner ID saved on the comparison.
    student = SimpleNamespace(id=result.owner_id)
    posting = _owned_posting(student, result.job_posting_id)
    if posting is None or not has_usable_text(posting.posting_text):
        raise ComparisonInputUnavailable('The selected job posting text is unavailable.')

    return _confirmed_resume_text(student, result.resume_id), posting.posting_text
