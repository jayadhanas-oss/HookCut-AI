from sqlalchemy.orm import Session

from app.celery_app import celery_app
from app.database import SessionLocal
from app.models.clip import Clip
from app.models.project import Project, ProjectStatus
from app.worker import pipeline, storage


def _set_status(
    db: Session,
    project: Project,
    status: ProjectStatus,
    progress: int,
    message: str | None = None,
) -> None:
    project.status = status
    project.progress_percent = progress
    project.status_message = message
    db.commit()


def _fail(db: Session, project: Project, message: str) -> None:
    project.status = ProjectStatus.failed
    project.error_message = message
    db.commit()


@celery_app.task(name="process_project")
def process_project(project_id: int) -> None:
    db = SessionLocal()
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            return

        if not project.rights_confirmed:
            _fail(db, project, "Content rights were not confirmed for this project.")
            return

        try:
            _set_status(db, project, ProjectStatus.downloading, 5)
            metadata = pipeline.validate_url(project.youtube_url)
            project.video_title = metadata.title
            project.source_duration_seconds = metadata.duration_seconds
            db.commit()

            video_path = storage.source_video_path(project.id)
            pipeline.download_video(project.youtube_url, video_path)
            _set_status(db, project, ProjectStatus.downloading, 25)

            audio_path = storage.source_audio_path(project.id)
            pipeline.extract_audio(video_path, audio_path)

            _set_status(db, project, ProjectStatus.transcribing, 40)

            def _on_transcription_progress(part: int, total: int) -> None:
                message = f"Transcribing part {part} of {total}" if total > 1 else "Transcribing"
                _set_status(
                    db, project, ProjectStatus.transcribing, 40 + int(20 * part / total), message
                )

            segments = pipeline.transcribe(audio_path, on_progress=_on_transcription_progress)

            _set_status(db, project, ProjectStatus.analyzing, 60)
            moments = pipeline.select_moments(segments, metadata.duration_seconds)

            _set_status(db, project, ProjectStatus.cutting, 75)
            for index, moment in enumerate(moments):
                out_path = storage.clip_path(project.id, index)
                srt_path = storage.captions_path(project.id, index)
                pipeline.render_clip(video_path, moment, segments, out_path, srt_path)
                db.add(
                    Clip(
                        project_id=project.id,
                        file_path=out_path,
                        start_seconds=moment.start,
                        end_seconds=moment.end,
                        suggested_title=moment.suggested_title,
                        hook_text=moment.hook_text,
                        order_index=index,
                    )
                )
                project.progress_percent = 75 + int(20 * (index + 1) / len(moments))
                db.commit()

            project.status = ProjectStatus.completed
            project.progress_percent = 100
            db.commit()
        except pipeline.PipelineError as exc:
            _fail(db, project, str(exc))
        except Exception:
            _fail(db, project, "An unexpected error occurred while processing this video.")
    finally:
        db.close()
