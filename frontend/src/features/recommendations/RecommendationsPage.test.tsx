import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, expect, test, vi } from 'vitest';
import { RecommendationsPage } from './RecommendationsPage';
import type { RecommendationPreferences } from './types';

afterEach(() => vi.unstubAllGlobals());

const emptyPreferences: RecommendationPreferences = {
  jobTypes: [],
  locations: [],
  industries: [],
  experienceLevels: [],
};

function renderPage(changes: Partial<RecommendationPreferences> = {}) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(Response.json({ ...emptyPreferences, ...changes })),
  );
  render(
    <MemoryRouter>
      <RecommendationsPage />
    </MemoryRouter>,
  );
}

test('all jobs are shown when no preferences are selected', async () => {
  renderPage();

  expect(await screen.findByText('Tech Support Technician')).toBeInTheDocument();
  expect(screen.getAllByRole('article')).toHaveLength(4);
});

test('jobs are filtered based on the students saved preferences', async () => {
  renderPage({ jobTypes: ['Co-op'] });

  expect(await screen.findByText('Software Engineer Co-op')).toBeInTheDocument();
  expect(screen.getByText('Developer Co-op')).toBeInTheDocument();
  expect(screen.getAllByRole('article')).toHaveLength(2);
});

test('jobs in order by how well they match preferences', async () => {
  renderPage({
    jobTypes: ['Co-op'],
    locations: ['Toronto'],
    industries: ['Software'],
    experienceLevels: ['Entry Level'],
  });

  await screen.findByText('Software Engineer Co-op');

  const jobs = screen.getAllByRole('article');

  expect(jobs).toHaveLength(4);
  expect(jobs[0]).toHaveTextContent('Software Engineer Co-op');
  expect(jobs[1]).toHaveTextContent('Developer Co-op');
  expect(jobs[2]).toHaveTextContent('Computer Science Intern');
  expect(jobs[3]).toHaveTextContent('Tech Support Technician');
});

test('a student can search recommended jobs', async () => {
  renderPage();
  await screen.findByText('Software Engineer Co-op');

  fireEvent.change(screen.getByRole('searchbox'), {
    target: { value: 'Microsoft' },
  });

  expect(screen.getByText('Computer Science Intern')).toBeInTheDocument();
  expect(screen.getAllByRole('article')).toHaveLength(1);
});

test('no matching jobs displays an empty state', async () => {
  renderPage({ experienceLevels: ['Senior'] });

  expect(await screen.findByText('No recommended jobs found')).toBeInTheDocument();
});

test('a failed request displays an error message', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('Failed to fetch')));

  render(
    <MemoryRouter>
      <RecommendationsPage />
    </MemoryRouter>,
  );
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Failed to load recommendation preferences.',
  );
});