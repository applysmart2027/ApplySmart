import os
from pathlib import Path

# Every value comes from the environment so the same image runs locally and on AWS.
SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
DEBUG = os.environ.get('DJANGO_DEBUG') == '1'
ALLOWED_HOSTS = [host for host in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',') if host]

# On AWS the browser uses HTTPS to CloudFront, but CloudFront reaches Django over HTTP.
# Django then cannot match the browser's https origin on its own, so it is listed here.
CSRF_TRUSTED_ORIGINS = [
    origin for origin in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if origin
]

# Marks the session and CSRF cookies Secure, so browsers only send them over HTTPS.
# Off for local Docker, which runs on plain HTTP.
SESSION_COOKIE_SECURE = os.environ.get('DJANGO_SECURE_COOKIES') == '1'
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.auth',
    'django.contrib.sessions',
    'accounts',
    'applications',
    'resumes',
    'matching',
    'recommendations',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
]

ROOT_URLCONF = 'applysmart.urls'
WSGI_APPLICATION = 'applysmart.wsgi.application'

# Every endpoint needs a signed-in student unless its view says otherwise.
# JSON only: the project has no templates for DRF's browsable API.
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework.authentication.SessionAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
}

# The variable names match the official postgres image, so one .env file configures both containers.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('POSTGRES_DB', 'applysmart'),
        'USER': os.environ.get('POSTGRES_USER', 'applysmart'),
        'PASSWORD': os.environ['POSTGRES_PASSWORD'],
        'HOST': os.environ.get('POSTGRES_HOST', 'localhost'),
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
    }
}

TIME_ZONE = 'America/Toronto'

# Uploaded resumes: 'local' keeps them in RESUME_FILES_DIR, 's3' in the private bucket
# RESUME_S3_BUCKET (ADR-0008). Either way only the resumes app reads them, for the owner.
RESUME_STORAGE = os.environ.get('RESUME_STORAGE', 'local')
if RESUME_STORAGE not in ('local', 's3'):
    raise ValueError(f"RESUME_STORAGE must be 'local' or 's3', not {RESUME_STORAGE!r}")
RESUME_FILES_DIR = os.environ.get(
    'RESUME_FILES_DIR', str(Path(__file__).resolve().parent.parent / 'resume_files')
)
RESUME_S3_BUCKET = os.environ['RESUME_S3_BUCKET'] if RESUME_STORAGE == 's3' else ''

MATCHING_QUEUE_BACKEND = os.environ.get('MATCHING_QUEUE_BACKEND', 'local')
MATCHING_SQS_QUEUE_URL = os.environ.get('MATCHING_SQS_QUEUE_URL', '')
MATCHING_AWS_REGION = os.environ.get('AWS_DEFAULT_REGION') or os.environ.get('AWS_REGION')
