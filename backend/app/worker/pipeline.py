import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Callable

import yt_dlp
from openai import OpenAI

from app.config import settings

YOUTUBE_URL_RE = re.compile(
    r"^https?://(www\.)?(youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)[\w-]{6,}"
)

# OpenAI's /audio/transcriptions endpoint hard-rejects uploads over 25 MiB
# (413 "Maximum content size limit ... exceeded"). We target chunks well
# under that so container/frame overhead never pushes a chunk over the line.
OPENAI_UPLOAD_LIMIT_BYTES = 26_214_400
TARGET_CHUNK_BYTES = 20 * 1024 * 1024
CHUNK_SAMPLE_RATE_HZ = 16000
CHUNK_AUDIO_BITRATE_KBPS = 64
CHUNK_OVERLAP_SECONDS = 2.0
MIN_CHUNK_SECONDS = 30.0


class PipelineError(Exception):
    """Raised when a pipeline step fails in a way that should be shown to the user."""


@dataclass
class VideoMetadata:
    title: str
    duration_seconds: int


@dataclass
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass
class AudioChunk:
    path: str
    start_seconds: float
    overlap_seconds: float = 0.0


@dataclass
class Moment:
    start: float
    end: float
    suggested_title: str
    hook_text: str


def validate_url(youtube_url: str) -> VideoMetadata:
    if not YOUTUBE_URL_RE.match(youtube_url.strip()):
        raise PipelineError("That doesn't look like a valid YouTube video URL.")

    ydl_opts = {"quiet": True, "skip_download": True, "noplaylist": True}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(youtube_url, download=False)
    except Exception as exc:
        raise PipelineError(f"Could not read this video: {exc}") from exc

    duration = int(info.get("duration") or 0)
    if duration <= 0:
        raise PipelineError("Could not determine the video's duration.")
    return VideoMetadata(title=info.get("title") or "Untitled video", duration_seconds=duration)


def download_video(youtube_url: str, output_path: str) -> None:
    ydl_opts = {
        "quiet": True,
        "noplaylist": True,
        "format": "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "outtmpl": output_path,
        "merge_output_format": "mp4",
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([youtube_url])
    except Exception as exc:
        raise PipelineError(f"Failed to download the video: {exc}") from exc


def extract_audio(video_path: str, audio_path: str) -> None:
    # Mono, 16kHz, low-bitrate MP3: enough for speech transcription while
    # keeping a 1-2 hour video's audio track small enough to chunk cheaply.
    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-ac", "1", "-ar", str(CHUNK_SAMPLE_RATE_HZ),
        "-c:a", "libmp3lame", "-b:a", f"{CHUNK_AUDIO_BITRATE_KBPS}k",
        audio_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise PipelineError(f"Failed to extract audio: {result.stderr[-500:]}")


def _probe_duration_seconds(audio_path: str) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not result.stdout.strip():
        raise PipelineError(f"Failed to inspect audio: {result.stderr[-500:]}")
    try:
        return float(result.stdout.strip())
    except ValueError as exc:
        raise PipelineError("Failed to determine audio duration.") from exc


def _plan_chunk_windows(duration: float, chunk_seconds: float) -> list[tuple[float, float, float]]:
    """Plan (seek_start, length, overlap_seconds) windows covering `duration`.

    Windows are contiguous on a nominal timeline, but every window after the
    first is pulled back by `CHUNK_OVERLAP_SECONDS` so consecutive chunks
    share a little audio - this stops a word from being silently dropped
    when it happens to sit right on a cut point.
    """
    if duration <= 0:
        return [(0.0, 0.0, 0.0)]

    windows = []
    nominal_start = 0.0
    index = 0
    while nominal_start < duration:
        overlap = 0.0 if index == 0 else min(CHUNK_OVERLAP_SECONDS, nominal_start)
        seek_start = nominal_start - overlap
        nominal_end = min(nominal_start + chunk_seconds, duration)
        windows.append((seek_start, nominal_end - seek_start, overlap))
        nominal_start = nominal_end
        index += 1
    return windows


def split_audio_into_chunks(audio_path: str, chunk_dir: str, audio_size_bytes: int) -> list[AudioChunk]:
    duration = _probe_duration_seconds(audio_path)
    if duration <= 0:
        raise PipelineError("Could not determine audio duration for chunking.")

    bytes_per_second = audio_size_bytes / duration
    # Undershoot the byte-based target a little (0.9x) as a safety margin
    # against MP3 frame/container overhead pushing a chunk over the limit.
    chunk_seconds = max(MIN_CHUNK_SECONDS, (TARGET_CHUNK_BYTES / bytes_per_second) * 0.9)

    os.makedirs(chunk_dir, exist_ok=True)
    chunks = []
    for index, (seek_start, length, overlap) in enumerate(_plan_chunk_windows(duration, chunk_seconds)):
        chunk_path = os.path.join(chunk_dir, f"chunk_{index:03d}.mp3")
        cmd = [
            "ffmpeg", "-y", "-ss", f"{seek_start:.3f}", "-i", audio_path, "-t", f"{length:.3f}",
            "-ac", "1", "-ar", str(CHUNK_SAMPLE_RATE_HZ),
            "-c:a", "libmp3lame", "-b:a", f"{CHUNK_AUDIO_BITRATE_KBPS}k",
            chunk_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise PipelineError(f"Failed to split audio into chunks: {result.stderr[-500:]}")
        chunks.append(AudioChunk(path=chunk_path, start_seconds=seek_start, overlap_seconds=overlap))
    return chunks


def _prepare_chunks(audio_path: str, chunk_dir: str) -> list[AudioChunk]:
    size = os.path.getsize(audio_path)
    if size <= TARGET_CHUNK_BYTES:
        return [AudioChunk(path=audio_path, start_seconds=0.0, overlap_seconds=0.0)]
    return split_audio_into_chunks(audio_path, chunk_dir, size)


def _segment_field(segment, key: str):
    """Read a field off a segment whether it's a dict or an SDK/Pydantic object."""
    if hasattr(segment, "model_dump"):
        segment = segment.model_dump()
    if isinstance(segment, dict):
        return segment[key]
    return getattr(segment, key)


def _transcribe_file(client: OpenAI, path: str) -> list[TranscriptSegment]:
    with open(path, "rb") as f:
        response = client.audio.transcriptions.create(
            model="whisper-1",
            file=f,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )
    raw_segments = getattr(response, "segments", None) or []
    return [
        TranscriptSegment(
            start=float(_segment_field(s, "start")),
            end=float(_segment_field(s, "end")),
            text=_segment_field(s, "text").strip(),
        )
        for s in raw_segments
    ]


def _normalize_text(text: str) -> str:
    return re.sub(r"[^\w\s]", "", text).strip().lower()


def _looks_duplicate(a: str, b: str) -> bool:
    na, nb = _normalize_text(a), _normalize_text(b)
    if not na or not nb:
        return False
    return na == nb or na in nb or nb in na


def _merge_chunk_transcripts(
    per_chunk_segments: list[list[TranscriptSegment]], chunks: list[AudioChunk]
) -> list[TranscriptSegment]:
    """Offset each chunk's segments to absolute time and drop boundary duplicates.

    Everything inside a chunk's leading overlap window is a re-transcription
    of audio the previous chunk already covered. If the text there looks
    like a repeat of what we already kept, drop it; otherwise keep it (the
    previous chunk may have truncated a word right at the cut point).
    """
    merged: list[TranscriptSegment] = []
    for i, (segments, chunk) in enumerate(zip(per_chunk_segments, chunks)):
        boundary = chunk.start_seconds + chunk.overlap_seconds
        for seg in segments:
            abs_segment = TranscriptSegment(
                start=seg.start + chunk.start_seconds,
                end=seg.end + chunk.start_seconds,
                text=seg.text,
            )
            in_overlap_window = i > 0 and abs_segment.end <= boundary + 0.25
            if in_overlap_window and any(
                _looks_duplicate(abs_segment.text, prior.text) for prior in merged[-3:]
            ):
                continue
            merged.append(abs_segment)
    merged.sort(key=lambda s: s.start)
    return merged


def transcribe(
    audio_path: str,
    on_progress: Callable[[int, int], None] | None = None,
) -> list[TranscriptSegment]:
    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    chunk_dir = tempfile.mkdtemp(prefix="hookcut_chunks_")
    try:
        chunks = _prepare_chunks(audio_path, chunk_dir)
        total = len(chunks)
        per_chunk_segments = []
        for index, chunk in enumerate(chunks, start=1):
            if on_progress:
                on_progress(index, total)
            try:
                per_chunk_segments.append(_transcribe_file(client, chunk.path))
            except Exception as exc:
                if total > 1:
                    raise PipelineError(
                        f"Transcription failed on part {index} of {total}: {exc}"
                    ) from exc
                raise PipelineError(f"Transcription failed: {exc}") from exc
        return _merge_chunk_transcripts(per_chunk_segments, chunks)
    finally:
        shutil.rmtree(chunk_dir, ignore_errors=True)


def _format_transcript(segments: list[TranscriptSegment]) -> str:
    return "\n".join(f"[{s.start:.1f}-{s.end:.1f}] {s.text}" for s in segments)


FALLBACK_CLIP_SECONDS = 35.0
FALLBACK_POSITIONS = (0.2, 0.5, 0.8)


def _nearest_segment_start(segments: list[TranscriptSegment], target: float) -> float:
    candidates = [s.start for s in segments if s.start >= target]
    return min(candidates) if candidates else segments[-1].start


def _first_meaningful_text(segments: list[TranscriptSegment], start: float, end: float) -> str:
    for s in segments:
        if s.end > start and s.start < end and s.text.strip():
            return s.text.strip()
    return "Highlight moment"


def _fallback_moments(segments: list[TranscriptSegment], video_duration: int) -> list[Moment]:
    """Deterministic fallback when the AI returns no usable moments: pick clips
    around 20%/50%/80% through the video, snapped to transcript boundaries."""
    moments = []
    prev_end = 0.0
    for fraction in FALLBACK_POSITIONS:
        target = min(fraction * video_duration, max(video_duration - FALLBACK_CLIP_SECONDS, 0))
        start = max(_nearest_segment_start(segments, target), prev_end)
        end = min(start + FALLBACK_CLIP_SECONDS, video_duration)
        if end - start < 5:
            continue
        text = _first_meaningful_text(segments, start, end)
        title = text if len(text) <= 60 else text[:57] + "..."
        moments.append(Moment(start=start, end=end, suggested_title=title, hook_text=text))
        prev_end = end
    return moments


def select_moments(segments: list[TranscriptSegment], video_duration: int) -> list[Moment]:
    if not segments:
        raise PipelineError("No speech was found to analyze in this video.")

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    transcript_text = _format_transcript(segments)
    prompt = (
        f"You are selecting short, hook-worthy moments from a {video_duration}-second video "
        f"transcript for vertical YouTube Shorts. Each moment must be "
        f"{settings.MIN_CLIP_SECONDS}-{settings.MAX_CLIP_SECONDS} seconds long, self-contained, "
        "and attention-grabbing in its first few seconds.\n\n"
        f"Return {settings.MIN_CLIP_COUNT}-{settings.MAX_CLIP_COUNT} moments as a JSON object "
        '{"moments": [...]}. Each item: '
        '{"start": <seconds>, "end": <seconds>, "suggested_title": <short title>, '
        '"hook_text": <1-sentence hook>}.\n\n'
        f"Transcript (timestamped):\n{transcript_text}"
    )
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content
        data = json.loads(content)
        raw_moments = data if isinstance(data, list) else data.get("moments", [])
    except Exception:
        raw_moments = []  # invalid/empty AI response: fall back below instead of failing

    moments = []
    for m in raw_moments:
        try:
            if float(m["end"]) - float(m["start"]) >= settings.MIN_CLIP_SECONDS - 5:
                moments.append(
                    Moment(
                        start=float(m["start"]),
                        end=float(m["end"]),
                        suggested_title=m["suggested_title"],
                        hook_text=m["hook_text"],
                    )
                )
        except (KeyError, TypeError, ValueError):
            continue

    if not moments:
        moments = _fallback_moments(segments, video_duration)
    if not moments:
        raise PipelineError("Could not generate any clips from this video.")
    return moments[: settings.MAX_CLIP_COUNT]


def _segments_in_range(segments: list[TranscriptSegment], start: float, end: float) -> list[TranscriptSegment]:
    return [s for s in segments if s.end > start and s.start < end]


def _format_srt_timestamp(t: float) -> str:
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    ms = int((s - int(s)) * 1000)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{ms:03d}"


def _write_srt(segments: list[TranscriptSegment], clip_start: float, srt_path: str) -> None:
    lines = []
    for i, seg in enumerate(segments, start=1):
        rel_start = seg.start - clip_start
        rel_end = seg.end - clip_start
        lines.append(str(i))
        lines.append(f"{_format_srt_timestamp(rel_start)} --> {_format_srt_timestamp(rel_end)}")
        lines.append(seg.text)
        lines.append("")
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def render_clip(
    video_path: str,
    moment: Moment,
    segments: list[TranscriptSegment],
    out_path: str,
    srt_path: str,
) -> None:
    clip_segments = _segments_in_range(segments, moment.start, moment.end)
    _write_srt(clip_segments, moment.start, srt_path)

    duration = moment.end - moment.start
    srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")
    vf = (
        "crop='min(iw,ih*9/16)':'ih':(iw-min(iw,ih*9/16))/2:0,"
        "scale=1080:1920,"
        f"subtitles='{srt_escaped}':force_style="
        "'Fontsize=20,PrimaryColour=&HFFFFFF&,OutlineColour=&H000000&,BorderStyle=3'"
    )
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(moment.start), "-i", video_path, "-t", str(duration),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac",
        out_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise PipelineError(f"Failed to render clip: {result.stderr[-500:]}")
