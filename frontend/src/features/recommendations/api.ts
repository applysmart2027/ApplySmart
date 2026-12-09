import { csrfToken } from '../../shared/csrf';
import type { RecommendationPreferences, ProgressSummary } from './types';

const PREFERENCES_URL = '/api/recommendations/preferences/';
const PROGRESS_URL = '/api/recommendations/progress/';

async function readJson(response: Response) {
  if (response.status === 403) window.location.reload();

  if (!response.ok) {
    throw new Error(`Recommendations request failed: ${response.status}`);
  }

  return response.json();
}


export async function getPreferences(): Promise<RecommendationPreferences> {
  return readJson(await fetch(PREFERENCES_URL));
}


export async function savePreferences(
  preferences: RecommendationPreferences,
): Promise<RecommendationPreferences> {
  const response = await fetch(PREFERENCES_URL, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrfToken(),
    },
    body: JSON.stringify(preferences),
  });

  return readJson(response);
}

export async function getProgressSummary(): Promise<ProgressSummary> {
  return readJson(await fetch(PROGRESS_URL));
}
