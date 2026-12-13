import { PageHeader } from '../../shared/ui/PageHeader';
import type { MatchStatus } from './types';

type ComparisonProcessingViewProps = {
  resumeName: string;
  jobTitle: string;
  company: string;
  status: MatchStatus;
  busy: boolean;
  problem: string;
  onRefresh: () => void;
  onBack: () => void;
};

// Screen shown while ApplySmart is processing the comparison
export function ComparisonProcessingView({
  resumeName,
  jobTitle,
  company,
  status,
  busy,
  problem,
  onRefresh,
  onBack,
}: ComparisonProcessingViewProps) {
  return (
    <section>
      <PageHeader
        title="Comparison Processing"
        subtitle="Check the status of your resume and job posting comparison."
      />

      <div className="matching-card panel">
        <dl className="matching-details">
          <div>
            <dt>Selected Resume</dt>
            <dd>{resumeName}</dd>
          </div>

          <div>
            <dt>Job Posting</dt>
            <dd>
              {jobTitle} - {company}
            </dd>
          </div>

          <div>
            <dt>Current Status</dt>
            <dd role="status">{status}</dd>
          </div>
        </dl>

        <p className="matching-help">
          {status === 'Queued'
            ? 'Your comparison is waiting for a worker.'
            : 'ApplySmart is reviewing qualifications in the selected documents.'}
        </p>
        {problem && <p role="alert">{problem}</p>}

        <div className="matching-actions">
          <button
            className="button button-primary"
            type="button"
            onClick={onRefresh}
            disabled={busy}
          >
            Refresh Status
          </button>

          <button className="button" type="button" onClick={onBack} disabled={busy}>
            Back to Comparisons
          </button>
        </div>
      </div>
    </section>
  );
}
