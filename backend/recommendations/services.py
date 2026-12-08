from datetime import date
from .domain import RecommendationPreferences, calculate_progress
from applications import services as applications
from . import repository

# Get saved recommendation preferences for a student
def get_preferences(student_id):
    preferences = repository.find_by_student_id(student_id)
    #students without saved preferences will have default preferences
    if preferences is None:
        preferences = RecommendationPreferences(
            id=None,
            student_id=student_id,
            job_types=[],
            locations=[],
            industries=[],
            experience_levels=[],
        )
    return preferences

# Save recommendation preferences for a student
def save_preferences(
        student_id,
        job_types=None,
        locations=None,
        industries=None,
        experience_levels=None,
):
    preferences = RecommendationPreferences(
        id=None,
        student_id=student_id,
        job_types=job_types or [],
        locations=locations or [],
        industries=industries or [],
        experience_levels=experience_levels or [],
    )
    preferences.validate()
    return repository.save(preferences)

# Get job recommendations for a student based on their preferences
def get_recommendations(student_id, job_api_client):
    preferences = get_preferences(student_id)
    return job_api_client.search_jobs(preferences=preferences)

#Get selected job details by job ID
def get_job_details(job_id, job_api_client):
    return job_api_client.get_job_by_id(job_id)

# Get application progress for a student
def get_progress(student, today=None):
    records = applications.list_application_records(student)

    return calculate_progress(
        records,
        today or date.today(),
    )