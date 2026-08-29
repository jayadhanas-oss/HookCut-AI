import { useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { GlassCard } from '../components/ui/GlassCard';
import { PageWrapper } from '../components/layout/PageWrapper';
import { useProject } from '../hooks/useProjects';

const STEPS = ['pending', 'downloading', 'transcribing', 'analyzing', 'cutting', 'completed'];

export function ProjectStatusPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: project } = useProject(id, { refetchInterval: 3000 });

  useEffect(() => {
    if (project?.status === 'completed') {
      navigate(`/projects/${id}/clips`);
    }
  }, [project?.status, id, navigate]);

  if (!project) {
    return (
      <PageWrapper>
        <div className="max-w-xl mx-auto pt-12 px-4">
          <GlassCard>Loading...</GlassCard>
        </div>
      </PageWrapper>
    );
  }

  const currentStepIndex = STEPS.indexOf(project.status);

  return (
    <PageWrapper>
      <div className="max-w-xl mx-auto pt-12 px-4">
        <GlassCard>
          <h1 className="text-2xl font-bold mb-2">{project.video_title ?? 'Processing your video'}</h1>
          <p className="text-gray-500 mb-6 break-all">{project.youtube_url}</p>

          {project.status === 'failed' ? (
            <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-4">
              <p className="font-semibold">Something went wrong</p>
              <p className="text-sm mt-1">{project.error_message}</p>
            </div>
          ) : (
            <>
              <div className="w-full bg-gray-100 rounded-full h-3 mb-2">
                <div
                  className="bg-gradient-to-r from-purple-500 to-pink-500 h-3 rounded-full transition-all"
                  style={{ width: `${project.progress_percent}%` }}
                />
              </div>
              <p className="text-sm text-gray-600">
                Step {Math.max(currentStepIndex, 0) + 1} of {STEPS.length}:{' '}
                {project.status_message ?? project.status}
              </p>
            </>
          )}
        </GlassCard>
      </div>
    </PageWrapper>
  );
}
