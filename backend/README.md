# ApplySmart backend

The Django project that will serve ApplySmart's data to the React frontend. Today it holds the project settings, sign-in in `accounts/`, saving and listing application records and reading job details from pasted postings in `applications/`, uploading and listing resume versions in `resumes/`, a health endpoint, and one empty app for each other subsystem. Docker Compose runs it with a PostgreSQL 18 database.

## Apps

Each app is one subsystem from ADR-0006. The root README lists who owns each one.

| App | Responsible for |
|---|---|
| `accounts/` | Sign-in, sign-out and the signed-in student that the other apps work for |
| `applications/` | A student's application records |
| `resumes/` | Resume files, versions and parsing |
| `matching/` | Comparing a resume with a job posting: match score, covered and missing requirements |
| `recommendations/` | Job recommendations, progress analytics and follow-up reminders |

Work only in your own app. To use another app's data, call a function in its `services.py` and agree with its owner what it returns; never import its models or repository.

## Endpoints

| Request | Answer |
|---|---|
| `GET /api/health/` | 200 and `{"status": "ok"}` |
| `GET /api/session/` | 200 and the signed-in student as `{"id", "name", "email"}`, or 403 when nobody is signed in. It also sets the `csrftoken` cookie |
| `POST /api/session/` with `{"username", "password"}` | 200, the student, and a session cookie. 400 when a field is missing or the username or password is wrong |
| `DELETE /api/session/` | 204, and the student is signed out |
| `GET /api/applications/` | 200 and the signed-in student's application records, oldest first |
| `POST /api/applications/` with a record | 201 and the saved record with its `id`. 400 with one message per invalid field, keyed by the JSON field name |
| `POST /api/applications/import-posting/` with `{"postingText"}` | 200 and the fields found in the posting: `{"jobTitle", "employer", "location", "deadline", "skills"}`, with `""` or `[]` for any not found. Nothing is saved. 400 when the text is empty or over 20,000 characters, 422 when no job details are found, 503 when the extraction service can't be reached. Each error is `{"detail": message}` |
| `GET /api/resumes/` | 200 and the signed-in student's resume versions, oldest first |
| `POST /api/resumes/` as multipart form data with `file` and `versionName` | 201 and the new version, marked `Processing`. 400 with `{"file": reason}` or `{"versionName": reason}`. 409 with `{"detail": reason}` when the student already has 10 versions |

Every endpoint needs a signed-in student unless its view sets `permission_classes = [AllowAny]`; `REST_FRAMEWORK` in `settings.py` makes that the default. A browser request that changes data (POST, PUT, PATCH, DELETE) must send the value of the `csrftoken` cookie in an `X-CSRFToken` header, or Django answers 403.

An application record is JSON with these fields. The API adds `id` to the records it returns. The rules and error messages match the frontend's `validation.ts`.

| Field | Accepts |
|---|---|
| `jobTitle`, `employer` | Any text; required |
| `postingUrl` | A web address starting with `http://` or `https://`, or an empty string |
| `status` | `Saved`, `Applied`, `Interview`, `Offer`, `Rejected` or `Withdrawn` |
| `deadline` | A date like `2026-11-30`, or an empty string |
| `contactEmail` | An address like `name@example.com`, or an empty string |
| `contactName`, `notes`, `resumeId`, `resumeName`, `location`, `postingText` | Any text, or an empty string |
| `skills` | A list of strings, or an empty list |

`location`, `postingText` and `skills` are filled when the student imports a posting. The Matching app reads them with `get_posting_details(student, record_id)` from `applications/services.py`, which returns the student's own record or `None`.

A resume upload is accepted when the file is a PDF or DOCX of 5 MB or less whose content matches its type (a PDF starts with `%PDF-`; a DOCX is a zip holding `word/document.xml`), the version name is not blank or already used by that student (ignoring case), and the student has fewer than 10 versions. A refused upload stores nothing. The rules and messages are in `resumes/domain.py` and match the frontend's `uploadValidation.ts`.

Resume files are kept by `resumes/storage.py` in the folder `RESUME_FILES_DIR`, under a random name, never the name the student uploaded. No URL serves that folder, so a file is reachable only through the `resumes` app, which answers each student about their own versions only.

To know which student a request is for, call `current_student(request)` from `accounts/services.py`. It returns a `Student` with `id`, `name` and `email`, or `None` when nobody is signed in.

## Sample students

There is no registration. `docker compose up` runs `python manage.py seed_students`, which creates two students if they do not exist yet:

| Username | Name |
|---|---|
| `maya.okafor` | Maya Okafor |
| `daniel.reyes` | Daniel Reyes |

Both use the password `applysmart-demo`. Running the command again changes nothing.

## Where code goes

Every app has the same five files, one per layer of ADR-0006.

| File | Put here | Example in `applications/` |
|---|---|---|
| `api.py` | HTTP endpoints: read the request, call a service, return JSON | `POST /api/applications/` |
| `services.py` | One function per use case. It checks the student may do this and coordinates the work | `create_application_record(student, draft)` |
| `domain.py` | Business rules in plain Python, with no Django imports | "Job title is required" |
| `repository.py` | Functions that save and load through the models and return domain objects | `save(record)` |
| `models.py` | Database tables as Django models | `ApplicationRecordModel` |

`api.py` calls `services.py`. `services.py` calls `domain.py` and `repository.py`. `repository.py` uses `models.py` and builds objects from `domain.py`. `domain.py` imports none of the other four.

An app that calls an outside service keeps that call in one extra file, so tests can pass the service a test double. `applications/comprehend.py` is the only code that calls Amazon Comprehend, and `resumes/storage.py` is the only code that stores resume files. `applications/posting_rules.py` finds the same kinds of details with patterns and is what the import uses today.

## Common changes

| Change | Where |
|---|---|
| Fix or add a business rule | `domain.py` in your app |
| Add a field to a table | `models.py`, then run `python manage.py makemigrations <app>` and commit the new file in `<app>/migrations/` |
| Add an endpoint | The view in `api.py`, and its path in `applysmart/urls.py` |

## Run with Docker

Docker runs the backend and a PostgreSQL 18 database together, so you do not need Python or PostgreSQL on your machine. You need Docker Desktop with Docker Compose. These commands were run with Docker Desktop on Windows.

From the repository root, copy the example settings once, then start both containers:

```bash
cp .env.example .env
docker compose up --build
```

In PowerShell, the copy command is `Copy-Item .env.example .env`. The backend applies the migrations, creates the sample students, and then serves on port 8000. Open http://localhost:8000/api/health/ to see `{"status": "ok"}`. While the frontend dev server runs, the same endpoint answers at http://localhost:5173/api/health/, because Vite forwards `/api/` to port 8000.

Run the tests in a second terminal:

```bash
docker compose run --rm backend python manage.py test
```

Any other Django command runs the same way: `docker compose run --rm backend python manage.py <command>`. Code changes in `backend/` reload without a rebuild; after a change to `requirements.txt`, start again with `docker compose up --build`.

`docker compose down` stops the containers and keeps the database and the uploaded resumes. `docker compose down -v` also deletes both.

## Run without Docker

You need Python 3.13 and a PostgreSQL server. The tests create and drop their own database, so the database user needs permission to create databases. Without a server, only `check` works. These commands were run on Python 3.13.18 with PostgreSQL 16 on Linux:

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DJANGO_SECRET_KEY=dev-only POSTGRES_PASSWORD=<database password>
python manage.py check
python manage.py test
```

`check` prints `System check identified no issues (0 silenced).` and `test` ends with `OK`.

The same steps in Windows PowerShell, not yet tested:

```powershell
cd backend
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DJANGO_SECRET_KEY = "dev-only"; $env:POSTGRES_PASSWORD = "<database password>"
python manage.py check
python manage.py test
```

Put the tests for your app in `<app>/tests.py`, as `accounts/tests.py` does. The health endpoint test is in `applysmart/tests.py`.

## Settings

`applysmart/settings.py` reads every value from environment variables. Django stops with a `KeyError` when a required one is missing. With Docker, the values come from `.env`, and `compose.yaml` sets `POSTGRES_HOST` to `db`.

| Variable | Required | Default |
|---|---|---|
| `DJANGO_SECRET_KEY` | Yes | |
| `POSTGRES_PASSWORD` | Yes | |
| `DJANGO_DEBUG` | No | Off; set `1` to turn on |
| `DJANGO_ALLOWED_HOSTS` | No | Empty; a comma-separated list |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | No | Empty; a comma-separated list of full origins such as `https://example.cloudfront.net`. Needed on AWS, where Django sees HTTP but the browser uses HTTPS |
| `DJANGO_SECURE_COOKIES` | No | Off; set `1` to send the session and CSRF cookies over HTTPS only, as on AWS |
| `POSTGRES_DB` | No | `applysmart` |
| `POSTGRES_USER` | No | `applysmart` |
| `POSTGRES_HOST` | No | `localhost` |
| `POSTGRES_PORT` | No | `5432` |
| `RESUME_FILES_DIR` | No | `backend/resume_files/`, which git ignores. `compose.yaml` sets `/data/resumes`, a Docker volume |
| `AWS_PROFILE` | No | `compose.yaml` sets `applysmart` and shares your `.aws` folder with the container |

Importing a posting does not call AWS today (see Known limitations). `ComprehendClient` would use the `applysmart` profile, so to try it in Docker sign in first with `aws login --profile applysmart`.

## Django commands

| Command | What it does |
|---|---|
| `python manage.py check` | Finds mistakes in settings and models without running anything |
| `python manage.py test` | Runs every test in files whose name starts with `test` |
| `python manage.py makemigrations <app>` | Writes a migration file for model changes in that app |
| `python manage.py migrate` | Applies migrations to the database |
| `python manage.py runserver` | Starts the development server on port 8000 |
| `python manage.py seed_students` | Creates the sample students that do not exist yet |

`python -m applications.measure_extraction design` (or `held-out`) runs the job posting import over one folder of 15 sample postings in `applications/samples/` and prints how many fields it got right. It is plain Python and needs no database. [docs/evaluation/import-job-posting-accuracy.md](../docs/evaluation/import-job-posting-accuracy.md) explains the results.

## Known limitations

- Only `accounts/`, `applications/` and `resumes/` have code. `matching/` and `recommendations/` are empty.
- Application records can be created and listed, not changed or deleted.
- `resumeId` and `resumeName` are stored as the frontend sends them. Nothing checks them against the student's resume versions yet.
- Resume versions can be uploaded and listed, not renamed, made primary, replaced or deleted, and no endpoint returns a stored file.
- Uploaded resumes are not parsed: every version stays `Processing`. Text extraction, sorting into sections and the scanned-image check from use case extension 2.a come with parsing.
- Files are stored on local disk. Private S3 storage on AWS (ADR-0008) needs a second `FileStorage` class.
- The ApplySmart AWS account's service control policy denies Amazon Comprehend, so importing a posting uses the patterns in `applications/posting_rules.py` instead: a `Company:` or `Location:` line, a name before "is hiring" or after "Join", the line after Job Bank's "Posted on ... by", any "City, Province", and dates. The job title is the posting's first line, and skills come from a short list in `applications/domain.py`. They were measured only on Job Bank postings; other sites' layouts may need more patterns.
- There is no registration, password reset or account page. The sample students are the only accounts.
