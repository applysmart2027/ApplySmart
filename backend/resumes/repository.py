from dataclasses import replace

from django.db import transaction

from .domain import ParsedSection, ParseStatus, ResumeFile, ResumeVersion, SectionType
from .models import ParsedSectionModel, ResumeVersionModel


@transaction.atomic
def save(version):
    """Saves the version and replaces its parsed sections, all or nothing."""
    row = _to_model(version)
    row.save()
    ParsedSectionModel.objects.filter(resume_version=row).delete()
    ParsedSectionModel.objects.bulk_create(
        ParsedSectionModel(
            resume_version=row,
            section_type=section.section_type.value,
            text=section.text,
            edited_by_student=section.edited_by_student,
        )
        for section in version.sections
    )
    return replace(version, id=row.pk)


def get(version_id):
    """The version with that id, or None."""
    row = _with_sections().filter(pk=version_id).first()
    return _to_domain(row) if row else None


def list_for_owner(owner):
    rows = _with_sections().filter(owner_id=owner.id).order_by('id')
    return [_to_domain(row) for row in rows]


def count_for_owner(owner):
    return ResumeVersionModel.objects.filter(owner_id=owner.id).count()


def name_taken(owner, version_name):
    return ResumeVersionModel.objects.filter(
        owner_id=owner.id, version_name__iexact=version_name
    ).exists()


def _with_sections():
    return ResumeVersionModel.objects.prefetch_related('sections')


def _to_domain(row):
    sections = sorted(
        (
            ParsedSection(
                SectionType(section.section_type), section.text, section.edited_by_student
            )
            for section in row.sections.all()
        ),
        key=lambda section: list(SectionType).index(section.section_type),
    )
    return ResumeVersion(
        id=row.pk,
        owner_id=row.owner_id,
        version_name=row.version_name,
        parse_status=ParseStatus(row.parse_status),
        is_primary=row.is_primary,
        uploaded_at=row.uploaded_at,
        file=ResumeFile(
            file_name=row.file_name,
            file_type=row.file_type,
            size_bytes=row.size_bytes,
            storage_key=row.storage_key,
        ),
        text=row.text,
        sections=tuple(sections),
        failure_reason=row.failure_reason,
    )


def _to_model(version):
    return ResumeVersionModel(
        id=version.id,
        owner_id=version.owner_id,
        version_name=version.version_name,
        parse_status=version.parse_status.value,
        is_primary=version.is_primary,
        file_name=version.file.file_name,
        file_type=version.file.file_type,
        size_bytes=version.file.size_bytes,
        storage_key=version.file.storage_key,
        uploaded_at=version.uploaded_at,
        text=version.text,
        failure_reason=version.failure_reason,
    )
