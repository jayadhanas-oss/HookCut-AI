import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { DashboardPage } from './pages/DashboardPage';
import { LandingPage } from './pages/LandingPage';
import { NewProjectPage } from './pages/NewProjectPage';
import { ProjectClipsPage } from './pages/ProjectClipsPage';
import { ProjectStatusPage } from './pages/ProjectStatusPage';

const queryClient = new QueryClient();

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/projects/new" element={<NewProjectPage />} />
          <Route path="/projects/:id" element={<ProjectStatusPage />} />
          <Route path="/projects/:id/clips" element={<ProjectClipsPage />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
