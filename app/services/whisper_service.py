"""
Whisper service: wraps OpenAI's open-source Whisper model for local
speech-to-text transcription of extracted audio files.

The model is loaded lazily (on first use) and cached in-process so
repeated transcriptions don't pay the load cost each time.
"""
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from app.config import settings


@dataclass
class TranscriptionResult:
    text: str
    language: str | None
    segments: list[dict[str, Any]]


@lru_cache(maxsize=1)
def _load_model():
    """
    Load and cache the Whisper model specified by settings.WHISPER_MODEL.
    Imported lazily so the (heavy) whisper/torch dependency is only
    required when transcription is actually used.
    """
    import whisper  # type: ignore

    return whisper.load_model(settings.WHISPER_MODEL, device=settings.WHISPER_DEVICE)


def transcribe_audio(audio_path: str) -> TranscriptionResult:
    """
    Transcribe an audio file on disk and return the full text plus
    per-segment timing information.
    """
    model = _load_model()

    result = model.transcribe(
        audio_path,
        language=settings.WHISPER_LANGUAGE,
        verbose=False,
    )

    segments = [
        {
            "id": seg.get("id"),
            "start": seg.get("start"),
            "end": seg.get("end"),
            "text": seg.get("text", "").strip(),
        }
        for seg in result.get("segments", [])
    ]

    return TranscriptionResult(
        text=result.get("text", "").strip(),
        language=result.get("language"),
        segments=segments,
    )
