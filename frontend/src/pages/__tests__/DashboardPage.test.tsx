import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { addGuestProjectId } from '../../lib/guestProjects';
import api from '../../services/api';
import { DashboardPage } from '../DashboardPage';

vi.mock('../../services/api', () => ({
  default: { get: vi.fn() },
}));

function renderPage() {
  const queryClient = new QueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe('DashboardPage - guest history', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.mocked(api.get).mockReset();
  });

  it('renders with no account/login UI', async () => {
    renderPage();
    expect(screen.queryByText(/log out/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/sign in/i)).not.toBeInTheDocument();
    expect(await screen.findByText(/no projects yet/i)).toBeInTheDocument();
    expect(api.get).not.toHaveBeenCalled();
  });

  it('only resolves the specific ids stored in this browser, never a "list all" call', async () => {
    const knownId = '11111111-1111-1111-1111-111111111111';
    addGuestProjectId(knownId);
    vi.mocked(api.get).mockResolvedValue({
      data: {
        id: knownId,
        youtube_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
        video_title: 'Test Video',
        status: 'completed',
        created_at: new Date().toISOString(),
      },
    });

    renderPage();

    await waitFor(() => expect(screen.getByText('Test Video')).toBeInTheDocument());

    expect(api.get).toHaveBeenCalledTimes(1);
    expect(api.get).toHaveBeenCalledWith(`/api/projects/${knownId}`);
  });

  it('drops an id from this browser localStorage that the backend no longer recognizes', async () => {
    addGuestProjectId('does-not-exist-anymore');
    vi.mocked(api.get).mockRejectedValue(new Error('Not Found'));

    renderPage();

    expect(await screen.findByText(/no projects yet/i)).toBeInTheDocument();
  });
});
