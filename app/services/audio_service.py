"""
Audio service: extracts audio tracks from uploaded videos, ready to be
fed into the Whisper transcription service.
"""
from pathlib import Path

from app.config import settings
from app.models import Video
from app.utils.ffmpeg import extract_audio


def extract_audio_for_video(video: Video) -> str:
    """
    Extract a 16kHz mono WAV file from the video's source file and return
    its path on disk.
    """
    audio_filename = f"{Path(video.stored_filename).stem}.wav"
    audio_path = str(Path(settings.AUDIO_DIR) / audio_filename)
    return extract_audio(video.file_path, audio_path, sample_rate=16000)
