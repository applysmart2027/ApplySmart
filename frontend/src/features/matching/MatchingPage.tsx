import { useEffect, useState } from 'react';

import { PageHeader } from '../../shared/ui/PageHeader';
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
import { CompareResumeJobView } from './CompareResumeJobView';
import { ComparisonFailedView } from './ComparisonFailedView';
import { ComparisonProcessingView } from './ComparisonProcessingView';
import { MatchGapResultsView } from './MatchGapResultsView';
import type { JobPostingRef, ResumeRef } from './types';
import { hasMatchingErrors, type MatchingErrors, validateComparison } from './validation';

import './matching.css';

export function MatchingPage() {
  const [resumes, setResumes] = useState<ResumeRef[]>([]);
  const [jobPostings, setJobPostings] = useState<JobPostingRef[]>([]);
  const [loading, setLoading] = useState(true);
  const [choicesFailed, setChoicesFailed] = useState(false);
  const [resumeId, setResumeId] = useState('');
  const [jobPostingId, setJobPostingId] = useState('');
  const [comparison, setComparison] = useState<ComparisonApiResult | null>(null);
  const [errors, setErrors] = useState<MatchingErrors>({});
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([listResumes(), listApplications()])
      .then(([versions, records]) => {
        if (!active) return;
        setResumes(
          versions
            .filter((version) => version.parseStatus === 'Confirmed')
            .map((version) => ({ id: version.id, name: version.versionName })),
        );
        setJobPostings(
          records.map((record) => ({
            id: record.id,
            title: record.jobTitle,
            company: record.employer,
            hasPostingText: Boolean(record.postingText?.trim()),
          })),
        );
      })
      .catch(() => {
        if (active) setChoicesFailed(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const selectedResume = resumes.find((resume) => resume.id === resumeId);
  const selectedJob = jobPostings.find((job) => job.id === jobPostingId);

  async function updateComparison(
    request: () => Promise<ComparisonApiResult>,
    errorMessage: string,
  ) {
    setBusy(true);
    setProblem('');
    try {
      setComparison(await request());
      setUnavailable(false);
    } catch (error) {
      if (error instanceof ComparisonUnavailableError) {
        setUnavailable(true);
      } else if (error instanceof ComparisonRequestError && !comparison) {
        setErrors(error.fieldErrors);
      } else if (error instanceof ComparisonRequestError) {
        setProblem(Object.values(error.fieldErrors).filter(Boolean).join(' ') || errorMessage);
      } else {
        setProblem(errorMessage);
      }
    } finally {
      setBusy(false);
    }
  }

  function handleStart() {
    const validationErrors = validateComparison(resumeId, jobPostingId);
    setErrors(validationErrors);
    if (hasMatchingErrors(validationErrors)) return;

    void updateComparison(
      () => createComparison(resumeId, jobPostingId),
      'The comparison could not be started. Try again.',
    );
  }

  function goBack() {
    setErrors({});
    setProblem('');
    setComparison(null);
    setUnavailable(false);
  }

  function reset() {
    goBack();
    setResumeId('');
    setJobPostingId('');
  }

  if (unavailable) {
    return (
      <section>
        <PageHeader
          title="Comparison Results Unavailable"
          subtitle="This comparison is unavailable. Start a new comparison to review results."
        />
        {problem && <p role="alert">{problem}</p>}
        <div className="matching-actions">
          {comparison && (
            <button
              className="button button-primary"
              type="button"
              disabled={busy}
              onClick={() =>
                void updateComparison(
                  () => getComparisonResult(comparison.id),
                  'The comparison results could not be loaded. Try again.',
                )
              }
            >
              Retry Loading Results
            </button>
          )}
          <button className="button" type="button" onClick={goBack} disabled={busy}>
            Back to Comparisons
          </button>
        </div>
      </section>
    );
  }

  if (comparison && selectedResume && selectedJob) {
    const details = {
      resumeName: selectedResume.name,
      jobTitle: selectedJob.title,
      company: selectedJob.company,
    };

    if (comparison.status === 'Completed') {
      return (
        <MatchGapResultsView
          result={{ ...comparison, resume: selectedResume, jobPosting: selectedJob }}
          onRunNewComparison={reset}
          onBack={goBack}
        />
      );
    }

    if (comparison.status === 'Failed') {
      return (
        <ComparisonFailedView
          {...details}
          busy={busy}
          problem={problem}
          failureReason={comparison.failureReason}
          onRetry={() =>
            void updateComparison(
              () => retryComparison(comparison.id),
              'The comparison could not be retried. Try again.',
            )
          }
          onChooseDifferent={goBack}
          onBack={goBack}
        />
      );
    }

    return (
      <ComparisonProcessingView
        {...details}
        busy={busy}
        problem={problem}
        status={comparison.status}
        onRefresh={() =>
          void updateComparison(
            () => getComparisonResult(comparison.id),
            'The comparison status could not be loaded. Try refreshing again.',
          )
        }
        onBack={goBack}
      />
    );
  }

  return (
    <CompareResumeJobView
      resumes={resumes}
      jobPostings={jobPostings}
      resumeId={resumeId}
      jobPostingId={jobPostingId}
      errors={errors}
      loading={loading}
      choicesFailed={choicesFailed}
      busy={busy}
      problem={problem}
      onResumeChange={(id) => {
        setResumeId(id);
        setErrors((current) => ({ ...current, resumeId: undefined }));
      }}
      onJobPostingChange={(id) => {
        setJobPostingId(id);
        setErrors((current) => ({ ...current, jobPostingId: undefined }));
      }}
      onStart={handleStart}
      onCancel={reset}
    />
  );
}
