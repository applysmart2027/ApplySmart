import { fireEvent, screen } from '@testing-library/react';
import { expect, test, vi } from 'vitest';
import { fakeRecordsBackend, fill, heading, renderAt, submit } from './test-utils';

const POSTING =
  'Junior Developer\nNorthwind Labs is hiring in Toronto, ON. Apply by January 15, 2027.';

// Answers the import endpoint with `reply` and everything else like the records backend.
function backendWithImport(reply: Response) {
  const records = fakeRecordsBackend();
  return vi.fn<typeof fetch>(async (input, init) =>
    input === '/api/applications/import-posting/' ? reply : records(input, init),
  );
}

const found = () =>
  Response.json({
    jobTitle: 'Junior Developer',
    employer: 'Northwind Labs',
    location: 'Toronto, ON',
    deadline: '2027-01-15',
    skills: ['SQL', 'React'],
  });

async function pasteAndFill(text: string) {
  fireEvent.click(screen.getByText('Fill from a job posting (optional)'));
  fill('Job posting text', text);
  submit('Fill fields');
}

test('filling from a posting fills the empty fields and saves the posting with the record', async () => {
  const { fetchMock } = await renderAt('/applications/new', backendWithImport(found()));

  await pasteAndFill(POSTING);

  expect(await screen.findByRole('status')).toHaveTextContent(
    'Filled from the posting: job title, employer, location, deadline. Check them before saving.',
  );
  expect(screen.getByRole('status')).toHaveTextContent(
    'Skills found: SQL, React (saved with the record).',
  );
  expect(screen.getByLabelText('Job title (required)')).toHaveValue('Junior Developer');
  expect(screen.getByLabelText('Employer (required)')).toHaveValue('Northwind Labs');
  expect(screen.getByLabelText('Location')).toHaveValue('Toronto, ON');
  expect(screen.getByLabelText('Deadline')).toHaveValue('2027-01-15');
  expect(JSON.parse(fetchMock.mock.calls[1][1]?.body as string)).toEqual({ postingText: POSTING });

  submit('Save application');

  expect(await screen.findByRole('row', { name: /Junior Developer/ })).toBeInTheDocument();
  expect(JSON.parse(fetchMock.mock.calls[2][1]?.body as string)).toMatchObject({
    location: 'Toronto, ON',
    postingText: POSTING,
    skills: ['SQL', 'React'],
  });
});

test('fields the student already typed are kept', async () => {
  await renderAt('/applications/new', backendWithImport(found()));
  fill('Job title (required)', 'Software Developer Co-op');

  await pasteAndFill(POSTING);

  expect(await screen.findByRole('status')).toHaveTextContent(
    'Filled from the posting: employer, location, deadline.',
  );
  expect(screen.getByLabelText('Job title (required)')).toHaveValue('Software Developer Co-op');
});

test('a posting with no details shows the reason and the form can still be saved by hand', async () => {
  const noFields = Response.json(
    { detail: 'No job details were found in this text. Fill in the fields yourself.' },
    { status: 422 },
  );
  await renderAt('/applications/new', backendWithImport(noFields));

  await pasteAndFill('Mix the flour and sugar, then bake for 20 minutes.');

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'No job details were found in this text. Fill in the fields yourself.',
  );
  expect(screen.getByLabelText('Job title (required)')).toHaveValue('');
  fill('Job title (required)', 'Data Engineer');
  fill('Employer (required)', 'Maplestone Robotics');
  submit('Save application');

  expect(await screen.findByRole('row', { name: /Data Engineer/ })).toBeInTheDocument();
  expect(heading()).toHaveTextContent('Application Records');
});
