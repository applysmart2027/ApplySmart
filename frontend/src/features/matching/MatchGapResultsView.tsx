import { PageHeader } from '../../shared/ui/PageHeader';
import type { ComparisonResult } from './types';

type MatchGapResultsViewProps = {
  result: ComparisonResult;
  onRunNewComparison: () => void;
  onBack: () => void;
};

// Screen that shows matched qualifications and qualification gaps
export function MatchGapResultsView({
  result,
  onRunNewComparison,
  onBack,
}: MatchGapResultsViewProps) {
  const matchedCount = result.matchedQualifications.length;
  const gapCount = result.qualificationGaps.length;
  const hasResults = result.fitScore != null;

  return (
    <section>
      <PageHeader
        title="Match and Gap Results"
        subtitle={`${result.resume.name} | ${result.jobPosting.title} - ${result.jobPosting.company}`}
      />

      <div className="fit-summary panel">
        <div>
          <span className="matching-eyebrow">Fit Score</span>
          <strong>{hasResults ? `${result.fitScore?.toFixed(1)}%` : 'Unavailable'}</strong>
        </div>

        <p>
          {hasResults
            ? `${matchedCount} matched qualifications | ${gapCount} qualification gaps`
            : 'Run a new comparison to see a fit score and qualification evidence.'}
        </p>
      </div>

      {hasResults && (
        <div className="matching-results-grid">
          <section className="matching-result-card panel">
            <h2>Matched Qualifications</h2>

            <div className="qualification-list">
              {matchedCount === 0 && <p>No matched qualifications were found.</p>}
              {result.matchedQualifications.map((match) => (
                <article key={match.qualification.id}>
                  <span className="qualification-type">{match.qualification.priority}</span>

                  <h3>{match.qualification.title}</h3>

                  <p>
                    <strong>Posting evidence:</strong>{' '}
                    {match.qualification.jobEvidence ||
                      'No supporting posting text was identified.'}
                  </p>

                  <p>
                    <strong>Resume Evidence:</strong>{' '}
                    {match.resumeEvidence || 'No supporting resume text was identified.'}
                  </p>
                </article>
              ))}
            </div>
          </section>

          <section className="matching-result-card panel">
            <h2>Qualification Gaps</h2>

            <div className="qualification-list">
              {gapCount === 0 && <p>No qualification gaps were identified.</p>}
              {result.qualificationGaps.map((gap) => (
                <article key={gap.qualification.id}>
                  <span className="qualification-type">{gap.qualification.priority}</span>

                  <h3>{gap.qualification.title}</h3>

                  <p>
                    <strong>Posting evidence:</strong>{' '}
                    {gap.qualification.jobEvidence || 'No supporting posting text was identified.'}
                  </p>

                  <p>
                    <strong>Gap:</strong> {gap.reason}
                  </p>
                </article>
              ))}
            </div>
          </section>
        </div>
      )}

      <p className="matching-disclaimer">
        The fit score measures how much the resume and job posting overlap in wording. Hiring and
        interview decisions depend on factors outside this score.
      </p>

      <div className="matching-actions">
        <button className="button button-primary" type="button" onClick={onRunNewComparison}>
          Run New Comparison
        </button>

        <button className="button" type="button" onClick={onBack}>
          Back to Comparisons
        </button>
      </div>
    </section>
  );
}
