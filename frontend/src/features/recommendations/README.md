# Recommendations

Recommendations, Analytics and Follow-ups. Saving preferences and reviewing application progress (SCRUM-417) are connected to the backend.

## Routes

| Path                           | Screen                       |
| ------------------------------ | ---------------------------- |
| `/recommendations`             | Recommended Jobs             |
| `/recommendations/preferences` | Recommendation Preferences   |
| `/recommendations/job/:jobId`  | Job Details                  |
| `/recommendations/summary`     | Application Progress Summary |
| `/recommendations/reminders`   | Reminders and Follow-ups     |

## Public surface

`index.ts` exports `recommendationsRoutes`, which connects
the Recommendations screens to the application's route table.

## Code

**Recommended Jobs** (`RecommendationsPage.tsx`) displays sample job postings ranked using the student's saved preferences. Each job receives one point for matching each preference category: job type, location, industry and experience level. Jobs are sorted by score, highest first. When no preferences are selected, all sample jobs are displayed. Students can also search for jobs and view their details.

**Recommendation Preferences** (`RecommendationPreferencesPage.tsx`) loads and saves the student's preferences through `api.ts`. Preferences are stored separately for each student in the backend.

**Application Progress Summary** (`ProgressSummaryPage.tsx`) retrieves the student's application counts, response rate and upcoming deadlines through `getProgressSummary()`. Students without records see an empty state. Download PDF uses the browser's print function.

**Reminders and Follow-ups** (`RemindersPage.tsx`) allows students to add, complete and delete reminders.

## Tests

`ProgressSummaryPage.test.tsx` covers progress measures, upcoming deadlines, empty states, failed requests and printing. `RecommendationsPage.test.tsx` covers preference filtering, ranking, searching, empty states and failed requests.

Run them from `frontend/`:

```bash
npm test -- src/features/recommendations
```
