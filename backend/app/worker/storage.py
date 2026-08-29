import os

from app.config import settings


def project_dir(project_id: int) -> str:
    path = os.path.join(settings.STORAGE_PATH, str(project_id))
    os.makedirs(path, exist_ok=True)
    return path


def source_video_path(project_id: int) -> str:
    return os.path.join(project_dir(project_id), "source.mp4")


def source_audio_path(project_id: int) -> str:
    return os.path.join(project_dir(project_id), "source.mp3")


def clip_path(project_id: int, index: int) -> str:
    return os.path.join(project_dir(project_id), f"clip_{index}.mp4")


def captions_path(project_id: int, index: int) -> str:
    return os.path.join(project_dir(project_id), f"clip_{index}.srt")
