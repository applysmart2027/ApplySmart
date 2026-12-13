import type { FormEvent } from 'react';

import { PageHeader } from '../../shared/ui/PageHeader';

import type { JobPostingRef, ResumeRef } from './types';
import type { MatchingErrors } from './validation';

type CompareResumeJobViewProps = {
  resumes: ResumeRef[];
  jobPostings: JobPostingRef[];
  resumeId: string;
  jobPostingId: string;
  errors: MatchingErrors;
  loading: boolean;
  choicesFailed: boolean;
  busy: boolean;
  problem: string;
  onResumeChange: (resumeId: string) => void;
  onJobPostingChange: (jobPostingId: string) => void;
  onStart: () => void;
  onCancel: () => void;
};

// Screen where the student selects the resume and job posting to compare
export function CompareResumeJobView({
  resumes,
  jobPostings,
  resumeId,
  jobPostingId,
  errors,
  loading,
  choicesFailed,
  busy,
  problem,
  onResumeChange,
  onJobPostingChange,
  onStart,
  onCancel,
}: CompareResumeJobViewProps) {
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onStart();
  }

  return (
    <section>
      <PageHeader
        title="Resume Matching and Gap Analysis"
        subtitle="Compare a resume with a job posting to review matching qualifications and gaps."
      />

      <h2>Compare Resume to Job</h2>

      <form className="matching-form panel" onSubmit={handleSubmit}>
        <div className="field">
          <label htmlFor="matching-resume">Resume</label>
          <select
            id="matching-resume"
            value={resumeId}
            disabled={loading || choicesFailed || busy}
            onChange={(event) => onResumeChange(event.target.value)}
            aria-invalid={Boolean(errors.resumeId)}
            aria-describedby={errors.resumeId ? 'resume-error' : undefined}
          >
            <option value="">Select a resume...</option>

            {resumes.map((resume) => (
              <option key={resume.id} value={resume.id}>
                {resume.name}
              </option>
            ))}
          </select>
          {errors.resumeId && (
            <span id="resume-error" className="field-error">
              {errors.resumeId}
            </span>
          )}
        </div>

        <div className="field">
          <label htmlFor="matching-job-posting">Job Posting</label>
          <select
            id="matching-job-posting"
            value={jobPostingId}
            disabled={loading || choicesFailed || busy}
            onChange={(event) => onJobPostingChange(event.target.value)}
            aria-invalid={Boolean(errors.jobPostingId)}
            aria-describedby={errors.jobPostingId ? 'job-posting-error' : undefined}
          >
            <option value="">Select a job posting...</option>

            {jobPostings.map((job) => (
              <option key={job.id} value={job.id} disabled={!job.hasPostingText}>
                {job.title} - {job.company}
                {!job.hasPostingText && ' (posting text required)'}
              </option>
            ))}
          </select>
          {errors.jobPostingId && (
            <span id="job-posting-error" className="field-error">
              {errors.jobPostingId}
            </span>
          )}
        </div>

        {loading && <p role="status">Loading your resumes and saved job postings…</p>}
        {choicesFailed && (
          <p role="alert">Your selections could not be loaded. Reload the page to try again.</p>
        )}
        {!loading && !choicesFailed && resumes.length === 0 && (
          <p className="matching-help">
            A confirmed resume is required. Check your version in My Resumes.
          </p>
        )}
        {!loading && !choicesFailed && jobPostings.every((job) => !job.hasPostingText) && (
          <p className="matching-help">
            Save an application with the full job posting text to compare it.
          </p>
        )}
        {problem && <p role="alert">{problem}</p>}

        <div className="matching-actions">
          <button
            className="button button-primary"
            type="submit"
            disabled={loading || choicesFailed || busy}
          >
            Start Comparison
          </button>

          <button className="button" type="button" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
        </div>
      </form>
    </section>
  );
}
