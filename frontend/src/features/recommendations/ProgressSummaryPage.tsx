import { Link } from 'react-router';
import { getProgressSummary } from './api';
import type { ProgressSummary } from './types';
import { useState, useEffect } from 'react';
import './recommendations.css';

const STAGES = ['Saved', 'Applied', 'Interview', 'Offer', 'Rejected', 'Withdrawn'];

export function ProgressSummaryPage() {
  const [progress, setProgress] = useState<ProgressSummary | null>(null);
  const [error,setError] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    getProgressSummary().then((data) => {
        if (active) setProgress(data);
      })
      .catch(() => {
        if (active) setError(true);
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  const stages = progress?.countsByStage;
  const count = (stage: string) => stages?.[stage] ?? 0;
  const total = STAGES.reduce((sum, stage) => sum + count(stage), 0);
  const maximum = Math.max(1, ...STAGES.map(count));
  const upcomingDeadlines = progress?.upcomingDeadlines ?? [];
  const metrics = [
    {
      label: 'Tracked Applications',
      value: total,
    },
    {
      label: 'Awaiting Response',
      value: count('Applied'),
    },
    {
      label: 'Interviewing',
      value: count('Interview'),
    },
    {
      label: 'Offers Received',
      value: count('Offer'),
    },
    {
      label: 'Response Rate',
      value: `${progress?.responseRate ?? 0}%`,
    }
];

  return (
    <section className="recommendations-page progress-page">
      <div className="recommendations-top-nav">
        <Link className="recommendations-tab" to="/recommendations">
          Recommended Jobs
        </Link>

        <Link
          className="recommendations-tab active"
          to="/recommendations/summary"
        >
          Progress Summary
        </Link>

        <Link
          className="recommendations-tab"
          to="/recommendations/reminders"
        >
          Reminders & Follow-ups
        </Link>
      </div>

      <div className="page-header">
        <div>
          <h1>Application Progress Summary</h1>
          <p className="page-intro">
            Review your job search activity and recent application progress.
          </p>
        </div>

        <div className="page-header-actions">
          <button
            className="button button-primary"
            type="button"
            disabled={!progress}
            onClick={() => window.print()}
          >
            Download PDF
          </button>
        </div>
      </div>

      {error ? (
        <div className="panel progress-section">
          <p role="alert">Failed to load application summary. Please try again.</p>
          <button
            className="button button-secondary"
            type="button"
            onClick={() => {
              setError(false);
              setAttempt((prev) => prev + 1);
            }}>Try again
            </button>
        </div>
      ) : !progress ? (
        <p role ="status">Loading application progress summary...</p>
      ) : (
        <>

      <div className="progress-metrics">
        {metrics.map(({label, value}) => (
          <div className="progress-metric panel" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
          <section className="panel progress-section">
            <h2>Applications by Stage</h2>
            {total === 0 && (
              <p> No applications found.{' '}
              <Link to='/applications/new'>Create an application</Link> to get started.</p>
            )}

            <div className="progress-bars">
              {STAGES.map((stage) => (
                <div className="progress-bar-row" key={stage}>
                  <span>{stage}</span>
                  <div className="progress-bar-track" aria-hidden="true">
                    <div className="progress-bar-fill" style={{ width: `${(count(stage) / maximum) * 100}%` }} />
                  </div>
                  <strong>{count(stage)}</strong>
                </div>
              ))}
            </div>
          </section>

          <section className="panel progress-section">
            <h2>Upcoming Deadlines</h2>

            {upcomingDeadlines.length === 0 ? (
              <p>No upcoming deadlines.</p>
            ) : (
              <div className="recent-applications">
                {upcomingDeadlines.map((application) => (
                  <div className="recent-application-row" key={application.applicationId}>
                    <div>
                    <strong>{application.jobTitle}</strong>
                    <p>{application.employer}</p>
                  </div>
                  <time className="recent-application-date" dateTime={application.deadline}>
                    {application.deadline}
                  </time>
                  <Link className="button progress-application-link" to={`/applications/${application.applicationId}`}>
                    View Application
                  </Link>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </section>
  );
}       