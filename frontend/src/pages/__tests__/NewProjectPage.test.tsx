import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from '../../services/api';
import { NewProjectPage } from '../NewProjectPage';

vi.mock('../../services/api', () => ({
  default: { post: vi.fn() },
}));

function renderPage() {
  const queryClient = new QueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <NewProjectPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe('NewProjectPage - anonymous submission', () => {
  beforeEach(() => {
    vi.mocked(api.post).mockReset();
  });

  it('does not require sign-in - the form renders without any auth prompt', () => {
    renderPage();
    expect(screen.queryByText(/sign in/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/log ?in/i)).not.toBeInTheDocument();
  });

  it('blocks submission with an invalid YouTube URL and never calls the API', async () => {
    const user = userEvent.setup();
    renderPage();

    await user.type(screen.getByPlaceholderText(/youtube.com\/watch/i), 'https://example.com/video');
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: /generate shorts/i }));

    expect(await screen.findByText(/enter a valid youtube video url/i)).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
  });

  it('requires the content-rights checkbox even with a valid URL', async () => {
    const user = userEvent.setup();
    renderPage();

    await user.type(
      screen.getByPlaceholderText(/youtube.com\/watch/i),
      'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
    );
    await user.click(screen.getByRole('button', { name: /generate shorts/i }));

    expect(await screen.findByText(/confirm you own or have permission/i)).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
  });

  it('submits with a valid URL and confirmed rights, with no Authorization header needed', async () => {
    vi.mocked(api.post).mockResolvedValue({
      data: { id: 'abc-123', youtube_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ' },
    });
    const user = userEvent.setup();
    renderPage();

    await user.type(
      screen.getByPlaceholderText(/youtube.com\/watch/i),
      'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
    );
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: /generate shorts/i }));

    expect(api.post).toHaveBeenCalledWith('/api/projects', {
      youtube_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
      rights_confirmed: true,
    });
  });
});
