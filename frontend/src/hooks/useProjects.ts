import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { addGuestProjectId, getGuestProjectIds, removeGuestProjectId } from '../lib/guestProjects';
import api from '../services/api';
import type { Clip, Project } from '../types';

/** Projects this browser has created, resolved from the ids in localStorage. */
export function useGuestProjects() {
  return useQuery({
    queryKey: ['guest-projects'],
    queryFn: async () => {
      const ids = getGuestProjectIds();
      const results = await Promise.all(
        ids.map((id) =>
          api
            .get<Project>(`/api/projects/${id}`)
            .then((r) => r.data)
            .catch(() => null)
        )
      );
      return results.filter((project): project is Project => project !== null);
    },
  });
}

export function useProject(id: string | undefined, options?: { refetchInterval?: number }) {
  return useQuery({
    queryKey: ['projects', id],
    queryFn: () => api.get<Project>(`/api/projects/${id}`).then((r) => r.data),
    enabled: !!id,
    refetchInterval: options?.refetchInterval,
  });
}

export function useProjectClips(id: string | undefined) {
  return useQuery({
    queryKey: ['projects', id, 'clips'],
    queryFn: () => api.get<Clip[]>(`/api/projects/${id}/clips`).then((r) => r.data),
    enabled: !!id,
  });
}

export function useCreateProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: { youtube_url: string; rights_confirmed: boolean }) =>
      api.post<Project>('/api/projects', data).then((r) => r.data),
    onSuccess: (project) => {
      addGuestProjectId(project.id);
      qc.invalidateQueries({ queryKey: ['guest-projects'] });
    },
  });
}

export function useDeleteProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/projects/${id}`),
    onSuccess: (_data, id) => {
      removeGuestProjectId(id);
      qc.invalidateQueries({ queryKey: ['guest-projects'] });
    },
  });
}

export function clipDownloadUrl(clipId: string): string {
  return `${import.meta.env.VITE_API_URL || ''}/api/clips/${clipId}/download`;
}
