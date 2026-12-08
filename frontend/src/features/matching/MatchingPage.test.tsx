import { fireEvent, render, screen, within } from '@testing-library/react';
import { beforeEach, expect, test, vi } from 'vitest';

import { listApplications } from '../applications';
import { listResumes } from '../resumes';
import {
  ComparisonRequestError,
  ComparisonUnavailableError,
  createComparison,
  getComparisonResult,
  retryComparison,
  type ComparisonApiResult,
} from './api';
import { MatchingPage } from './MatchingPage';

vi.mock('../applications', () => ({ listApplications: vi.fn() }));
vi.mock('../resumes', () => ({ listResumes: vi.fn() }));
vi.mock('./api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./api')>()),
  createComparison: vi.fn(),
  getComparisonResult: vi.fn(),
  retryComparison: vi.fn(),
}));

const savedPosting = {
  id: '81',
  jobTitle: 'Platform Co-op',
  employer: 'Example Labs',
  status: 'Saved',
  postingText: 'Python required. Kubernetes is preferred.',
  location: '',
  postingUrl: '',
  deadline: '',
  resumeId: '',
  resumeName: '',
  notes: '',
  contactName: '',
  contactEmail: '',
  skills: [],
} as const;

const confirmedResume = {
  id: '15',
  versionName: 'Platform resume',
  parseStatus: 'Confirmed',
  isPrimary: true,
  uploaded: '2026-11-01',
  fileType: 'pdf',
  parseAttempts: 1,
  failureReason: '',
  sections: {
    Contact: '',
    Summary: '',
    Education: '',
    Experience: '',
    Skills: 'Python',
    Projects: '',
  },
  skills: ['Python'],
} satisfies Awaited<ReturnType<typeof listResumes>>[number];

function apiResult(changes: Partial<ComparisonApiResult> = {}): ComparisonApiResult {
  return {
    id: '41',
    resumeId: '15',
    jobPostingId: '81',
    status: 'Queued',
    fitScore: null,
    matchedQualifications: [],
    qualificationGaps: [],
    failureReason: '',
    ...changes,
  };
}

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(listResumes).mockResolvedValue([
    confirmedResume,
    { ...confirmedResume, id: '16', versionName: 'Still parsing', parseStatus: 'Processing' },
  ]);
  const posting = { ...savedPosting, skills: [] };
  vi.mocked(listApplications).mockResolvedValue([
    posting,
    { ...posting, id: '82', jobTitle: 'Posting without text', postingText: '' },
  ]);
});

async function selectComparison() {
  await screen.findByRole('option', { name: 'Platform Co-op - Example Labs' });
  fireEvent.change(screen.getByLabelText('Resume'), { target: { value: '15' } });
  fireEvent.change(screen.getByLabelText('Job Posting'), { target: { value: '81' } });
}

async function startComparison(result = apiResult()) {
  vi.mocked(createComparison).mockResolvedValue(result);
  render(<MatchingPage />);
  await selectComparison();
  fireEvent.click(screen.getByRole('button', { name: 'Start Comparison' }));
  await screen.findByRole('heading', { name: 'Comparison Processing' });
}

function refresh() {
  fireEvent.click(screen.getByRole('button', { name: 'Refresh Status' }));
}

test('the comparison form lists owned records and allows confirmed resumes with real posting text', async () => {
  render(<MatchingPage />);
  expect(
    screen.getByRole('heading', { name: 'Resume Matching and Gap Analysis' }),
  ).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'Compare Resume to Job' })).toBeInTheDocument();

  expect(await screen.findByRole('option', { name: 'Platform resume' })).toBeInTheDocument();
  expect(screen.getByRole('option', { name: 'Platform Co-op - Example Labs' })).toBeEnabled();
  expect(screen.getByRole('option', { name: /posting text required/i })).toBeDisabled();
  expect(screen.queryByRole('option', { name: 'Still parsing' })).toBeNull();
  expect(screen.queryByRole('checkbox')).toBeNull();
});

test('missing selections show local validation errors', async () => {
  render(<MatchingPage />);
  await screen.findByRole('option', { name: 'Platform resume' });
  fireEvent.click(screen.getByRole('button', { name: 'Start Comparison' }));

  expect(screen.getByText('Select a resume.')).toBeInTheDocument();
  expect(screen.getByText('Select a job posting.')).toBeInTheDocument();
  expect(createComparison).not.toHaveBeenCalled();
});

test('server validation errors are displayed beside the selected field', async () => {
  vi.mocked(createComparison).mockRejectedValue(
    new ComparisonRequestError({
      jobPostingId: 'Choose one of your saved job postings to compare.',
    }),
  );
  render(<MatchingPage />);
  await selectComparison();
  fireEvent.click(screen.getByRole('button', { name: 'Start Comparison' }));

  expect(
    await screen.findByText('Choose one of your saved job postings to compare.'),
  ).toBeInTheDocument();
  expect(screen.getByLabelText('Job Posting')).toHaveAttribute('aria-invalid', 'true');
});

test('a comparison shows real statuses, score, priorities, and source evidence', async () => {
  vi.mocked(getComparisonResult)
    .mockResolvedValueOnce(apiResult({ status: 'Processing' }))
    .mockResolvedValueOnce(
      apiResult({
        status: 'Completed',
        fitScore: 38.2,
        matchedQualifications: [
          {
            qualification: {
              id: 'python',
              title: 'Python',
              priority: 'Required',
              jobEvidence: 'Python required.',
            },
            resumeEvidence: 'Wrote Python scripts to check build output.',
          },
        ],
        qualificationGaps: [
          {
            qualification: {
              id: 'kubernetes',
              title: 'Kubernetes',
              priority: 'Preferred',
              jobEvidence: 'Kubernetes is preferred.',
            },
            reason: 'No matching evidence was found in the selected resume.',
          },
        ],
      }),
    );
  await startComparison();
  expect(screen.getByRole('status')).toHaveTextContent('Queued');
  expect(screen.queryByRole('progressbar')).toBeNull();
  expect(createComparison).toHaveBeenCalledWith('15', '81');

  refresh();
  expect(await screen.findByText('Processing', { selector: 'dd' })).toBeInTheDocument();
  refresh();
  expect(await screen.findByRole('heading', { name: 'Match and Gap Results' })).toBeInTheDocument();
  expect(screen.getByText('38.2%')).toBeInTheDocument();
  const [match, gap] = screen.getAllByRole('article');
  for (const text of ['Python', 'Required', /Python required/, /Wrote Python scripts/]) {
    expect(within(match).getByText(text)).toBeInTheDocument();
  }
  for (const text of [
    'Kubernetes',
    'Preferred',
    /Kubernetes is preferred/,
    /No matching evidence/,
  ]) {
    expect(within(gap).getByText(text)).toBeInTheDocument();
  }
  expect(
    screen.getByText(/overlap in wording.*Hiring and interview decisions/),
  ).toBeInTheDocument();
  expect(getComparisonResult).toHaveBeenCalledWith('41');
});

test('a processing failure shows the backend reason and can be retried', async () => {
  vi.mocked(getComparisonResult).mockResolvedValue(
    apiResult({ status: 'Failed', failureReason: 'The selected job posting text is unavailable.' }),
  );
  vi.mocked(retryComparison).mockResolvedValue(apiResult({ id: '42' }));
  await startComparison();
  refresh();

  expect(
    await screen.findByRole('heading', { name: 'Comparison Could Not Be Completed' }),
  ).toBeInTheDocument();
  expect(screen.getByText('Status: Failed')).toBeInTheDocument();
  expect(screen.getByText('Platform resume')).toBeInTheDocument();
  expect(screen.getByText('Platform Co-op - Example Labs')).toBeInTheDocument();
  expect(screen.getByText('The selected job posting text is unavailable.')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Retry Comparison' }));
  expect(await screen.findByRole('heading', { name: 'Comparison Processing' })).toBeInTheDocument();
  expect(retryComparison).toHaveBeenCalledWith('41');
  expect(screen.getByRole('status')).toHaveTextContent('Queued');
});

test('failed retries explain validation and retain the failure screen', async () => {
  vi.mocked(getComparisonResult).mockResolvedValue(apiResult({ status: 'Failed' }));
  vi.mocked(retryComparison).mockRejectedValue(
    new ComparisonRequestError({ resumeId: 'Choose one of your resumes to compare.' }),
  );
  await startComparison();
  refresh();
  fireEvent.click(await screen.findByRole('button', { name: 'Retry Comparison' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Choose one of your resumes to compare.',
  );
});

test('unavailable results can be dismissed and temporary errors allow another refresh', async () => {
  vi.mocked(getComparisonResult)
    .mockRejectedValueOnce(new Error('offline'))
    .mockRejectedValueOnce(new ComparisonUnavailableError())
    .mockResolvedValueOnce(apiResult({ status: 'Processing' }));
  await startComparison();
  refresh();
  expect(await screen.findByRole('alert')).toHaveTextContent('status could not be loaded');
  refresh();
  expect(
    await screen.findByRole('heading', { name: 'Comparison Results Unavailable' }),
  ).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Retry Loading Results' }));
  expect(await screen.findByText('Processing', { selector: 'dd' })).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Back to Comparisons' }));
  expect(screen.getByLabelText('Resume')).toHaveValue('15');
});

test('a zero fit score displays correctly and a new comparison resets the form', async () => {
  vi.mocked(getComparisonResult).mockResolvedValue(apiResult({ status: 'Completed', fitScore: 0 }));
  await startComparison();
  refresh();
  expect(await screen.findByText('0.0%')).toBeInTheDocument();
  expect(screen.getByText('No matched qualifications were found.')).toBeInTheDocument();
  expect(screen.getByText('No qualification gaps were identified.')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Run New Comparison' }));
  expect(screen.getByLabelText('Resume')).toHaveValue('');
  expect(screen.getByLabelText('Job Posting')).toHaveValue('');
});

test('a legacy comparison shows that its score is unavailable', async () => {
  vi.mocked(getComparisonResult).mockResolvedValue(apiResult({ status: 'Completed' }));
  await startComparison();
  refresh();
  expect(await screen.findByText('Unavailable')).toBeInTheDocument();
  expect(screen.queryByRole('heading', { name: 'Matched Qualifications' })).toBeNull();
});

test('qualifications with unspecified priority and missing evidence remain visible', async () => {
  vi.mocked(getComparisonResult).mockResolvedValue(
    apiResult({
      status: 'Completed',
      fitScore: 20,
      matchedQualifications: [
        {
          qualification: { id: 'sql', title: 'SQL', priority: 'Unspecified', jobEvidence: '' },
          resumeEvidence: '',
        },
      ],
    }),
  );
  await startComparison();
  refresh();
  expect(await screen.findByRole('heading', { name: 'SQL' })).toBeInTheDocument();
  expect(screen.getByText('Unspecified')).toBeInTheDocument();
  expect(screen.getByText('No supporting posting text was identified.')).toBeInTheDocument();
  expect(screen.getByText('No supporting resume text was identified.')).toBeInTheDocument();
});

test('failed choice loading is explained', async () => {
  vi.mocked(listResumes).mockRejectedValue(new Error('offline'));
  render(<MatchingPage />);
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Your selections could not be loaded.',
  );
  expect(screen.getByRole('button', { name: 'Start Comparison' })).toBeDisabled();
});
