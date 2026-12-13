import { csrfToken } from '../../shared/csrf';
import type { MatchStatus, QualificationGap, QualificationMatch } from './types';
import type { MatchingErrors } from './validation';

const COMPARISONS_URL = '/api/matching/comparisons/';

export type ComparisonApiResult = {
  id: string;
  resumeId: string;
  jobPostingId: string;
  status: MatchStatus;
  fitScore: number | null;
  matchedQualifications: QualificationMatch[];
  qualificationGaps: QualificationGap[];
  failureReason: string;
};

export class ComparisonRequestError extends Error {
  readonly fieldErrors: MatchingErrors;

  constructor(fieldErrors: MatchingErrors) {
    super('Comparison request was refused.');
    this.fieldErrors = fieldErrors;
  }
}

export class ComparisonUnavailableError extends Error {}

async function requestComparison(url: string, init?: RequestInit): Promise<ComparisonApiResult> {
  const response = await fetch(url, init);
  if (response.status === 403) window.location.reload();
  if (response.status === 400) throw new ComparisonRequestError(await response.json());
  if (response.status === 404)
    throw new ComparisonUnavailableError('This comparison is unavailable.');
  if (!response.ok) throw new Error(`Matching request failed: ${response.status}`);

  const result: ComparisonApiResult = await response.json();
  return { ...result, id: String(result.id), fitScore: result.fitScore ?? null };
}

export function createComparison(resumeId: string, jobPostingId: string) {
  return requestComparison(COMPARISONS_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ resumeId, jobPostingId }),
  });
}

export function getComparisonResult(comparisonId: string) {
  return requestComparison(`${COMPARISONS_URL}${comparisonId}/`);
}

export function retryComparison(comparisonId: string) {
  return requestComparison(`${COMPARISONS_URL}${comparisonId}/retry/`, {
    method: 'POST',
    headers: { 'X-CSRFToken': csrfToken() },
  });
}
