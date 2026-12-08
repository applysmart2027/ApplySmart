import logging
from dataclasses import replace

from django.db import DatabaseError

from . import repository, services
from .analysis import analyze_comparison
from .domain import MatchStatus

logger = logging.getLogger(__name__)


def process_comparison(comparison_id, lease_seconds):
    """Return whether the queue may acknowledge this delivery."""
    result, claim = repository.claim_comparison(comparison_id, lease_seconds)
    if result is None:
        return True
    if claim is None:
        return result.status in (MatchStatus.COMPLETED, MatchStatus.FAILED)

    try:
        analysis = analyze_comparison(*services.get_comparison_texts(result))
        final = replace(
            result,
            status=MatchStatus.COMPLETED,
            matched_qualifications=analysis.matched_qualifications,
            qualification_gaps=analysis.qualification_gaps,
            fit_score=analysis.fit_score,
        )
    except services.ComparisonInputUnavailable as error:
        final = replace(result, status=MatchStatus.FAILED, failure_reason=str(error))
    except DatabaseError:
        # Leave the message for redelivery if the database is unavailable.
        raise
    except Exception as error:
        logger.error('Could not process comparison %s (%s)', comparison_id, type(error).__name__)
        final = replace(
            result, status=MatchStatus.FAILED, failure_reason='Comparison could not be completed.',
        )

    return repository.finish_comparison(final, claim)
