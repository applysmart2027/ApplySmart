import os

from django.core.wsgi import get_wsgi_application

# Gunicorn loads this module on AWS; runserver finds it through WSGI_APPLICATION.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'applysmart.settings')

application = get_wsgi_application()
