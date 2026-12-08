# ApplySmart

ApplySmart helps students track job, internship, and co-op applications and compare resumes with saved job postings. The React frontend uses the Django backend for sign-in, Applications, Resumes, and Matching. PostgreSQL stores application records, resume versions, and comparison results.

## Functional areas and owners

| Area | Owner | Frontend | Backend |
|---|---|---|---|
| Job Discovery and Application Tracking | Anthony Vydysh | `frontend/src/features/applications/` | `backend/applications/` |
| Resume Management and Parsing | Hira Ahmad | `frontend/src/features/resumes/` | `backend/resumes/` |
| Resume Matching and Gap Analysis | Nicolas Mesti | `frontend/src/features/matching/` | `backend/matching/` |
| Recommendations, Analytics and Follow-ups | Nikole Phipps Santos | `frontend/src/features/recommendations/` | `backend/recommendations/` |
| Accounts: sign-in and the signed-in student | Anthony Vydysh | `frontend/src/features/accounts/` | `backend/accounts/` |

The shell, dashboard, and routing under `frontend/src/app/` and the project settings under `backend/applysmart/` are shared.

## Run the app

You need Docker Desktop for the backend and Node.js 24 for the frontend. Start the backend and its database from the repository root:

```bash
git clone https://github.com/applysmart2027/ApplySmart.git
cd ApplySmart
cp .env.example .env
docker compose up --build
```

In PowerShell, copy the settings with `Copy-Item .env.example .env`. Then start the frontend in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and sign in as `maya.okafor` or `daniel.reyes` with the password `applysmart-demo`. These are local sample accounts the backend creates when it starts.

Matching shows qualification evidence and a fit score that measures text similarity. Reviewing populated results in the app requires the Resumes team's public parsed-text service. The fixture-backed demonstration and AWS worker setup are in the [backend guide](backend/README.md#resume-matching-and-gap-analysis). The [evaluation report](docs/evaluation/matching-accuracy.md) gives the measured results for 20 synthetic resume and posting pairs.

[frontend/README.md](frontend/README.md) lists every script and the checks to run before a pull request. [backend/README.md](backend/README.md) explains what each backend app is for, where code goes, and how to run its tests.

## Documents

- [Architecture Release plan](docs/planning/architecture-release-plan.md): the proposed architecture, the Create Application Record increments, and the decisions still open.
- [Iteration 4 plan](docs/planning/iteration-4-inception-plan.md): goals, architecture, increments, and open decisions for the Inception UI prototype.
- [Architecture decision records](docs/adr/): why the stack, styling, folder structure, state ownership and AWS deployment are what they are.
- [Terraform](terraform/README.md): how to create the AWS environment, push the backend image and destroy it again.
- [Import Job Posting accuracy](docs/evaluation/import-job-posting-accuracy.md): how well the posting import fills each field on 30 Job Bank postings.

## Working in this repository

- One branch per Jira ticket, named like `feature/SCRUM-276-applications-ui`, merged to `main` through a pull request.
- Commit messages follow Conventional Commits with the Jira key at the end of the subject, for example `feat(applications): add records list (SCRUM-276)`.
- Change only your own feature folder unless the change was agreed with the owner of the folder you touch.
