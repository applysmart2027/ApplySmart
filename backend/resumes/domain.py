"""Plain Python only: this layer must not import Django (ADR-0006)."""

import io
import re
import zipfile
from dataclasses import dataclass, replace
from datetime import datetime
from enum import Enum
from uuid import uuid4

RESUME_VERSION_LIMIT = 10
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_FILE_TYPES = ('pdf', 'docx')

# Same wording as the frontend's uploadValidation.ts. Change both together.
NOT_PDF_OR_DOCX = 'This file is not a PDF or DOCX. Choose a different file.'
TOO_LARGE = 'This file is larger than 5 MB. Choose a smaller file.'
UNREADABLE = 'This file could not be read. Check that it opens, then choose it again.'
NAME_REQUIRED = 'Enter a version name.'
LIMIT_REACHED = (
    f'You already have {RESUME_VERSION_LIMIT} resume versions. '
    'Delete a version in My Resumes to upload another.'
)

# Why parsing failed, shown on the Review and Resolve screens. NO_TEXT_FOUND is the scanned-image
# case of use case extension 2.a: the file opens but has no text layer to read.
NO_TEXT_FOUND = (
    'No text could be read from this file. It may be a scanned image. '
    'Upload a PDF with selectable text.'
)
PARSING_FAILED = 'This file could not be parsed. Check that it opens, then upload it again.'
NOT_REVIEWABLE = 'Only a resume that needs review can be confirmed.'

# A file with fewer letters and digits than this has no real text layer, only stray marks.
MIN_TEXT_CHARACTERS = 20


def name_taken_message(name):
    return f'You already have a version named “{name}”.'


class ParseStatus(Enum):
    PROCESSING = 'Processing'
    NEEDS_REVIEW = 'Needs review'
    CONFIRMED = 'Confirmed'
    FAILED = 'Failed'


class SectionType(Enum):
    """The sections parsing sorts a resume into, in the order the review screen shows them."""

    CONTACT = 'Contact'
    SUMMARY = 'Summary'
    EDUCATION = 'Education'
    EXPERIENCE = 'Experience'
    SKILLS = 'Skills'
    PROJECTS = 'Projects'


class ResumeNotFoundError(Exception):
    """No version has that id, or it belongs to another student. Callers can't tell which."""


class ResumeNotReviewableError(Exception):
    def __init__(self):
        super().__init__(NOT_REVIEWABLE)


class ResumeNotConfirmedError(Exception):
    """Matching asked for a version the student has not confirmed yet."""


class ResumeValidationError(Exception):
    """The upload breaks a rule. field is 'file' or 'version_name'; nothing has been stored."""

    def __init__(self, field, reason):
        super().__init__(reason)
        self.field = field
        self.reason = reason


class ResumeLimitReachedError(Exception):
    def __init__(self, limit=RESUME_VERSION_LIMIT):
        super().__init__(LIMIT_REACHED)
        self.limit = limit


@dataclass(frozen=True)
class ResumeUpload:
    """The upload as the request carried it. content stops just past MAX_UPLOAD_BYTES."""

    file_name: str
    content_type: str
    size_bytes: int
    content: bytes
    version_name: str


@dataclass(frozen=True)
class ResumeFile:
    file_name: str  # as the student named it; shown to them, never used as a path
    file_type: str  # the lower-case extension, without the dot
    size_bytes: int
    storage_key: str  # where FileStorage keeps the bytes

    @classmethod
    def for_upload(cls, upload):
        extension = upload.file_name.rpartition('.')[2].lower() if '.' in upload.file_name else ''
        # A random key: the student's file name never reaches the file system.
        return cls(upload.file_name, extension, upload.size_bytes, f'{uuid4().hex}.{extension}')

    def validate(self, content):
        """Raises ResumeValidationError for use case extension 2.a."""
        if self.file_type not in ALLOWED_FILE_TYPES:
            raise ResumeValidationError('file', NOT_PDF_OR_DOCX)
        if self.size_bytes > MAX_UPLOAD_BYTES:
            raise ResumeValidationError('file', TOO_LARGE)
        # The extension is only the student's claim; the content must match it.
        readable = _is_pdf(content) if self.file_type == 'pdf' else _is_docx(content)
        if not readable:
            raise ResumeValidationError('file', UNREADABLE)


@dataclass(frozen=True)
class ParsedSection:
    section_type: SectionType
    text: str  # the lines under the section's heading, without the heading itself
    edited_by_student: bool = False

    def items(self):
        """The section's text as a list, one item per comma, bullet or line, each listed once."""
        items = []
        for line in self.text.splitlines():
            # "Languages: Python, Java" lists Python and Java; the label is not an item.
            _, _, line = line.rpartition(':') if _LABEL.match(line) else ('', '', line)
            for item in _ITEM_SEPARATORS.split(line):
                # A trailing full stop ends a sentence; a leading one is part of ".NET".
                item = item.strip().lstrip('-*–').rstrip('.').strip()
                if item and item.lower() not in (seen.lower() for seen in items):
                    items.append(item)
        return items


@dataclass(frozen=True)
class ResumeVersion:
    id: int | None
    owner_id: int
    version_name: str
    parse_status: ParseStatus
    is_primary: bool
    uploaded_at: datetime
    file: ResumeFile
    text: str = ''  # everything read from the file, including sections parsing did not sort
    sections: tuple[ParsedSection, ...] = ()
    failure_reason: str = ''  # empty unless parse_status is FAILED

    def is_owned_by(self, student):
        return student is not None and self.owner_id == student.id

    # Parsing ends in exactly one of these two, and each starts from Processing.
    def mark_parsed(self, text, sections):
        self._require(ParseStatus.PROCESSING)
        return replace(
            self, parse_status=ParseStatus.NEEDS_REVIEW, text=text, sections=tuple(sections)
        )

    def mark_failed(self, reason):
        self._require(ParseStatus.PROCESSING)
        return replace(self, parse_status=ParseStatus.FAILED, failure_reason=reason)

    def confirm(self):
        """The student checked the parsed sections. Raises ResumeNotReviewableError otherwise."""
        if self.parse_status is not ParseStatus.NEEDS_REVIEW:
            raise ResumeNotReviewableError()
        return replace(self, parse_status=ParseStatus.CONFIRMED)

    def section(self, section_type):
        """The parsed section of that type, or None when parsing found no such section."""
        return next((s for s in self.sections if s.section_type is section_type), None)

    @property
    def skills(self):
        skills = self.section(SectionType.SKILLS)
        return skills.items() if skills else []

    def _require(self, status):
        if self.parse_status is not status:
            raise ValueError(f'A {self.parse_status.value} version cannot change that way.')


@dataclass(frozen=True)
class ResumeContent:
    """What the Matching subsystem reads from a confirmed resume version."""

    id: int
    version_name: str
    text: str
    skills: tuple[str, ...]


def has_readable_text(text):
    """False for a file with no text layer, such as a scanned image (use case extension 2.a)."""
    return sum(character.isalnum() for character in text) >= MIN_TEXT_CHARACTERS


# A line that starts with a short label and a colon, such as "Frameworks: React, Django".
_LABEL = re.compile(r'^[^:,]{1,30}:')
_ITEM_SEPARATORS = re.compile(r'[,;|•·▪●◦]|\s[-–]\s')


def _is_pdf(content):
    return content.startswith(b'%PDF-')


def _is_docx(content):
    # A DOCX file is a zip package whose main part is word/document.xml.
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as package:
            return 'word/document.xml' in package.namelist()
    except zipfile.BadZipFile:
        return False
