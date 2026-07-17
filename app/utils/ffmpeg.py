"""
Thin wrappers around the ffmpeg / ffprobe command-line binaries.

We shell out to ffmpeg rather than using a heavier python binding so the
only system dependency is the ffmpeg binary itself (installed in the
Docker image).
"""
import json
import subprocess
from pathlib import Path

from app.config import settings


class FFmpegError(RuntimeError):
    pass


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        return result
    except FileNotFoundError as exc:
        raise FFmpegError(
            f"Binary not found: {cmd[0]}. Is ffmpeg installed and on PATH?"
        ) from exc
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.decode("utf-8", errors="ignore") if exc.stderr else ""
        raise FFmpegError(f"Command failed ({' '.join(cmd)}): {stderr}") from exc


def extract_audio(video_path: str, audio_output_path: str, sample_rate: int = 16000) -> str:
    """
    Extract mono PCM WAV audio from a video file, resampled for Whisper.
    """
    Path(audio_output_path).parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        settings.FFMPEG_BINARY,
        "-y",
        "-i",
        video_path,
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-acodec",
        "pcm_s16le",
        audio_output_path,
    ]
    _run(cmd)
    return audio_output_path


def get_media_duration(file_path: str) -> float:
    """
    Return the duration (in seconds) of a media file using ffprobe.
    """
    cmd = [
        settings.FFPROBE_BINARY,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        file_path,
    ]
    result = _run(cmd)
    data = json.loads(result.stdout.decode("utf-8"))
    return float(data["format"]["duration"])


def is_supported_video(filename: str) -> bool:
    ext = Path(filename).suffix.lower()
    return ext in settings.allowed_video_extensions_list
