# ApplySmart backend

The Django project serves ApplySmart's React frontend. It handles project settings, sign-in in `accounts/`, saved applications and posting import in `applications/`, resume parsing and confirmation in `resumes/`, resume-to-posting comparisons in `matching/`, and recommendations and application progress in `recommendations/`. Docker Compose runs it with a PostgreSQL 18 database.

## Apps

Each app is one subsystem from ADR-0006. The root README lists who owns each one.

| App                | Responsible for                                                                      |
| ------------------ | ------------------------------------------------------------------------------------ |
| `accounts/`        | Sign-in, sign-out and the signed-in student that the other apps work for             |
| `applications/`    | A student's application records                                                      |
| `resumes/`         | Resume files, versions and parsing                                                   |
| `matching/`        | Comparing a resume with a job posting: match score, covered and missing requirements |
| `recommendations/` | Job recommendations, progress analytics and follow-up reminders                      |

Work only in your own app. To use another app's data, call a function in its `services.py` and agree with its owner what it returns; never import its models or repository.

## Endpoints

| Request                                                                   | Answer                                                                                                                                                                                                                                                                                                                                       |
| ------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/health/`                                                        | 200 and `{"status": "ok"}`                                                                                                                                                                                                                                                                                                                   |
| `GET /api/session/`                                                       | 200 and the signed-in student as `{"id", "name", "email"}`, or 403 when nobody is signed in. It also sets the `csrftoken` cookie                                                                                                                                                                                                             |
| `POST /api/session/` with `{"username", "password"}`                      | 200, the student, and a session cookie. 400 when a field is missing or the username or password is wrong                                                                                                                                                                                                                                     |
| `DELETE /api/session/`                                                    | 204, and the student is signed out                                                                                                                                                                                                                                                                                                           |
| `GET /api/applications/`                                                  | 200 and the signed-in student's application records, oldest first                                                                                                                                                                                                                                                                            |
| `POST /api/applications/` with a record                                   | 201 and the saved record with its `id`. 400 with one message per invalid field, keyed by the JSON field name                                                                                                                                                                                                                                 |
| `POST /api/applications/import-posting/` with `{"postingText"}`           | 200 and the fields found in the posting: `{"jobTitle", "employer", "location", "deadline", "skills"}`, with `""` or `[]` for any not found. Nothing is saved. 400 when the text is empty or over 20,000 characters, 422 when no job details are found, 503 when the extraction service can't be reached. Each error is `{"detail": message}` |
| `GET /api/resumes/`                                                       | 200 and the signed-in student's resume versions, oldest first                                                                                                                                                                                                                                                                                |
| `POST /api/resumes/` as multipart form data with `file` and `versionName` | 201 and the new version, parsed: `Needs review`, or `Failed` with a `failureReason`. 400 with `{"file": reason}` or `{"versionName": reason}`. 409 with `{"detail": reason}` when the student already has 10 versions                                                                                                                        |
| `GET /api/resumes/<id>/`                                                  | 200 and the version with its parsed `sections` and `skills`. 404 with `{"detail": "Resume not found."}` when the version doesn't exist or belongs to another student                                                                                                                                                                         |
| `GET /api/resumes/<id>/file/`                                             | 200 and the uploaded file: a PDF opens in the page, a DOCX downloads. 404 as above                                                                                                                                                                                                                                                           |
| `POST /api/resumes/<id>/confirm/`                                         | 200 and the version, now `Confirmed`. 404 as above. 409 with `{"detail": reason}` unless the version is `Needs review`                                                                                                                                                                                                                       |
| `POST /api/matching/comparisons/` with `{"resumeId", "jobPostingId"}`     | 202 and the queued comparison. 400 with selection errors keyed by field name                                                                                                                                                                                                                                                                 |
| `GET /api/matching/comparisons/<id>/`                                     | 200 and the owner's status, evidence, gaps, and numeric `fitScore` when available. 404 when the result is unavailable to the student                                                                                                                                                                                                         |
| `POST /api/matching/comparisons/<id>/retry/`                              | 202 and a new comparison for an owned failed attempt, or the existing comparison for any other status. 400 when the original selections are unavailable. 404 when the attempt is unavailable to the student                                                                                                                                  |
| `GET /api/recommendations/preferences/`                                   | 200 and the signed-in student's saved preferences, or empty lists when no preferences have been saved                                                                                                                                                                                                                                        |
| `POST /api/recommendations/preferences/`                                  | 200 and the saved preferences. 400 when the submitted data is invalid                                                                                                                                                                                                                                                                        |
| `GET /api/recommendations/progress/`                                      | 200 and the signed-in student's progress summary with `countsByStage`, `responseRate` and `upcomingDeadlines`                                                                                                                                                                                                                                |

Every endpoint needs a signed-in student unless its view sets `permission_classes = [AllowAny]`; `REST_FRAMEWORK` in `settings.py` makes that the default. A browser request that changes data (POST, PUT, PATCH, DELETE) must send the value of the `csrftoken` cookie in an `X-CSRFToken` header, or Django answers 403.

An application record is JSON with these fields. The API adds `id` to the records it returns. The rules and error messages match the frontend's `validation.ts`.

| Field                                                                       | Accepts                                                                 |
| --------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| `jobTitle`, `employer`                                                      | Any text; required                                                      |
| `postingUrl`                                                                | A web address starting with `http://` or `https://`, or an empty string |
| `status`                                                                    | `Saved`, `Applied`, `Interview`, `Offer`, `Rejected` or `Withdrawn`     |
| `deadline`                                                                  | A date like `2026-11-30`, or an empty string                            |
| `contactEmail`                                                              | An address like `name@example.com`, or an empty string                  |
| `contactName`, `notes`, `resumeId`, `resumeName`, `location`, `postingText` | Any text, or an empty string                                            |
| `skills`                                                                    | A list of strings, or an empty list                                     |

`location`, `postingText` and `skills` are filled when the student imports a posting. The Matching app reads them with `get_posting_details(student, record_id)` from `applications/services.py`, which returns the student's own record or `None`.

A resume upload is accepted when the file is a PDF or DOCX of 5 MB or less whose content matches its type (a PDF starts with `%PDF-`; a DOCX is a zip holding `word/document.xml`), the version name is not blank or already used by that student (ignoring case), and the student has fewer than 10 versions. A refused upload stores nothing. The rules and messages are in `resumes/domain.py` and match the frontend's `uploadValidation.ts`.

A resume version is JSON with `id`, `versionName`, `parseStatus`, `isPrimary`, `uploaded` (a date like `2026-12-07`), `fileType` (`pdf` or `docx`), `parseAttempts` (always 1 until Retry is built), `failureReason` (empty unless `Failed`), `sections` and `skills`. `sections` always has the keys `Contact`, `Summary`, `Education`, `Experience`, `Skills` and `Projects`, each holding the text read under that heading, or an empty string when parsing didn't find it. `skills` lists the Skills section one item per comma, bullet or line, each once.

### Parsing

The upload parses the file before it answers, as the Upload Resume collaboration shows: `ResumeTextExtractor` in `resumes/parsing.py` reads the text (pypdf for a PDF, the document XML for a DOCX), `SectionSplitter` sorts the lines into sections by their headings, and the version moves from `Processing` to `Needs review`, or to `Failed` when:

- the file has fewer than 20 letters and digits of text, such as a scanned image with no text layer. The reason is `NO_TEXT_FOUND` in `resumes/domain.py`, the use case's extension 2.a: "No text could be read from this file. It may be a scanned image. Upload a PDF with selectable text."
- the file can't be opened, such as a damaged PDF. The reason is `PARSING_FAILED`.

A failed version keeps its file, so the student can resolve it. Lines before the first heading are the contact details. The headings the splitter knows are listed in `HEADINGS` in `resumes/parsing.py`; a heading such as Certifications, Awards or Languages ends the section above it without starting one the review screen shows. The full text, including those lines, is kept on the version for matching.

Confirming is the last step of Review Parsed Resume: only a `Needs review` version can be confirmed, and only a confirmed version is available to matching.

### For the Matching subsystem

Call `get_resume_for_matching(student, resume_id)` from `resumes/services.py`. It returns a `ResumeContent` with `id`, `version_name`, `text` (everything read from the file) and `skills` (a tuple of strings). It raises `ResumeNotFoundError` when the student has no version with that id, and `ResumeNotConfirmedError` until the student confirms it. Both are in `resumes/domain.py`.

### Section accuracy

`python manage.py measure_section_accuracy` parses the 10 sample resumes in `resumes/samples/` and compares each one's sections with the JSON file of the same name. It prints Markdown tables; `docs/evaluation/resume-section-accuracy.md` records the results and the method. `--samples <folder>` measures another folder of PDF and JSON pairs, such as real resumes the students agree to share. A test fails if accuracy on the samples drops below 90%.

### File storage

Resume files are kept by `resumes/storage.py` under a random name, never the name the student uploaded, in one of two places chosen by `RESUME_STORAGE`:

- `local` (the default, and what Docker Compose uses): the folder `RESUME_FILES_DIR`. No URL serves that folder.
- `s3`: the private bucket `RESUME_S3_BUCKET`, under the prefix `resumes/`, encrypted at rest and never overwritten. boto3 finds credentials the usual way: the ECS task role on AWS, or `AWS_PROFILE` and `AWS_REGION` locally.

Either way a file is reachable only through the `resumes` app, which answers each student about their own versions only.

To create the bucket, with the AWS CLI and a bucket name of your own (bucket names are global):

```bash
aws s3api create-bucket --bucket applysmart-resumes-<suffix> --region ca-central-1 \
  --create-bucket-configuration LocationConstraint=ca-central-1
aws s3api put-public-access-block --bucket applysmart-resumes-<suffix> \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-ownership-controls --bucket applysmart-resumes-<suffix> \
  --ownership-controls 'Rules=[{ObjectOwnership=BucketOwnerEnforced}]'
```

The backend's IAM role needs only `s3:PutObject`, `s3:GetObject` and `s3:DeleteObject` on `arn:aws:s3:::applysmart-resumes-<suffix>/resumes/*`. Then set `RESUME_STORAGE=s3` and `RESUME_S3_BUCKET=applysmart-resumes-<suffix>` in the backend's environment.

To know which student a request is for, call `current_student(request)` from `accounts/services.py`. It returns a `Student` with `id`, `name` and `email`, or `None` when nobody is signed in.

## Sample students

There is no registration. `docker compose up` runs `python manage.py seed_students`, which creates two students if they do not exist yet:

| Username       | Name         |
| -------------- | ------------ |
| `maya.okafor`  | Maya Okafor  |
| `daniel.reyes` | Daniel Reyes |

Both use the password `applysmart-demo`. Running the command again changes nothing.

## Where code goes

Every app has the same five files, one per layer of ADR-0006.

| File            | Put here                                                                              | Example in `applications/`                  |
| --------------- | ------------------------------------------------------------------------------------- | ------------------------------------------- |
| `api.py`        | HTTP endpoints: read the request, call a service, return JSON                         | `POST /api/applications/`                   |
| `services.py`   | One function per use case. It checks the student may do this and coordinates the work | `create_application_record(student, draft)` |
| `domain.py`     | Business rules in plain Python, with no Django imports                                | "Job title is required"                     |
| `repository.py` | Functions that save and load through the models and return domain objects             | `save(record)`                              |
| `models.py`     | Database tables as Django models                                                      | `ApplicationRecordModel`                    |

`api.py` calls `services.py`. `services.py` calls `domain.py` and `repository.py`. `repository.py` uses `models.py` and builds objects from `domain.py`. `domain.py` imports none of the other four.

An app that calls an outside service keeps that call in one extra file, so tests can pass the service a test double. `applications/comprehend.py` is the only code that calls Amazon Comprehend, and `resumes/storage.py` is the only code that stores resume files. `applications/posting_rules.py` finds the same kinds of details with patterns and is what the import uses today.

## Common changes

| Change                     | Where                                                                                                        |
| -------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Fix or add a business rule | `domain.py` in your app                                                                                      |
| Add a field to a table     | `models.py`, then run `python manage.py makemigrations <app>` and commit the new file in `<app>/migrations/` |
| Add an endpoint            | The view in `api.py`, and its path in `applysmart/urls.py`                                                   |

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

| Variable                             | Required                           | Default                                                                                                                                                  |
| ------------------------------------ | ---------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `DJANGO_SECRET_KEY`                  | Yes                                |                                                                                                                                                          |
| `POSTGRES_PASSWORD`                  | Yes                                |                                                                                                                                                          |
| `DJANGO_DEBUG`                       | No                                 | Off; set `1` to turn on                                                                                                                                  |
| `DJANGO_ALLOWED_HOSTS`               | No                                 | Empty; a comma-separated list                                                                                                                            |
| `DJANGO_CSRF_TRUSTED_ORIGINS`        | No                                 | Empty; a comma-separated list of full origins such as `https://example.cloudfront.net`. Needed on AWS, where Django sees HTTP but the browser uses HTTPS |
| `DJANGO_SECURE_COOKIES`              | No                                 | Off; set `1` to send the session and CSRF cookies over HTTPS only, as on AWS                                                                             |
| `POSTGRES_DB`                        | No                                 | `applysmart`                                                                                                                                             |
| `POSTGRES_USER`                      | No                                 | `applysmart`                                                                                                                                             |
| `POSTGRES_HOST`                      | No                                 | `localhost`                                                                                                                                              |
| `POSTGRES_PORT`                      | No                                 | `5432`                                                                                                                                                   |
| `RESUME_STORAGE`                     | No                                 | `local`; set `s3` to keep resume files in a private S3 bucket                                                                                            |
| `RESUME_FILES_DIR`                   | No                                 | `backend/resume_files/`, which git ignores. `compose.yaml` sets `/data/resumes`, a Docker volume                                                         |
| `RESUME_S3_BUCKET`                   | When `RESUME_STORAGE` is `s3`      |                                                                                                                                                          |
| `AWS_PROFILE`                        | No                                 | `compose.yaml` sets `applysmart` and shares your `.aws` folder with the container                                                                        |
| `MATCHING_QUEUE_BACKEND`             | On AWS, set `sqs`                  | `local`                                                                                                                                                  |
| `MATCHING_SQS_QUEUE_URL`             | When the backend is `sqs`          | Empty                                                                                                                                                    |
| `AWS_DEFAULT_REGION` or `AWS_REGION` | Set to the SQS queue region on AWS | The SDK's configured default region                                                                                                                      |

Importing a posting does not call AWS today (see Known limitations). `ComprehendClient` would use the `applysmart` profile, so to try it in Docker sign in first with `aws login --profile applysmart`.

## Django commands

| Command                                     | What it does                                                     |
| ------------------------------------------- | ---------------------------------------------------------------- |
| `python manage.py check`                    | Finds mistakes in settings and models without running anything   |
| `python manage.py test`                     | Runs every test in files whose name starts with `test`           |
| `python manage.py makemigrations <app>`     | Writes a migration file for model changes in that app            |
| `python manage.py migrate`                  | Applies migrations to the database                               |
| `python manage.py runserver`                | Starts the development server on port 8000                       |
| `python manage.py seed_students`            | Creates the sample students that do not exist yet                |
| `python manage.py measure_section_accuracy` | Measures how well parsing sorts the sample resumes into sections |
| `python manage.py run_matching_worker`      | Polls SQS for comparisons in an ECS worker task                  |

`python -m applications.measure_extraction design` (or `held-out`) runs the job posting import over one folder of 15 sample postings in `applications/samples/` and prints how many fields it got right. It is plain Python and needs no database. [docs/evaluation/import-job-posting-accuracy.md](../docs/evaluation/import-job-posting-accuracy.md) explains the results.

## Resume Matching and Gap Analysis

Matching follows ADR-0006 and ADR-0007. The API and worker use `applications.services.get_posting_details(student, record_id)` for the student's saved posting and the SCRUM-415 service `resumes.services.get_resume_for_matching(student, resume_id)` for an owned, confirmed version. The latter accepts an integer resume ID and returns `ResumeContent`. Matching uses its original `text` to support evidence and similarity scoring. The Resumes service raises `ResumeNotFoundError` for missing or foreign versions and `ResumeNotConfirmedError` for versions that still need confirmation. Matching maps these to field errors at submission and retry, then rechecks both sources when the worker runs. If SCRUM-415 is absent, Matching reports that resume matching is temporarily unavailable.

The plain-Python analysis uses a curated dictionary with word boundaries and deterministic rules for aliases, common priority headings, and local cues. Evidence comes from source excerpts. Text similarity is computed with scikit-learn 1.8.0 using TF-IDF over the pair and cosine similarity. The score appears as a percentage with one decimal place. Hiring and interview decisions depend on factors outside this score. The worker stores the score alongside qualifications in `ComparisonModel.result_data`. Older completed prototype records return `fitScore: null` and require a new run to show evidence. PostgreSQL uses the existing schema. See the [evaluation report](../docs/evaluation/matching-accuracy.md) for the score calculation and measured limitations.

### Local verification and demo

From the repository root, copy `.env.example` to `.env` if it does not exist, then run:

```bash
docker compose up --build
docker compose run --rm backend python manage.py test matching
docker compose run --rm backend python manage.py test
docker compose run --rm --no-deps backend python -m matching.measure_accuracy
```

The default `local` backend uses an in-process worker and requires no AWS credentials. Use the local Compose commands for a development demonstration. In `frontend/`, run `npm ci`, `npm run dev`, `npm test`, `npm run build`, and `npm run lint`.

1. Open `http://localhost:5173` and sign in as `maya.okafor` with the local demo password `applysmart-demo`.
2. In Applications, create a record. Open **Fill from a job posting (optional)**, paste the full posting, click **Fill fields**, check the job title and employer, then click **Save application**. For a controlled demo posting, use:

   ```text
   Cloud Support Co-op
   Company: Example Labs
   Required qualifications:
   - Python and SQL
   Preferred qualifications:
   - Docker
   ```

3. In **My Resumes**, upload a synthetic PDF or DOCX, open the version marked **Needs review**, and select **Confirm resume**. The app saves confirmation through `POST /api/resumes/<id>/confirm/`. Check the parsed sections, skills, and **Confirmed** status with `GET /api/resumes/<id>/`. Submitting an unconfirmed version to the Matching API returns 400.
4. Submit the confirmed resume ID and saved application ID to `POST /api/matching/comparisons/` as `resumeId` and `jobPostingId`. Poll `GET /api/matching/comparisons/<id>/` until it returns **Completed**. A resume mentioning Python and SQL with no Docker should yield two required matches and a preferred Docker gap. Check both excerpts and the fit score. The confirmed resume and saved posting also appear in **Resume Matching** after reopening the page, where **Refresh Status** can show the result of a comparison started there.
5. Exercise the repeatable workflow, including an injected worker failure followed by a retry and a second student's access checks, with the real DOCX integration tests:

   ```bash
   docker compose run --rm backend python manage.py test matching.tests.ParsedResumeIntegrationTests --verbosity 2
   ```

These tests create a synthetic DOCX, use PostgreSQL and the actual parser and confirmation endpoint, and wait for the local worker to store a result. On a checkout that lacks SCRUM-415 they are skipped. The remaining Matching tests exercise the service contract with test doubles.

The December 8 local HTTP smoke test used the same synthetic DOCX and posting. It returned a 21.3% fit score with required Python and SQL matches and a preferred Docker gap.

### ECS and SQS handoff

Terraform PR #8 configures the standard `applysmart-matching` queue in `us-east-2`, a Fargate web service, a dedicated Fargate worker, and a private resume bucket. Both services use the same backend image and RDS database. The web task applies migrations and starts Gunicorn. The worker runs `python manage.py run_matching_worker` with no inbound port. The tasks share settings and use separate application IAM roles. [Terraform configuration and deployment guide](../terraform/README.md)

| Setting                                                          | Web producer                                                    | Worker                                    |
| ---------------------------------------------------------------- | --------------------------------------------------------------- | ----------------------------------------- |
| `MATCHING_QUEUE_BACKEND`                                         | `sqs`                                                           | `sqs`                                     |
| `MATCHING_SQS_QUEUE_URL`                                         | Exact HTTPS URL of the standard matching queue                  | Same URL                                  |
| `AWS_DEFAULT_REGION`                                             | `us-east-2` in the merged Terraform                             | Same region                               |
| `RESUME_STORAGE`, `RESUME_S3_BUCKET`                             | `s3` and the Terraform-managed private bucket                   | Same settings                             |
| `POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PORT` | Use the existing deployed RDS settings. Port defaults to `5432` | Same settings                             |
| `POSTGRES_PASSWORD`, `DJANGO_SECRET_KEY`                         | Existing ECS secrets                                            | Same secrets                              |
| ECS task role on the queue ARN                                   | `sqs:SendMessage`                                               | `sqs:ReceiveMessage`, `sqs:DeleteMessage` |
| ECS task role on objects in the private resume bucket            | `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject`               | `s3:GetObject`                            |

The SDK receives credentials from each ECS task role. SCRUM-415 stores original uploads under `resumes/` in the private S3 bucket and the parsed text in PostgreSQL. Matching reads the stored text through the Resumes service. The execution role supplies the image, startup secrets, and logs. [ECS task IAM role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-iam-roles.html)

The API submits a comparison ID after PostgreSQL commits. The worker long-polls for one message at a time with a 20-second wait and a 120-second visibility timeout supplied to SQS on receive. It claims the row for the same window and acknowledges after a final state is stored, when the row is already terminal or gone, or when the message is malformed. Redelivery can reclaim an expired claim. An older worker's result cannot overwrite a reclaimed attempt. Invalid documents and analysis failures become student-visible failures and **Retry Comparison** starts a fresh attempt. Database and SQS errors leave messages available for redelivery. A process interruption between the database commit and enqueue can leave a queued row without a message. The local queue is in memory, so restarting the web process can also interrupt in-flight local work. [SQS visibility and redelivery](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html)

For the release smoke test, Anthony should publish one image from a revision containing both features, roll the backend and worker to that image, and check that the backend applied `resumes.0002_parsed_sections`. Then upload and confirm a synthetic DOCX, fetch the original through the owner-scoped file endpoint, and verify a submitted comparison reaches **Completed** through SQS. Check both tasks' CloudWatch logs if it stalls. The merged queue has no dead-letter queue; deployment verification is still pending.

## Known limitations

- Application records can be created and listed, not changed or deleted.
- `resumeId` and `resumeName` are stored as the frontend sends them. Nothing checks them against the student's resume versions yet.
- The ApplySmart AWS account's service control policy denies Amazon Comprehend, so importing a posting uses the patterns in `applications/posting_rules.py` instead: a `Company:` or `Location:` line, a name before "is hiring" or after "Join", the line after Job Bank's "Posted on ... by", any "City, Province", and dates. The job title is the posting's first line, and skills come from a short list in `applications/domain.py`. They were measured only on Job Bank postings; other sites' layouts may need more patterns.
- Resume versions can be uploaded, listed and confirmed, not renamed, made primary, replaced, retried or deleted. Parsed sections can't be corrected yet.
- Parsing runs inside the upload request, so the student never sees `Processing`. The AWS target moves it to a worker behind a queue (ADR-0008); the 2-minute limit in the use case is not enforced until then.
- Sections are found by their headings only. A heading the splitter doesn't know leaves its lines in the section above it, and a scanned resume fails rather than being read with OCR.
- Versions uploaded before parsing was added stay `Processing`. Upload them again to parse them.
- S3 storage is tested against a stand-in client, not a real bucket. It has not yet run on AWS.
- There is no registration, password reset or account page. The sample students are the only accounts.
