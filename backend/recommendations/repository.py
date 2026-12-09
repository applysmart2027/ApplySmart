from dataclasses import replace

from .domain import RecommendationPreferences
from .models import RecommendationPreferencesModel


def find_by_student_id(student_id):
    row = RecommendationPreferencesModel.objects.filter(student_id=student_id).first()
    return _to_domain(row) if row else None


def save(preferences):
    row, _ = RecommendationPreferencesModel.objects.update_or_create(
        student_id=preferences.student_id,
        defaults={
            'job_types': preferences.job_types,
            'locations': preferences.locations,
            'industries': preferences.industries,
            'experience_levels': preferences.experience_levels,
        },
    )
    return replace(preferences, id=row.pk)


def _to_domain(row):
    return RecommendationPreferences(
        id=row.pk,
        student_id=row.student_id,
        job_types=row.job_types,
        locations=row.locations,
        industries=row.industries,
        experience_levels=row.experience_levels,
    )