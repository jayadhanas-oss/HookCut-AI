export type ProjectStatus =
  | 'pending'
  | 'downloading'
  | 'transcribing'
  | 'analyzing'
  | 'cutting'
  | 'completed'
  | 'failed';

export interface Project {
  id: string;
  youtube_url: string;
  video_title: string | null;
  source_duration_seconds: number | null;
  status: ProjectStatus;
  progress_percent: number;
  status_message: string | null;
  error_message: string | null;
  rights_confirmed: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface Clip {
  id: string;
  start_seconds: number;
  end_seconds: number;
  suggested_title: string;
  hook_text: string;
  order_index: number;
}
