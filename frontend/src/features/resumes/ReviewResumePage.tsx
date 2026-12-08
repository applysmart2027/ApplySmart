import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router';
import { PageHeader } from '../../shared/ui/PageHeader';
import { confirmResume, resumeFileUrl } from './api';
import { ParseStatusBadge } from './ParseStatusBadge';
import type { ResumesPageState } from './ResumesPage';
import { ResumeUnavailable } from './ResumeUnavailable';
import { useResume, useResumes } from './store';
import { SECTION_TYPES, type ResumeVersion, type SectionType } from './types';
import './resumes.css';

export function ReviewResumePage() {
  const { id } = useParams();
  const resume = useResume(id);

  if (!resume) return <ResumeUnavailable reason="not-found" />;
  if (resume.parseStatus === 'Processing') return <ResumeUnavailable reason="processing" />;
  if (resume.parseStatus === 'Failed') return <ParsingFailed resume={resume} />;
  if (resume.parseStatus !== 'Needs review') return <ResumeUnavailable reason="not-reviewable" />;
  return <ReviewParsedResume resume={resume} />;
}

// Use case extension: the file could not be read, for example a scanned image with no text.
function ParsingFailed({ resume }: { resume: ResumeVersion }) {
  return (
    <>
      <Link to="/resumes" className="text-link resume-back">
        Back to My Resumes
      </Link>
      <PageHeader
        title={`Review parsed resume – ${resume.versionName}`}
        status={<ParseStatusBadge status={resume.parseStatus} />}
      />
      <div className="notice-error resolve-notice" role="alert">
        <p className="resolve-notice-title">
          <span aria-hidden="true">⚠ </span>There is nothing to review.
        </p>
        <p>{resume.failureReason || 'Parsing could not finish.'}</p>
      </div>
      <Link to={`/resumes/${resume.id}/resolve`} className="button button-primary">
        Resolve this upload
      </Link>
    </>
  );
}

function ReviewParsedResume({ resume }: { resume: ResumeVersion }) {
  const { dispatch } = useResumes();
  const navigate = useNavigate();
  const [confirming, setConfirming] = useState(false);
  const [confirmFailed, setConfirmFailed] = useState(false);

  function backToList(announcement: string) {
    navigate('/resumes', { state: { announcement } satisfies ResumesPageState });
  }

  async function confirm() {
    setConfirming(true);
    setConfirmFailed(false);
    try {
      dispatch({ type: 'updated', resume: await confirmResume(resume.id) });
      backToList(`${resume.versionName} is confirmed.`);
    } catch {
      setConfirmFailed(true);
      setConfirming(false);
    }
  }

  return (
    <>
      <Link to="/resumes" className="text-link resume-back">
        Back to My Resumes
      </Link>
      <PageHeader
        title={`Review parsed resume – ${resume.versionName}`}
        status={<ParseStatusBadge status={resume.parseStatus} />}
        subtitle="Check what was read from your file against the original, then confirm."
      />

      <div className="review-layout">
        <section className="panel review-original" aria-labelledby="review-original">
          <h2 id="review-original">Original file</h2>
          {resume.fileType === 'pdf' ? (
            <iframe
              className="review-original-frame"
              title={`Original file of ${resume.versionName}`}
              src={resumeFileUrl(resume.id)}
            />
          ) : (
            <p className="upload-muted">
              This file can’t be shown here.{' '}
              <a href={resumeFileUrl(resume.id)} className="text-link">
                Download the original file
              </a>
            </p>
          )}
        </section>

        <div className="review-sections">
          {SECTION_TYPES.map((section) => (
            <ParsedSectionCard key={section} section={section} resume={resume} />
          ))}
        </div>
      </div>

      {confirmFailed && (
        <p className="notice-error review-blocked" role="alert">
          This resume could not be confirmed. Check your connection, then try again.
        </p>
      )}

      <div className="review-actions">
        <p className="upload-muted">Confirming marks this version ready for matching.</p>
        <button
          type="button"
          className="button"
          onClick={() => backToList(`${resume.versionName} still needs review.`)}
        >
          Save draft &amp; exit
        </button>
        <button
          type="button"
          className="button button-primary"
          disabled={confirming}
          onClick={confirm}
        >
          Confirm resume
        </button>
      </div>
    </>
  );
}

function ParsedSectionCard({ section, resume }: { section: SectionType; resume: ResumeVersion }) {
  const text = resume.sections[section];
  const headingId = `review-${section}`;
  return (
    <section
      className={`panel review-section${text ? '' : ' review-section-empty'}`}
      aria-labelledby={headingId}
    >
      <h2 id={headingId}>
        {!text && <span aria-hidden="true">⚠ </span>}
        {section}
      </h2>
      {!text ? (
        <p className="upload-muted">Nothing was found for this section.</p>
      ) : section === 'Skills' && resume.skills.length > 0 ? (
        <ul className="review-skills" aria-label="Skills found">
          {resume.skills.map((skill) => (
            <li key={skill}>{skill}</li>
          ))}
        </ul>
      ) : (
        <p className="review-section-text">{text}</p>
      )}
    </section>
  );
}
