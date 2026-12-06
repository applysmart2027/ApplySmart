import { useState } from 'react';
import { importJobPosting } from './api';
import type { ApplicationDraft } from './types';

const FILLABLE = [
  ['jobTitle', 'job title'],
  ['employer', 'employer'],
  ['location', 'location'],
  ['deadline', 'deadline'],
] as const;

type Result = { filled: string[]; skills: string[] } | { error: string };

export function PastePostingPanel({
  draft,
  onFill,
}: {
  draft: ApplicationDraft;
  onFill: (draft: ApplicationDraft) => void;
}) {
  const [text, setText] = useState('');
  const [reading, setReading] = useState(false);
  const [result, setResult] = useState<Result>();

  async function fill() {
    setReading(true);
    try {
      const found = await importJobPosting(text);
      // Fields the student already typed win over what the posting says.
      const filled = FILLABLE.filter(([key]) => !draft[key].trim() && found[key]);
      const next = { ...draft, postingText: text, skills: found.skills };
      for (const [key] of filled) next[key] = found[key];
      onFill(next);
      setResult({ filled: filled.map(([, label]) => label), skills: found.skills });
    } catch (error) {
      setResult({ error: (error as Error).message });
    }
    setReading(false);
  }

  return (
    <details className="posting-import">
      <summary>Fill from a job posting (optional)</summary>
      <div className="field">
        <label htmlFor="posting-text">Job posting text</label>
        <textarea
          id="posting-text"
          rows={8}
          placeholder="Paste the full job posting text here..."
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </div>
      <button type="button" className="button" disabled={reading} onClick={fill}>
        Fill fields
      </button>
      {result && 'error' in result && (
        <p className="notice-error" role="alert">
          {result.error}
        </p>
      )}
      {result && 'filled' in result && (
        <div className="posting-notice" role="status">
          <p>
            {result.filled.length
              ? `Filled from the posting: ${result.filled.join(', ')}. Check them before saving.`
              : 'Your typed fields were kept. Nothing was replaced.'}
          </p>
          {result.skills.length > 0 && (
            <p>Skills found: {result.skills.join(', ')} (saved with the record).</p>
          )}
        </div>
      )}
    </details>
  );
}
