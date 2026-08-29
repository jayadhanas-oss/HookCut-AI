import axios from 'axios';
import { FormEvent, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatedInput } from '../components/ui/AnimatedInput';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { PageWrapper } from '../components/layout/PageWrapper';
import { useCreateProject } from '../hooks/useProjects';
import { isValidYoutubeUrl } from '../lib/validation';

export function NewProjectPage() {
  const navigate = useNavigate();
  const createProject = useCreateProject();
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [rightsConfirmed, setRightsConfirmed] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!isValidYoutubeUrl(youtubeUrl)) {
      setError('Enter a valid YouTube video URL.');
      return;
    }
    if (!rightsConfirmed) {
      setError('You must confirm you own or have permission to process this video.');
      return;
    }

    try {
      const project = await createProject.mutateAsync({
        youtube_url: youtubeUrl,
        rights_confirmed: rightsConfirmed,
      });
      navigate(`/projects/${project.id}`);
    } catch (err) {
      const message = axios.isAxiosError(err)
        ? (err.response?.data as { message?: string })?.message
        : undefined;
      setError(message ?? 'Could not submit this video. Check the URL and try again.');
    }
  };

  return (
    <PageWrapper>
      <div className="max-w-xl mx-auto pt-12 px-4">
        <GlassCard>
          <h1 className="text-2xl font-bold mb-6">New Project</h1>
          <form onSubmit={handleSubmit} className="space-y-4">
            <AnimatedInput
              label="YouTube video URL"
              type="url"
              placeholder="https://www.youtube.com/watch?v=..."
              required
              value={youtubeUrl}
              onChange={(e) => setYoutubeUrl(e.target.value)}
              error={error ?? undefined}
            />
            <label className="flex items-start gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                className="mt-1"
                checked={rightsConfirmed}
                onChange={(e) => setRightsConfirmed(e.target.checked)}
              />
              I own this video, or I have permission from the rights holder to download and process it.
            </label>
            <GradientButton type="submit" disabled={createProject.isPending}>
              {createProject.isPending ? 'Submitting...' : 'Generate Shorts'}
            </GradientButton>
          </form>
        </GlassCard>
      </div>
    </PageWrapper>
  );
}
