import logging
from datetime import UTC, datetime

from . import repository
from .domain import (
    NAME_REQUIRED,
    NO_TEXT_FOUND,
    PARSING_FAILED,
    RESUME_VERSION_LIMIT,
    ParseStatus,
    ResumeContent,
    ResumeFile,
    ResumeLimitReachedError,
    ResumeNotConfirmedError,
    ResumeNotFoundError,
    ResumeValidationError,
    ResumeVersion,
    has_readable_text,
    name_taken_message,
)
from .parsing import ResumeTextExtractor, SectionSplitter
from .storage import default_storage

logger = logging.getLogger(__name__)


def upload_resume(student, upload, storage=None, extractor=None, splitter=None):
    """Stores the file, parses it, and saves the version as Needs review or Failed.

    Raises ResumeLimitReachedError (extension 1.a) or ResumeValidationError (extension 2.a, or a
    missing or repeated version name). Either way nothing is stored. A file that is stored but
    can't be parsed, such as a scanned image with no text, is saved as Failed with the reason.
    """
    storage = storage or default_storage()
    if repository.count_for_owner(student) >= RESUME_VERSION_LIMIT:
        raise ResumeLimitReachedError()
    version_name = upload.version_name.strip()
    if not version_name:
        raise ResumeValidationError('version_name', NAME_REQUIRED)
    if repository.name_taken(student, version_name):
        raise ResumeValidationError('version_name', name_taken_message(version_name))

    file = ResumeFile.for_upload(upload)
    file.validate(upload.content)
    storage.save(file.storage_key, upload.content)
    version = ResumeVersion(
        id=None,
        owner_id=student.id,
        version_name=version_name,
        parse_status=ParseStatus.PROCESSING,
        is_primary=False,
        uploaded_at=datetime.now(UTC),
        file=file,
    )
    version = _parse(
        version, upload.content, extractor or ResumeTextExtractor(), splitter or SectionSplitter()
    )
    try:
        return repository.save(version)
    except Exception:
        # Without its version record nobody could ever reach the file, so don't keep it.
        storage.delete(file.storage_key)
        raise


def _parse(version, content, extractor, splitter):
    try:
        text = extractor.extract(content, version.file.file_type)
    except Exception:
        # pypdf raises many kinds of error for a damaged file; each means the same to the student.
        logger.warning('Could not read resume file %s', version.file.storage_key, exc_info=True)
        return version.mark_failed(PARSING_FAILED)
    if not has_readable_text(text):
        return version.mark_failed(NO_TEXT_FOUND)
    return version.mark_parsed(text, splitter.split(text))


def list_resume_versions(student):
    return repository.list_for_owner(student)


def get_resume_version(student, version_id):
    """Raises ResumeNotFoundError when there is no such version or another student owns it."""
    version = repository.get(version_id)
    if version is None or not version.is_owned_by(student):
        raise ResumeNotFoundError()
    return version


def open_resume_file(student, version_id, storage=None):
    """The version and the bytes of its file, for the student who owns it only."""
    version = get_resume_version(student, version_id)
    return version, (storage or default_storage()).open(version.file.storage_key)


def confirm_resume(student, version_id):
    """Raises ResumeNotFoundError, or ResumeNotReviewableError unless the version needs review."""
    return repository.save(get_resume_version(student, version_id).confirm())


def get_resume_for_matching(student, resume_id):
    """The text and skills of one of the student's confirmed resume versions, for Matching.

    Raises ResumeNotFoundError when the student has no such version, and ResumeNotConfirmedError
    until they confirm it: the use case sends only confirmed versions to resume matching.
    """
    version = get_resume_version(student, resume_id)
    if version.parse_status is not ParseStatus.CONFIRMED:
        raise ResumeNotConfirmedError()
    return ResumeContent(version.id, version.version_name, version.text, tuple(version.skills))
