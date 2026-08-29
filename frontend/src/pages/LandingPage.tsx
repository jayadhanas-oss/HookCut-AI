import { Link } from 'react-router-dom';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { MeshBackground } from '../components/layout/MeshBackground';
import { PageWrapper } from '../components/layout/PageWrapper';

export function LandingPage() {
  return (
    <PageWrapper>
      <MeshBackground />
      <div className="max-w-3xl mx-auto text-center pt-24 px-4 pb-16">
        <h1 className="text-5xl font-bold mb-4">HookCut AI</h1>
        <p className="text-lg text-gray-600 mb-8">
          Turn long-form YouTube videos into scroll-stopping vertical Shorts, automatically.
        </p>
        <div className="flex justify-center mb-12">
          <Link to="/dashboard">
            <GradientButton>Create Shorts</GradientButton>
          </Link>
        </div>
        <GlassCard className="text-left">
          <ol className="list-decimal list-inside space-y-2 text-gray-700">
            <li>Paste a YouTube video URL you own or have permission to use</li>
            <li>HookCut AI transcribes it and finds the best hook-worthy moments</li>
            <li>Get 3-5 vertical Shorts with captions, titles, and hooks - ready to post</li>
          </ol>
        </GlassCard>
      </div>
    </PageWrapper>
  );
}
