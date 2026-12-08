from dataclasses import replace
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .domain import (
    ComparisonResult,
    MatchStatus,
    Qualification,
    QualificationGap,
    QualificationMatch,
    QualificationPriority,
)
from .models import ComparisonModel


# Saves a new comparison waiting to be processed
def save_queued_comparison(result):
    row = ComparisonModel.objects.create(
        owner_id=result.owner_id,
        resume_id=result.resume_id,
        job_posting_id=result.job_posting_id,
        status=MatchStatus.QUEUED.value,
        result_data={},
        failure_reason='',
    )

    return replace(
        result,
        id=row.pk,
        status=MatchStatus.QUEUED,
    )


# Finds a comparison belonging to the signed-in student
def find_by_id(student, comparison_id):
    try:
        row = ComparisonModel.objects.get(
            pk=comparison_id,
            owner_id=student.id,
        )
    except ComparisonModel.DoesNotExist:
        return None

    return _to_domain(row)


@transaction.atomic
def claim_comparison(comparison_id, lease_seconds):
    """Return the current status and acquire a claim only for queued or abandoned work."""
    row = ComparisonModel.objects.select_for_update().filter(pk=comparison_id).first()
    if row is None:
        return None, None

    expired = row.updated_at <= timezone.now() - timedelta(seconds=lease_seconds)
    if row.status == MatchStatus.QUEUED.value or (row.status == MatchStatus.PROCESSING.value and expired):
        row.status = MatchStatus.PROCESSING.value
        row.save(update_fields=['status', 'updated_at'])
        return _to_domain(row), row.updated_at
    return _to_domain(row), None


def finish_comparison(result, claim):
    # A worker whose lease was reclaimed cannot overwrite a newer attempt's result.
    return bool(ComparisonModel.objects.filter(
        pk=result.id, status=MatchStatus.PROCESSING.value, updated_at=claim,
    ).update(
        status=result.status.value,
        result_data=_result_to_json(result) if result.status == MatchStatus.COMPLETED else {},
        failure_reason=result.failure_reason,
        updated_at=timezone.now(),
    ))


def fail_queued_comparison(comparison_id, reason):
    ComparisonModel.objects.filter(pk=comparison_id, status=MatchStatus.QUEUED.value).update(
        status=MatchStatus.FAILED.value, failure_reason=reason, updated_at=timezone.now(),
    )


# Converts a database row into a domain object
def _to_domain(row):
    matches = [
        _match_from_json(item)
        for item in row.result_data.get('matchedQualifications', [])
    ]

    gaps = [
        _gap_from_json(item)
        for item in row.result_data.get('qualificationGaps', [])
    ]

    return ComparisonResult(
        id=row.pk,
        owner_id=row.owner_id,
        resume_id=row.resume_id,
        job_posting_id=row.job_posting_id,
        status=MatchStatus(row.status),
        matched_qualifications=matches,
        qualification_gaps=gaps,
        failure_reason=row.failure_reason,
        fit_score=row.result_data.get('fitScore'),
    )


# Converts completed results into JSON for PostgreSQL
def _result_to_json(result):
    return {
        'fitScore': result.fit_score,
        'matchedQualifications': [
            _match_to_json(match)
            for match in result.matched_qualifications
        ],
        'qualificationGaps': [
            _gap_to_json(gap)
            for gap in result.qualification_gaps
        ],
    }


def _qualification_to_json(qualification):
    return {
        'id': qualification.id,
        'title': qualification.title,
        'priority': qualification.priority.value,
        'jobEvidence': qualification.job_evidence,
    }


def _qualification_from_json(data):
    return Qualification(
        id=data['id'],
        title=data['title'],
        priority=QualificationPriority(data['priority']),
        job_evidence=data['jobEvidence'],
    )


def _match_to_json(match):
    return {
        'qualification': _qualification_to_json(match.qualification),
        'resumeEvidence': match.resume_evidence,
    }


def _match_from_json(data):
    return QualificationMatch(
        qualification=_qualification_from_json(data['qualification']),
        resume_evidence=data['resumeEvidence'],
    )


def _gap_to_json(gap):
    return {
        'qualification': _qualification_to_json(gap.qualification),
        'reason': gap.reason,
    }


def _gap_from_json(data):
    return QualificationGap(
        qualification=_qualification_from_json(data['qualification']),
        reason=data['reason'],
    )
