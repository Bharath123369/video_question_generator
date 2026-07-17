"""
Video service: handles file uploads and orchestrates the processing
pipeline (audio extraction -> transcription -> ready for question generation).
"""
import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Video, VideoStatus
from app.services import audio_service, whisper_service
from app.services.transcript_service import save_transcript
from app.utils.ffmpeg import get_media_duration, is_supported_video


class VideoValidationError(ValueError):
    pass


def save_uploaded_video(db: Session, upload_file: UploadFile) -> Video:
    """
    Persist an uploaded video file to disk and create its DB record.
    Raises VideoValidationError for unsupported file types.
    """
    if not is_supported_video(upload_file.filename or ""):
        raise VideoValidationError(
            f"Unsupported file type. Allowed: {', '.join(settings.allowed_video_extensions_list)}"
        )

    ext = Path(upload_file.filename).suffix.lower()
    stored_filename = f"{uuid.uuid4()}{ext}"
    file_path = str(Path(settings.UPLOAD_DIR) / stored_filename)

    with open(file_path, "wb") as out_file:
        shutil.copyfileobj(upload_file.file, out_file)

    video = Video(
        original_filename=upload_file.filename,
        stored_filename=stored_filename,
        file_path=file_path,
        status=VideoStatus.UPLOADED,
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return video


def process_video(db: Session, video: Video) -> Video:
    """
    Run the full pipeline synchronously: extract audio, transcribe, and
    store the transcript. Updates video.status at each stage. Intended to
    be called from a FastAPI BackgroundTask.
    """
    try:
        video.status = VideoStatus.EXTRACTING_AUDIO
        db.commit()

        audio_path = audio_service.extract_audio_for_video(video)
        video.audio_path = audio_path
        try:
            video.duration_seconds = get_media_duration(video.file_path)
        except Exception:
            video.duration_seconds = None
        db.commit()

        video.status = VideoStatus.TRANSCRIBING
        db.commit()

        transcription = whisper_service.transcribe_audio(audio_path)
        save_transcript(db, video, transcription)

        video.status = VideoStatus.TRANSCRIBED
        video.error_message = None
        db.commit()
        db.refresh(video)
        return video

    except Exception as exc:  # noqa: BLE001
        video.status = VideoStatus.FAILED
        video.error_message = str(exc)
        db.commit()
        db.refresh(video)
        raise


def get_video(db: Session, video_id: str) -> Video | None:
    return db.query(Video).filter(Video.id == video_id).first()


def list_videos(db: Session, skip: int = 0, limit: int = 50) -> tuple[list[Video], int]:
    query = db.query(Video).order_by(Video.created_at.desc())
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    return items, total


def delete_video(db: Session, video: Video) -> None:
    for path in (video.file_path, video.audio_path):
        if path and Path(path).exists():
            Path(path).unlink(missing_ok=True)

    if video.transcript and video.transcript.file_path:
        transcript_path = Path(video.transcript.file_path)
        if transcript_path.exists():
            transcript_path.unlink(missing_ok=True)

    db.delete(video)
    db.commit()
