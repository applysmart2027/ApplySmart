import { csrfToken } from '../../shared/csrf';
import type { ApplicationDraft, ApplicationRecord } from './types';

const RECORDS_URL = '/api/applications/';

async function readJson(response: Response) {
  // A 403 means the session has ended; reloading brings back the sign-in screen.
  if (response.status === 403) window.location.reload();
  if (!response.ok) throw new Error(`Application records request failed: ${response.status}`);
  return response.json();
}

// The backend numbers its records; the routes and the store use string ids.
function toRecord(json: ApplicationRecord): ApplicationRecord {
  return { ...json, id: String(json.id) };
}

export async function listApplications(): Promise<ApplicationRecord[]> {
  const records: ApplicationRecord[] = await readJson(await fetch(RECORDS_URL));
  return records.map(toRecord);
}

export async function createApplication(draft: ApplicationDraft): Promise<ApplicationRecord> {
  const response = await fetch(RECORDS_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(draft),
  });
  return toRecord(await readJson(response));
}

type ImportedPosting = Pick<
  ApplicationDraft,
  'jobTitle' | 'employer' | 'location' | 'deadline' | 'skills'
>;

const POSTING_UNAVAILABLE =
  "The posting can't be read right now. Try again, or fill in the fields yourself.";

// The backend explains each refusal in `detail`; anything without one means it could not be reached.
export async function importJobPosting(postingText: string): Promise<ImportedPosting> {
  const response = await fetch('/api/applications/import-posting/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ postingText }),
  }).catch(() => null);
  if (response?.status === 403) window.location.reload();
  const body = await response?.json().catch(() => null);
  if (response?.ok) return body;
  throw new Error(body?.detail ?? POSTING_UNAVAILABLE);
}
