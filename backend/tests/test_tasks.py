from unittest.mock import patch

from app.models.project import Project, ProjectStatus
from app.worker import pipeline
from app.worker.tasks import process_project


def _make_project(db, user_id, rights_confirmed=True):
    project = Project(
        user_id=user_id,
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        rights_confirmed=rights_confirmed,
        status=ProjectStatus.pending,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def test_process_project_missing_project_is_noop(session_factory):
    with patch("app.worker.tasks.SessionLocal", session_factory):
        process_project(999999)  # should not raise


@patch("app.worker.tasks.storage")
@patch("app.worker.tasks.pipeline")
def test_process_project_succeeds_for_anonymous_project(mock_pipeline, mock_storage, db, session_factory):
    """Guest projects (no user_id) run through the same pipeline as authenticated ones."""
    project = _make_project(db, user_id=None)

    mock_pipeline.PipelineError = pipeline.PipelineError
    mock_pipeline.validate_url.return_value = pipeline.VideoMetadata(
        title="A Great Video", duration_seconds=300
    )
    mock_storage.source_video_path.return_value = "/tmp/source.mp4"
    mock_storage.source_audio_path.return_value = "/tmp/source.wav"
    mock_storage.clip_path.side_effect = lambda pid, i: f"/tmp/clip_{i}.mp4"
    mock_storage.captions_path.side_effect = lambda pid, i: f"/tmp/clip_{i}.srt"

    segments = [pipeline.TranscriptSegment(start=0, end=10, text="hi")]
    mock_pipeline.transcribe.return_value = segments
    moments = [pipeline.Moment(start=0, end=40, suggested_title="Title 1", hook_text="Hook 1")]
    mock_pipeline.select_moments.return_value = moments

    with patch("app.worker.tasks.SessionLocal", session_factory):
        process_project(project.id)

    updated = session_factory().query(Project).filter(Project.id == project.id).one()
    assert updated.status == ProjectStatus.completed
    assert updated.user_id is None
    assert len(updated.clips) == 1


def test_process_project_rejects_missing_rights(db, test_user, session_factory):
    project = _make_project(db, test_user.id, rights_confirmed=False)

    with patch("app.worker.tasks.SessionLocal", session_factory):
        process_project(project.id)

    updated = session_factory().query(Project).filter(Project.id == project.id).one()
    assert updated.status == ProjectStatus.failed
    assert "rights" in updated.error_message.lower()


@patch("app.worker.tasks.storage")
@patch("app.worker.tasks.pipeline")
def test_process_project_success(mock_pipeline, mock_storage, db, test_user, session_factory):
    project = _make_project(db, test_user.id)

    mock_pipeline.PipelineError = pipeline.PipelineError
    mock_pipeline.validate_url.return_value = pipeline.VideoMetadata(
        title="A Great Video", duration_seconds=300
    )
    mock_storage.source_video_path.return_value = "/tmp/source.mp4"
    mock_storage.source_audio_path.return_value = "/tmp/source.wav"
    mock_storage.clip_path.side_effect = lambda pid, i: f"/tmp/clip_{i}.mp4"
    mock_storage.captions_path.side_effect = lambda pid, i: f"/tmp/clip_{i}.srt"

    segments = [pipeline.TranscriptSegment(start=0, end=10, text="hi")]
    mock_pipeline.transcribe.return_value = segments
    moments = [
        pipeline.Moment(start=0, end=40, suggested_title="Title 1", hook_text="Hook 1"),
        pipeline.Moment(start=50, end=90, suggested_title="Title 2", hook_text="Hook 2"),
    ]
    mock_pipeline.select_moments.return_value = moments

    with patch("app.worker.tasks.SessionLocal", session_factory):
        process_project(project.id)

    verify_session = session_factory()
    updated = verify_session.query(Project).filter(Project.id == project.id).one()
    assert updated.status == ProjectStatus.completed
    assert updated.progress_percent == 100
    assert updated.video_title == "A Great Video"
    assert len(updated.clips) == 2
    assert mock_pipeline.render_clip.call_count == 2
    verify_session.close()


@patch("app.worker.tasks.storage")
@patch("app.worker.tasks.pipeline")
def test_process_project_reports_transcription_chunk_progress(
    mock_pipeline, mock_storage, db, test_user, session_factory
):
    """A long video's chunked transcription should surface 'part X of Y' progress,
    and that progress should survive a later chunk failing so the error is legible."""
    project = _make_project(db, test_user.id)
    mock_pipeline.PipelineError = pipeline.PipelineError
    mock_pipeline.validate_url.return_value = pipeline.VideoMetadata(
        title="A Long Video", duration_seconds=7200
    )
    mock_storage.source_video_path.return_value = "/tmp/source.mp4"
    mock_storage.source_audio_path.return_value = "/tmp/source.mp3"

    def fake_transcribe(audio_path, on_progress=None):
        on_progress(1, 6)
        on_progress(2, 6)
        raise pipeline.PipelineError("Transcription failed on part 3 of 6: connection reset")

    mock_pipeline.transcribe.side_effect = fake_transcribe

    with patch("app.worker.tasks.SessionLocal", session_factory):
        process_project(project.id)

    updated = session_factory().query(Project).filter(Project.id == project.id).one()
    assert updated.status == ProjectStatus.failed
    assert updated.error_message == "Transcription failed on part 3 of 6: connection reset"
    assert updated.status_message == "Transcribing part 2 of 6"


@patch("app.worker.tasks.pipeline")
def test_process_project_handles_pipeline_error(mock_pipeline, db, test_user, session_factory):
    project = _make_project(db, test_user.id)
    mock_pipeline.PipelineError = pipeline.PipelineError
    mock_pipeline.validate_url.side_effect = pipeline.PipelineError("That video is private.")

    with patch("app.worker.tasks.SessionLocal", session_factory):
        process_project(project.id)

    updated = session_factory().query(Project).filter(Project.id == project.id).one()
    assert updated.status == ProjectStatus.failed
    assert updated.error_message == "That video is private."


@patch("app.worker.tasks.pipeline")
def test_process_project_handles_unexpected_error(mock_pipeline, db, test_user, session_factory):
    project = _make_project(db, test_user.id)
    mock_pipeline.PipelineError = pipeline.PipelineError
    mock_pipeline.validate_url.side_effect = RuntimeError("boom")

    with patch("app.worker.tasks.SessionLocal", session_factory):
        process_project(project.id)

    updated = session_factory().query(Project).filter(Project.id == project.id).one()
    assert updated.status == ProjectStatus.failed
    assert updated.error_message == "An unexpected error occurred while processing this video."
