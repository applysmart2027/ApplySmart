FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Production start-up. compose.yaml overrides it with runserver for local development.
EXPOSE 8000
CMD ["gunicorn", "applysmart.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
