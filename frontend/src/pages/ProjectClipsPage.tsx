import { Link, useParams } from 'react-router-dom';
import { GlassCard } from '../components/ui/GlassCard';
import { PageWrapper } from '../components/layout/PageWrapper';
import { clipDownloadUrl, useProject, useProjectClips } from '../hooks/useProjects';

export function ProjectClipsPage() {
  const { id } = useParams();
  const { data: project } = useProject(id);
  const { data: clips } = useProjectClips(id);

  return (
    <PageWrapper>
      <div className="max-w-5xl mx-auto pt-12 px-4 pb-16">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-2xl font-bold">{project?.video_title ?? 'Your Shorts'}</h1>
          <Link to="/dashboard" className="text-purple-600">
            Back to dashboard
          </Link>
        </div>
        {project && (
          <p className="text-sm text-gray-500 mb-6 break-all">
            Source:{' '}
            <a className="underline" href={project.youtube_url} target="_blank" rel="noreferrer">
              {project.youtube_url}
            </a>
          </p>
        )}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {clips?.map((clip) => (
            <GlassCard key={clip.id}>
              <video
                controls
                className="w-full rounded-xl mb-3 aspect-[9/16] bg-black"
                src={clipDownloadUrl(clip.id)}
              />
              <h2 className="font-semibold">{clip.suggested_title}</h2>
              <p className="text-sm text-gray-600 mb-3">{clip.hook_text}</p>
              <a href={clipDownloadUrl(clip.id)} download className="text-purple-600 font-medium text-sm">
                Download MP4
              </a>
            </GlassCard>
          ))}
        </div>
      </div>
    </PageWrapper>
  );
}
