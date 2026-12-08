import { fireEvent, screen, within } from '@testing-library/react';
import { expect, test } from 'vitest';
import { sampleResumeVersions } from './sampleData';
import { fakeResumesBackend, renderAt } from './test-utils';

// Scenarios from the Review Parsed Resume test plan: review a parsed resume, resume still
// processing, another student's resume, unreadable file.
const reviewPath = '/resumes/res-2/review';

function section(name: string) {
  return within(screen.getByRole('region', { name: new RegExp(`^(⚠ )?${name}$`) }));
}

test('the Review link on the list opens this page for that version', () => {
  const router = renderAt('/resumes');

  fireEvent.click(screen.getByRole('link', { name: 'Review Cloud Co-op' }));

  expect(router.state.location.pathname).toBe(reviewPath);
  expect(
    screen.getByRole('heading', { level: 1, name: 'Review parsed resume – Cloud Co-op' }),
  ).toBeInTheDocument();
});

test('each section shows the text read from the file, in the wireframe order', () => {
  renderAt(reviewPath);

  const headings = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent);
  expect(headings).toEqual([
    'Original file',
    'Contact',
    '⚠ Summary',
    'Education',
    'Experience',
    'Skills',
    '⚠ Projects',
  ]);
  expect(section('Contact').getByText(/hira@example.com/)).toBeInTheDocument();
  expect(section('Education').getByText(/Hons. BCS \(Cloud Computing\), 2027/)).toBeInTheDocument();
  expect(section('Experience').getByText(/Co-op Developer, ABC Corp/)).toBeInTheDocument();
});

test('the skills are listed one by one', () => {
  renderAt(reviewPath);

  const skills = within(section('Skills').getByRole('list', { name: 'Skills found' }));
  expect(skills.getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    'Python',
    'React',
    'Django',
    'AWS',
    'PostgreSQL',
  ]);
});

test('a section parsing did not find is flagged as empty', () => {
  renderAt(reviewPath);

  expect(section('Projects').getByText('Nothing was found for this section.')).toBeInTheDocument();
  expect(section('Skills').queryByText('Nothing was found for this section.')).toBeNull();
});

test('the original file is shown beside the sections', () => {
  renderAt(reviewPath);

  expect(screen.getByTitle('Original file of Cloud Co-op')).toHaveAttribute(
    'src',
    '/api/resumes/res-2/file/',
  );
});

test('a DOCX original is offered as a download instead', () => {
  const resumes = sampleResumeVersions.map((r) =>
    r.id === 'res-2' ? { ...r, fileType: 'docx' } : r,
  );
  renderAt(reviewPath, resumes);

  expect(screen.getByRole('link', { name: 'Download the original file' })).toHaveAttribute(
    'href',
    '/api/resumes/res-2/file/',
  );
});

test('confirming saves the version as Confirmed and returns to the list', async () => {
  const backend = fakeResumesBackend(sampleResumeVersions);
  const router = renderAt(reviewPath, sampleResumeVersions, backend);

  fireEvent.click(screen.getByRole('button', { name: 'Confirm resume' }));

  const row = within(await screen.findByRole('row', { name: /Cloud Co-op/ }));
  expect(router.state.location.pathname).toBe('/resumes');
  expect(row.getByText('Confirmed')).toBeInTheDocument();
  expect(screen.getByRole('status')).toHaveTextContent('Cloud Co-op is confirmed.');
  const [url, init] = backend.mock.calls[0];
  expect(url).toBe('/api/resumes/res-2/confirm/');
  expect(init?.method).toBe('POST');
});

test('when confirming fails the page stays and says so', async () => {
  const failing = fakeResumesBackend([]); // the backend does not know this version
  const router = renderAt(reviewPath, sampleResumeVersions, failing);

  fireEvent.click(screen.getByRole('button', { name: 'Confirm resume' }));

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'This resume could not be confirmed. Check your connection, then try again.',
  );
  expect(router.state.location.pathname).toBe(reviewPath);
  expect(screen.getByRole('button', { name: 'Confirm resume' })).toBeEnabled();
});

test('Save draft & exit leaves the version waiting for review', () => {
  const router = renderAt(reviewPath);

  fireEvent.click(screen.getByRole('button', { name: 'Save draft & exit' }));

  expect(router.state.location.pathname).toBe('/resumes');
  expect(
    within(screen.getByRole('row', { name: /Cloud Co-op/ })).getByText('Needs review'),
  ).toBeInTheDocument();
  expect(screen.getByRole('status')).toHaveTextContent('Cloud Co-op still needs review.');
});

test('a resume still processing says so instead of showing sections', () => {
  renderAt('/resumes/res-3/review');

  expect(screen.getByRole('heading', { level: 1, name: 'Still processing' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Confirm resume' })).not.toBeInTheDocument();
});

test('a file with no readable text shows the reason and how to resolve it', () => {
  renderAt('/resumes/res-4/review');

  expect(screen.getByRole('alert')).toHaveTextContent(
    'No text could be read from this file. It may be a scanned image. Upload a PDF with selectable text.',
  );
  expect(screen.getByRole('link', { name: 'Resolve this upload' })).toHaveAttribute(
    'href',
    '/resumes/res-4/resolve',
  );
  expect(screen.queryByRole('button', { name: 'Confirm resume' })).not.toBeInTheDocument();
});

test('a confirmed version has nothing left to review', () => {
  renderAt('/resumes/res-1/review');

  expect(screen.getByRole('heading', { level: 1, name: 'Nothing to review' })).toBeInTheDocument();
});

test('another student’s version, or one that does not exist, shows not found', () => {
  // The list holds only the signed-in student's versions, so another student's id is unknown.
  renderAt('/resumes/42/review');

  expect(screen.getByRole('heading', { level: 1, name: 'Resume not found' })).toBeInTheDocument();
});
