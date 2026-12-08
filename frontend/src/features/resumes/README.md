# Resumes

Resume Management and Parsing (SCRUM-277). Uploading, listing, parsing and confirming go through the backend (SCRUM-324, SCRUM-194, SCRUM-196); `backend/README.md` describes the endpoints and rules.

## Routes

| Path                   | Screen                                                                                                 |
| ---------------------- | ------------------------------------------------------------------------------------------------------ |
| `/resumes`             | My Resumes list of versions, with the Upload resume dialog                                             |
| `/resumes/:id/resolve` | Resolve failed upload, or Resume not found and Nothing to resolve                                      |
| `/resumes/:id/review`  | Review parsed resume, or Still processing, the parsing failure, Resume not found and Nothing to review |

`/resumes/resolve` is a prototype shortcut that redirects to the resolve page for the first failed version, so the page can be shown without going through the list.

The list also links to `/resumes/:id`, and the resolve page to `/resumes/:id/manual`. Those screens are not built yet and show Page not found.

## Public surface

`index.ts` exports `resumesRoutes`, which `src/app/routes.tsx` spreads into the route table, and `ResumesProvider`, which `src/app/App.tsx` mounts once above the router. The provider loads the signed-in student's versions with `listResumes()` from `api.ts`; tests can pass `initialResumes` instead. Screens read and change the versions, and the load `status`, through `useResumes()` in `store.ts`, and screens for one version call `useResume(id)`.

## Code

Each version has a parse status. On the list, Confirmed links to View, Needs review to Review, Failed to Resolve, and Processing has no action. The row menu (`RowMenu.tsx`) offers Set as primary, for confirmed versions only, and Delete, which asks first through `DeleteVersionConfirm.tsx`. A student can keep up to `RESUME_VERSION_LIMIT` (10) versions; at the limit the upload button is disabled.

**Upload resume** opens `UploadResumeDialog.tsx`, a modal `<dialog>` opened from page state rather than a route, so the shell does not move focus to `<main>` and the browser returns focus to the button on close. It accepts a PDF or DOCX up to 5 MB, chosen with Browse or dropped on the drop area. A blank version name becomes the file name and today's date, and a name already in use is refused. The rules and messages are in `uploadValidation.ts`. A file that passes is sent with `uploadResume()` from `api.ts`, and Upload is disabled until the backend answers. The backend checks the same rules again, plus the version limit and whether the content really is a PDF or DOCX. If it refuses (`UploadRefusedError`) or fails, the dialog stays open with the reason. Otherwise the backend has already parsed the file, and the returned version joins the list as Needs review, or as Failed with its `failureReason` when no text could be read. The list's status region announces which.

**Review parsed resume** (`ReviewResumePage.tsx`) follows the Review Parsed Resume wireframe: the original file in an `<iframe>` from `resumeFileUrl()` (a DOCX gets a download link instead), beside one card per section in `SECTION_TYPES` order, with the version's `sections` text. The Skills card lists `skills` one by one. A section parsing didn't find is flagged and says so. **Confirm resume** calls `confirmResume()`, marks the version Confirmed and returns to the list; if the request fails, the page stays and says so. **Save draft & exit** returns to the list and leaves the version Needs review. A version still Processing shows Still processing, and a Failed version shows its `failureReason` with a link to Resolve. Correcting sections is not built yet (Correct Parsed Resume), so the cards have no Edit buttons.

Set as primary, Delete, Retry and Upload a replacement still change the version in the browser only, until the page is reloaded.

The resolve page shows the failure reason and `parseAttempts` against `MAX_PARSE_ATTEMPTS` (3). Retry sends the same file back to Processing and is hidden once the limit is reached. Upload a replacement reuses the upload dialog with the current name filled in and restarts the attempt count. Delete asks first. Each action returns to the list and passes a message in navigation state (`ResumesPageState`) for the list's status region.

Upload dates are `YYYY-MM-DD` strings that `format.ts` shows in UTC.

## Tests

`ResumesPage.test.tsx`, `UploadResumeDialog.test.tsx`, `ResolveResumePage.test.tsx` and `ReviewResumePage.test.tsx` cover each screen; the review tests follow the scenarios of the Review Parsed Resume test plan. They use `renderAt(path)` from `test-utils.tsx`, which renders this folder's routes inside a fresh provider started from the versions in `sampleData.ts` (one in each parse status), with `fetch` answered by `fakeResumesBackend()`. Its uploads come back parsed as `parsedUpload`, or as the result a test passes. `renderFromApi(path, backend)` renders after loading the list from a fake backend instead. jsdom lacks `showModal()`, so `src/setupTests.ts` stubs it and `close()`. Run them with `npm test` from `frontend/`.
