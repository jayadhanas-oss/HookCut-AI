import os
import tempfile
from unittest.mock import MagicMock, patch

import pytest

from app.worker import pipeline


def test_validate_url_rejects_non_youtube():
    with pytest.raises(pipeline.PipelineError):
        pipeline.validate_url("https://example.com/video")


@patch("app.worker.pipeline.yt_dlp.YoutubeDL")
def test_validate_url_returns_metadata(mock_ydl_cls):
    mock_ydl = MagicMock()
    mock_ydl.extract_info.return_value = {"title": "My Video", "duration": 120}
    mock_ydl_cls.return_value.__enter__.return_value = mock_ydl

    metadata = pipeline.validate_url("https://www.youtube.com/watch?v=abc123def45")
    assert metadata.title == "My Video"
    assert metadata.duration_seconds == 120


@patch("app.worker.pipeline.yt_dlp.YoutubeDL")
def test_validate_url_rejects_zero_duration(mock_ydl_cls):
    mock_ydl = MagicMock()
    mock_ydl.extract_info.return_value = {"title": "Live stream", "duration": 0}
    mock_ydl_cls.return_value.__enter__.return_value = mock_ydl

    with pytest.raises(pipeline.PipelineError):
        pipeline.validate_url("https://www.youtube.com/watch?v=abc123def45")


def test_select_moments_requires_segments():
    with pytest.raises(pipeline.PipelineError):
        pipeline.select_moments([], 600)


@patch("app.worker.pipeline.OpenAI")
def test_select_moments_parses_response(mock_openai_cls):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.choices[0].message.content = (
        '{"moments": [{"start": 10, "end": 50, "suggested_title": "Big reveal", '
        '"hook_text": "Wait for it"}]}'
    )
    mock_client.chat.completions.create.return_value = mock_response
    mock_openai_cls.return_value = mock_client

    segments = [pipeline.TranscriptSegment(start=0, end=60, text="hello world")]
    moments = pipeline.select_moments(segments, 600)

    assert len(moments) == 1
    assert moments[0].suggested_title == "Big reveal"
    assert moments[0].hook_text == "Wait for it"


@patch("app.worker.pipeline.OpenAI")
def test_select_moments_drops_too_short_clips_and_falls_back(mock_openai_cls):
    """A too-short AI moment is dropped, but the project must not fail: the
    deterministic 20/50/80% fallback kicks in instead."""
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.choices[0].message.content = (
        '{"moments": [{"start": 10, "end": 12, "suggested_title": "Too short", '
        '"hook_text": "nope"}]}'
    )
    mock_client.chat.completions.create.return_value = mock_response
    mock_openai_cls.return_value = mock_client

    segments = [pipeline.TranscriptSegment(start=0, end=60, text="hello world")]
    moments = pipeline.select_moments(segments, 600)

    assert len(moments) >= 1
    assert all(m.end - m.start >= 5 for m in moments)


@patch("app.worker.pipeline.OpenAI")
def test_select_moments_falls_back_on_invalid_ai_response(mock_openai_cls):
    """Malformed/non-JSON AI output must not fail the project either."""
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "not valid json"
    mock_client.chat.completions.create.return_value = mock_response
    mock_openai_cls.return_value = mock_client

    segments = [
        pipeline.TranscriptSegment(start=0, end=40, text="Intro segment here"),
        pipeline.TranscriptSegment(start=1150, end=1190, text="Middle segment here"),
        pipeline.TranscriptSegment(start=2300, end=2340, text="Ending segment here"),
    ]
    moments = pipeline.select_moments(segments, 2880)

    assert len(moments) >= 1
    assert moments[0].hook_text in {
        "Intro segment here",
        "Middle segment here",
        "Ending segment here",
    }


@patch("app.worker.pipeline.OpenAI")
def test_select_moments_falls_back_on_zero_moments(mock_openai_cls):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.choices[0].message.content = '{"moments": []}'
    mock_client.chat.completions.create.return_value = mock_response
    mock_openai_cls.return_value = mock_client

    segments = [
        pipeline.TranscriptSegment(start=0, end=40, text="Intro segment here"),
        pipeline.TranscriptSegment(start=1150, end=1190, text="Middle segment here"),
        pipeline.TranscriptSegment(start=2300, end=2340, text="Ending segment here"),
    ]
    moments = pipeline.select_moments(segments, 2880)  # 48-minute video

    assert 1 <= len(moments) <= 3
    starts = [m.start for m in moments]
    assert starts == sorted(starts)
    for m in moments:
        assert 0 <= m.start < m.end <= 2880
        assert 30 <= m.end - m.start <= 45
        assert m.hook_text and m.suggested_title
    # Clips should not overlap.
    for a, b in zip(moments, moments[1:]):
        assert a.end <= b.start


def test_segments_in_range_filters_by_overlap():
    segments = [
        pipeline.TranscriptSegment(start=0, end=10, text="a"),
        pipeline.TranscriptSegment(start=15, end=25, text="b"),
        pipeline.TranscriptSegment(start=40, end=50, text="c"),
    ]
    result = pipeline._segments_in_range(segments, 10, 30)
    assert [s.text for s in result] == ["b"]


def test_format_srt_timestamp():
    assert pipeline._format_srt_timestamp(0) == "00:00:00,000"
    assert pipeline._format_srt_timestamp(65.5) == "00:01:05,500"


@patch("app.worker.pipeline.subprocess.run")
def test_extract_audio_success(mock_run):
    mock_run.return_value = MagicMock(returncode=0)
    pipeline.extract_audio("in.mp4", "out.wav")
    mock_run.assert_called_once()


@patch("app.worker.pipeline.subprocess.run")
def test_extract_audio_failure_raises(mock_run):
    mock_run.return_value = MagicMock(returncode=1, stderr="boom")
    with pytest.raises(pipeline.PipelineError):
        pipeline.extract_audio("in.mp4", "out.wav")


@patch("app.worker.pipeline.yt_dlp.YoutubeDL")
def test_download_video_success(mock_ydl_cls):
    mock_ydl = MagicMock()
    mock_ydl_cls.return_value.__enter__.return_value = mock_ydl
    pipeline.download_video("https://www.youtube.com/watch?v=abc123def45", "out.mp4")
    mock_ydl.download.assert_called_once()


@patch("app.worker.pipeline.yt_dlp.YoutubeDL")
def test_download_video_failure_raises(mock_ydl_cls):
    mock_ydl = MagicMock()
    mock_ydl.download.side_effect = RuntimeError("network error")
    mock_ydl_cls.return_value.__enter__.return_value = mock_ydl
    with pytest.raises(pipeline.PipelineError):
        pipeline.download_video("https://www.youtube.com/watch?v=abc123def45", "out.mp4")


@patch("app.worker.pipeline.OpenAI")
def test_transcribe_success(mock_openai_cls, tmp_path):
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"fake")

    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.segments = [{"start": 0.0, "end": 5.0, "text": " hello "}]
    mock_client.audio.transcriptions.create.return_value = mock_response
    mock_openai_cls.return_value = mock_client

    segments = pipeline.transcribe(str(audio_file))
    assert segments == [pipeline.TranscriptSegment(start=0.0, end=5.0, text="hello")]


class _FakeSDKSegment:
    """Stands in for the OpenAI SDK's Pydantic TranscriptionSegment model."""

    def __init__(self, start, end, text):
        self.start = start
        self.end = end
        self.text = text

    def model_dump(self):
        return {"start": self.start, "end": self.end, "text": self.text}


class _PlainAttrSegment:
    """An attribute-only object with no model_dump, to exercise the getattr fallback."""

    def __init__(self, start, end, text):
        self.start = start
        self.end = end
        self.text = text


@patch("app.worker.pipeline.OpenAI")
def test_transcribe_handles_sdk_pydantic_segments(mock_openai_cls, tmp_path):
    audio_file = tmp_path / "audio.mp3"
    audio_file.write_bytes(b"fake")

    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.segments = [_FakeSDKSegment(0.0, 5.0, " hello ")]
    mock_client.audio.transcriptions.create.return_value = mock_response
    mock_openai_cls.return_value = mock_client

    segments = pipeline.transcribe(str(audio_file))
    assert segments == [pipeline.TranscriptSegment(start=0.0, end=5.0, text="hello")]


@patch("app.worker.pipeline.OpenAI")
def test_transcribe_handles_plain_attribute_segments(mock_openai_cls, tmp_path):
    audio_file = tmp_path / "audio.mp3"
    audio_file.write_bytes(b"fake")

    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.segments = [_PlainAttrSegment(1.0, 6.5, "world ")]
    mock_client.audio.transcriptions.create.return_value = mock_response
    mock_openai_cls.return_value = mock_client

    segments = pipeline.transcribe(str(audio_file))
    assert segments == [pipeline.TranscriptSegment(start=1.0, end=6.5, text="world")]


@patch("app.worker.pipeline.OpenAI")
def test_transcribe_failure_raises(mock_openai_cls, tmp_path):
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"fake")

    mock_client = MagicMock()
    mock_client.audio.transcriptions.create.side_effect = RuntimeError("api down")
    mock_openai_cls.return_value = mock_client

    with pytest.raises(pipeline.PipelineError):
        pipeline.transcribe(str(audio_file))


def test_target_chunk_size_stays_under_the_openai_upload_limit():
    assert pipeline.TARGET_CHUNK_BYTES < pipeline.OPENAI_UPLOAD_LIMIT_BYTES


def test_plan_chunk_windows_overlaps_between_chunks():
    windows = pipeline._plan_chunk_windows(duration=130, chunk_seconds=60)
    assert windows == [
        (0.0, 60.0, 0.0),
        (58.0, 62.0, 2.0),
        (118.0, 12.0, 2.0),
    ]


def test_plan_chunk_windows_single_window_when_short():
    windows = pipeline._plan_chunk_windows(duration=45, chunk_seconds=60)
    assert windows == [(0.0, 45.0, 0.0)]


def test_looks_duplicate_matches_exact_and_substring_text():
    assert pipeline._looks_duplicate("Hello there", "hello there") is True
    assert pipeline._looks_duplicate("hello", "hello there friend") is True
    assert pipeline._looks_duplicate("hello", "goodbye") is False
    assert pipeline._looks_duplicate("", "hello") is False


def test_merge_chunk_transcripts_offsets_and_dedupes_overlap():
    chunks = [
        pipeline.AudioChunk(path="chunk_000.mp3", start_seconds=0.0, overlap_seconds=0.0),
        pipeline.AudioChunk(path="chunk_001.mp3", start_seconds=98.0, overlap_seconds=2.0),
    ]
    per_chunk_segments = [
        [
            pipeline.TranscriptSegment(start=0.0, end=10.0, text="Hello and welcome to the show"),
            pipeline.TranscriptSegment(start=95.0, end=99.5, text="and that's the end of part one"),
        ],
        [
            # Re-transcribed overlap: duplicate of the previous chunk's tail, should be dropped.
            pipeline.TranscriptSegment(start=0.0, end=1.5, text="and that's the end of part one"),
            # New content that starts inside the overlap window but crosses past
            # the nominal boundary: kept, and offset by the chunk's absolute start.
            pipeline.TranscriptSegment(start=2.0, end=8.0, text="Now let's begin part two"),
        ],
    ]

    merged = pipeline._merge_chunk_transcripts(per_chunk_segments, chunks)

    assert [s.text for s in merged] == [
        "Hello and welcome to the show",
        "and that's the end of part one",
        "Now let's begin part two",
    ]
    assert (merged[-1].start, merged[-1].end) == (100.0, 106.0)


def test_transcribe_below_threshold_skips_chunking(tmp_path):
    audio_file = tmp_path / "audio.mp3"
    audio_file.write_bytes(b"small file")

    with patch("app.worker.pipeline.OpenAI") as mock_openai_cls, \
         patch("app.worker.pipeline.subprocess.run") as mock_run:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.segments = [{"start": 0.0, "end": 5.0, "text": "hello"}]
        mock_client.audio.transcriptions.create.return_value = mock_response
        mock_openai_cls.return_value = mock_client

        segments = pipeline.transcribe(str(audio_file))

    assert segments == [pipeline.TranscriptSegment(start=0.0, end=5.0, text="hello")]
    mock_client.audio.transcriptions.create.assert_called_once()
    mock_run.assert_not_called()  # no ffprobe/ffmpeg needed below the chunking threshold


def _fake_chunking_ffmpeg(duration_seconds: str):
    """subprocess.run stand-in: answers ffprobe with a duration, and 'renders'
    each ffmpeg chunk split by writing a small placeholder file at the output path."""

    def _run(cmd, capture_output=True, text=True):
        if cmd[0] == "ffprobe":
            return MagicMock(returncode=0, stdout=duration_seconds, stderr="")
        out_path = cmd[-1]
        with open(out_path, "wb") as f:
            f.write(b"chunk-audio")
        return MagicMock(returncode=0, stderr="")

    return _run


def test_transcribe_splits_large_audio_and_merges_with_offsets(tmp_path):
    audio_path = tmp_path / "source.mp3"
    audio_path.write_bytes(b"placeholder")

    resp1 = MagicMock()
    resp1.segments = [
        {"start": 0.0, "end": 10.0, "text": "Hello and welcome to the show"},
        {"start": 95.0, "end": 99.5, "text": "and that's the end of part one"},
    ]
    resp2 = MagicMock()
    resp2.segments = [
        {"start": 0.0, "end": 1.5, "text": "and that's the end of part one"},
        {"start": 2.0, "end": 8.0, "text": "Now let's begin part two"},
    ]

    progress_calls = []
    with patch("app.worker.pipeline.OpenAI") as mock_openai_cls, \
         patch("app.worker.pipeline.os.path.getsize", return_value=37_748_736), \
         patch("app.worker.pipeline.subprocess.run", side_effect=_fake_chunking_ffmpeg("200.0")):
        mock_client = MagicMock()
        mock_client.audio.transcriptions.create.side_effect = [resp1, resp2]
        mock_openai_cls.return_value = mock_client

        segments = pipeline.transcribe(
            str(audio_path), on_progress=lambda p, t: progress_calls.append((p, t))
        )

        # Chunks must be transcribed sequentially, one API call at a time.
        assert mock_client.audio.transcriptions.create.call_count == 2

    assert progress_calls == [(1, 2), (2, 2)]
    assert [s.text for s in segments] == [
        "Hello and welcome to the show",
        "and that's the end of part one",
        "Now let's begin part two",
    ]
    # The boundary duplicate is not repeated in the merged transcript.
    assert [s.text for s in segments].count("and that's the end of part one") == 1
    assert (segments[-1].start, segments[-1].end) == (100.0, 106.0)


def test_transcribe_cleans_up_temp_chunk_dir_after_success(tmp_path):
    audio_file = tmp_path / "audio.mp3"
    audio_file.write_bytes(b"fake")

    created_dirs = []
    real_mkdtemp = tempfile.mkdtemp

    def spy_mkdtemp(*args, **kwargs):
        path = real_mkdtemp(*args, **kwargs)
        created_dirs.append(path)
        return path

    with patch("app.worker.pipeline.tempfile.mkdtemp", side_effect=spy_mkdtemp), \
         patch("app.worker.pipeline.OpenAI") as mock_openai_cls:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.segments = [{"start": 0.0, "end": 1.0, "text": "hi"}]
        mock_client.audio.transcriptions.create.return_value = mock_response
        mock_openai_cls.return_value = mock_client

        pipeline.transcribe(str(audio_file))

    assert created_dirs
    assert not os.path.isdir(created_dirs[0])


def test_transcribe_cleans_up_chunk_dir_after_split_failure(tmp_path):
    audio_path = tmp_path / "source.mp3"
    audio_path.write_bytes(b"placeholder")

    call_count = {"ffmpeg": 0}

    def fake_run(cmd, capture_output=True, text=True):
        if cmd[0] == "ffprobe":
            return MagicMock(returncode=0, stdout="200.0", stderr="")
        call_count["ffmpeg"] += 1
        if call_count["ffmpeg"] == 2:
            return MagicMock(returncode=1, stderr="disk full")
        out_path = cmd[-1]
        with open(out_path, "wb") as f:
            f.write(b"chunk-audio")
        return MagicMock(returncode=0, stderr="")

    created_dirs = []
    real_mkdtemp = tempfile.mkdtemp

    def spy_mkdtemp(*args, **kwargs):
        path = real_mkdtemp(*args, **kwargs)
        created_dirs.append(path)
        return path

    with patch("app.worker.pipeline.OpenAI") as mock_openai_cls, \
         patch("app.worker.pipeline.os.path.getsize", return_value=37_748_736), \
         patch("app.worker.pipeline.subprocess.run", side_effect=fake_run), \
         patch("app.worker.pipeline.tempfile.mkdtemp", side_effect=spy_mkdtemp):
        with pytest.raises(pipeline.PipelineError, match="Failed to split audio into chunks"):
            pipeline.transcribe(str(audio_path))
        mock_openai_cls.return_value.audio.transcriptions.create.assert_not_called()

    assert created_dirs
    assert not os.path.isdir(created_dirs[0])


def test_transcribe_reports_part_number_on_api_failure_and_cleans_up(tmp_path):
    audio_path = tmp_path / "source.mp3"
    audio_path.write_bytes(b"placeholder")

    resp1 = MagicMock()
    resp1.segments = [{"start": 0.0, "end": 1.0, "text": "hi"}]

    created_dirs = []
    real_mkdtemp = tempfile.mkdtemp

    def spy_mkdtemp(*args, **kwargs):
        path = real_mkdtemp(*args, **kwargs)
        created_dirs.append(path)
        return path

    with patch("app.worker.pipeline.OpenAI") as mock_openai_cls, \
         patch("app.worker.pipeline.os.path.getsize", return_value=37_748_736), \
         patch("app.worker.pipeline.subprocess.run", side_effect=_fake_chunking_ffmpeg("200.0")), \
         patch("app.worker.pipeline.tempfile.mkdtemp", side_effect=spy_mkdtemp):
        mock_client = MagicMock()
        mock_client.audio.transcriptions.create.side_effect = [resp1, RuntimeError("connection reset")]
        mock_openai_cls.return_value = mock_client

        with pytest.raises(pipeline.PipelineError, match="part 2 of 2"):
            pipeline.transcribe(str(audio_path))

    assert created_dirs
    assert not os.path.isdir(created_dirs[0])


@patch("app.worker.pipeline.subprocess.run")
def test_render_clip_success(mock_run, tmp_path):
    mock_run.return_value = MagicMock(returncode=0)
    moment = pipeline.Moment(start=0, end=10, suggested_title="T", hook_text="H")
    segments = [pipeline.TranscriptSegment(start=0, end=5, text="hi")]
    out_path = str(tmp_path / "clip.mp4")
    srt_path = str(tmp_path / "clip.srt")

    pipeline.render_clip("in.mp4", moment, segments, out_path, srt_path)

    assert (tmp_path / "clip.srt").exists()
    mock_run.assert_called_once()


@patch("app.worker.pipeline.subprocess.run")
def test_render_clip_failure_raises(mock_run, tmp_path):
    mock_run.return_value = MagicMock(returncode=1, stderr="ffmpeg exploded")
    moment = pipeline.Moment(start=0, end=10, suggested_title="T", hook_text="H")
    out_path = str(tmp_path / "clip.mp4")
    srt_path = str(tmp_path / "clip.srt")

    with pytest.raises(pipeline.PipelineError):
        pipeline.render_clip("in.mp4", moment, [], out_path, srt_path)
