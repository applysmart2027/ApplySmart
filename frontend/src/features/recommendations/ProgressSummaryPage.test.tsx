import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import { MemoryRouter } from 'react-router';
import { ProgressSummaryPage } from './ProgressSummaryPage';

const summary = {
  countsByStage: {
    Saved: 1,
    Applied: 2,
    Interview: 1,
    Offer: 1,
    Rejected: 1,
    Withdrawn: 1,
  },
  responseRate: 60,
  upcomingDeadlines: [
    {
      applicationId: 12,
      jobTitle: 'Cloud Developer Intern',
      employer: 'Deloitte',
      deadline: '2027-01-15',
    },
  ],
};

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function renderSummary() {
  render(
    <MemoryRouter>
      <ProgressSummaryPage />
    </MemoryRouter>,
  );
}

test('a student can review their application progress', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(summary)));

  renderSummary();

  expect(screen.getByRole('status')).toHaveTextContent('Loading');
  expect(await screen.findByText('60%')).toBeInTheDocument();

  const metric = screen.getByText('Tracked Applications').parentElement!;
  expect(within(metric).getByText('7')).toBeInTheDocument();
});

test('upcoming deadlines show the application details', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(summary)));

  renderSummary();

  expect(await screen.findByText('Cloud Developer Intern')).toBeInTheDocument();
  expect(screen.getByText('Deloitte')).toBeInTheDocument();
  expect(screen.getByText('2027-01-15')).toBeInTheDocument();

  expect(screen.getByRole('link', { name: 'View Application' })).toHaveAttribute(
    'href',
    '/applications/12',
  );
});

test('a student without applications sees an empty summary', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({
    countsByStage: {},
    responseRate: 0,
    upcomingDeadlines: [],
  })));

  renderSummary();

  expect(await screen.findByText('No upcoming deadlines.')).toBeInTheDocument();
  expect(screen.getByText('0%')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Create an application' })).toBeInTheDocument();
});

test('a student can retry when progress fails to load', async () => {
  const fetch = vi.fn()
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockResolvedValueOnce(Response.json(summary));

  vi.stubGlobal('fetch', fetch);
  renderSummary();
  expect(await screen.findByRole('alert')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('60%')).toBeInTheDocument();
  expect(fetch).toHaveBeenCalledTimes(2);
});

test('a student can print their progress summary', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(summary)));

  const print = vi.spyOn(window, 'print').mockImplementation(() => {});
  renderSummary();
  expect(screen.getByRole('button', { name: 'Download PDF' })).toBeDisabled();
  await screen.findByText('60%');
  fireEvent.click(screen.getByRole('button', { name: 'Download PDF' }));
  expect(print).toHaveBeenCalledOnce();
});