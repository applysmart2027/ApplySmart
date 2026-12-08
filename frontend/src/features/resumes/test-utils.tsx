import { render, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { expect, vi, type Mock } from 'vitest';
import { ResumesProvider, resumesRoutes } from '.';
import { todayIso } from './format';
import { sampleResumeVersions } from './sampleData';
import { emptySections, type ResumeVersion } from './types';

// What the fake backend's parser reads from every uploaded file, unless a test says otherwise.
export const parsedUpload: Partial<ResumeVersion> = {
  parseStatus: 'Needs review',
  sections: { ...emptySections(), Contact: 'Hira Ahmad', Skills: 'Python, SQL' },
  skills: ['Python', 'SQL'],
};

// Test helper: answers the resumes API the way the backend does, from an in-memory list.
// An upload stores a new version, parsed into `uploadResult`, unless `refusal` gives the response
// to send instead. Confirm marks a version that needs review as Confirmed.
export function fakeResumesBackend(
  versions: ResumeVersion[] = [],
  refusal?: () => Response,
  uploadResult: Partial<ResumeVersion> = parsedUpload,
) {
  const saved = [...versions];
  return vi.fn<typeof fetch>(async (input, init) => {
    if (init?.method !== 'POST') return Response.json(saved);
    const confirming = String(input).match(/^\/api\/resumes\/([^/]+)\/confirm\/$/);
    if (confirming) {
      const index = saved.findIndex((r) => r.id === confirming[1]);
      if (index < 0) return Response.json({ detail: 'Resume not found.' }, { status: 404 });
      if (saved[index].parseStatus !== 'Needs review') {
        return Response.json({ detail: 'Not reviewable.' }, { status: 409 });
      }
      saved[index] = { ...saved[index], parseStatus: 'Confirmed' };
      return Response.json(saved[index]);
    }
    if (refusal) return refusal();
    const form = init.body as FormData;
    const version: ResumeVersion = {
      id: String(saved.length + 1),
      versionName: String(form.get('versionName')),
      parseStatus: 'Needs review',
      isPrimary: false,
      uploaded: todayIso(),
      fileType: 'pdf',
      parseAttempts: 1,
      failureReason: '',
      sections: emptySections(),
      skills: [],
      ...uploadResult,
    };
    saved.push(version);
    return Response.json(version, { status: 201 });
  });
}

// Test helper: renders this feature's routes at `path`, starting from `initialResumes` without
// waiting for a load. Uploads go to `backend`, a fake resumes API by default.
export function renderAt(
  path: string,
  initialResumes: ResumeVersion[] = sampleResumeVersions,
  backend: Mock<typeof fetch> = fakeResumesBackend(initialResumes),
) {
  vi.stubGlobal('fetch', backend);
  const router = createMemoryRouter(resumesRoutes, { initialEntries: [path] });
  render(
    <ResumesProvider initialResumes={initialResumes}>
      <RouterProvider router={router} />
    </ResumesProvider>,
  );
  return router;
}

// Test helper: renders `path` with the versions loaded from `backend`, as the app does.
export async function renderFromApi(path: string, backend: Mock<typeof fetch>) {
  vi.stubGlobal('fetch', backend);
  const router = createMemoryRouter(resumesRoutes, { initialEntries: [path] });
  render(
    <ResumesProvider>
      <RouterProvider router={router} />
    </ResumesProvider>,
  );
  await waitFor(() => expect(screen.queryByText(/^Loading/)).not.toBeInTheDocument());
  return router;
}
