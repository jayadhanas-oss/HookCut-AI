import { Link } from 'react-router-dom';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { PageWrapper } from '../components/layout/PageWrapper';
import { useGuestProjects } from '../hooks/useProjects';
import type { ProjectStatus } from '../types';

const STATUS_LABEL: Record<ProjectStatus, string> = {
  pending: 'Queued',
  downloading: 'Downloading',
  transcribing: 'Transcribing',
  analyzing: 'Analyzing',
  cutting: 'Cutting clips',
  completed: 'Completed',
  failed: 'Failed',
};

const STATUS_BADGE: Record<ProjectStatus, string> = {
  pending: 'bg-purple-100 text-purple-700',
  downloading: 'bg-purple-100 text-purple-700',
  transcribing: 'bg-purple-100 text-purple-700',
  analyzing: 'bg-purple-100 text-purple-700',
  cutting: 'bg-purple-100 text-purple-700',
  completed: 'bg-green-100 text-green-700',
  failed: 'bg-red-100 text-red-700',
};

export function DashboardPage() {
  const { data: projects, isLoading } = useGuestProjects();

  return (
    <PageWrapper>
      <div className="max-w-4xl mx-auto pt-12 px-4 pb-16">
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-3xl font-bold">Your Shorts</h1>
            <p className="text-gray-500">Saved on this device only - no account needed.</p>
          </div>
          <Link to="/projects/new">
            <GradientButton>New Project</GradientButton>
          </Link>
        </div>

        {isLoading && <p className="text-gray-500">Loading...</p>}
        {!isLoading && projects?.length === 0 && (
          <GlassCard>
            <p className="text-gray-600">No projects yet. Paste a YouTube URL to create your first Shorts.</p>
          </GlassCard>
        )}

        <div className="space-y-4">
          {projects?.map((project) => (
            <Link
              key={project.id}
              to={project.status === 'completed' ? `/projects/${project.id}/clips` : `/projects/${project.id}`}
            >
              <GlassCard>
                <div className="flex justify-between items-center">
                  <div>
                    <p className="font-semibold">{project.video_title ?? project.youtube_url}</p>
                    <p className="text-sm text-gray-500">{new Date(project.created_at).toLocaleString()}</p>
                  </div>
                  <span className={`px-3 py-1 rounded-full text-sm ${STATUS_BADGE[project.status]}`}>
                    {STATUS_LABEL[project.status]}
                  </span>
                </div>
              </GlassCard>
            </Link>
          ))}
        </div>
      </div>
    </PageWrapper>
  );
}
