"""
Application configuration.

All settings are loaded from environment variables (or a .env file).
See .env.example for the full list of supported variables.
"""
import os
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    # General
    APP_NAME: str = "Video Question Generator"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api/v1"

    # Storage
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    AUDIO_DIR: str = str(BASE_DIR / "audio")
    TRANSCRIPT_DIR: str = str(BASE_DIR / "transcripts")
    MAX_UPLOAD_SIZE_MB: int = 500
    ALLOWED_VIDEO_EXTENSIONS: str = ".mp4,.mov,.mkv,.avi,.webm,.m4v"

    # Database
    DATABASE_URL: str = f"sqlite:///{BASE_DIR.parent / 'data' / 'app.db'}"

    # Whisper (speech-to-text)
    WHISPER_MODEL: str = "base"  # tiny, base, small, medium, large
    WHISPER_DEVICE: str = "cpu"  # cpu or cuda
    WHISPER_LANGUAGE: Optional[str] = None  # auto-detect if None

    # Question generation (LLM)
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: Optional[str] = None  # for OpenAI-compatible proxies
    DEFAULT_NUM_QUESTIONS: int = 5
    DEFAULT_QUESTION_TYPE: str = "mcq"  # mcq, short_answer, true_false, mixed
    TRANSCRIPT_CHUNK_SIZE: int = 3000  # characters per chunk sent to the LLM

    # ffmpeg
    FFMPEG_BINARY: str = "ffmpeg"
    FFPROBE_BINARY: str = "ffprobe"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def allowed_video_extensions_list(self) -> list[str]:
        return [ext.strip().lower() for ext in self.ALLOWED_VIDEO_EXTENSIONS.split(",")]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


settings = Settings()

# Ensure required directories exist at import time.
for _dir in (settings.UPLOAD_DIR, settings.AUDIO_DIR, settings.TRANSCRIPT_DIR):
    os.makedirs(_dir, exist_ok=True)

if settings.DATABASE_URL.startswith("sqlite:///"):
    _db_path = Path(settings.DATABASE_URL.replace("sqlite:///", "", 1))
    _db_path.parent.mkdir(parents=True, exist_ok=True)
