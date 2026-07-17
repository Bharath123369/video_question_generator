"""
Transcript service: persists transcription results to disk and the
database.
"""
import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Transcript, Video
from app.services.whisper_service import TranscriptionResult


def save_transcript(db: Session, video: Video, transcription: TranscriptionResult) -> Transcript:
    """
    Write the transcript text + segments to disk and upsert the DB record.
    """
    text_path = Path(settings.TRANSCRIPT_DIR) / f"{video.id}.txt"
    segments_path = Path(settings.TRANSCRIPT_DIR) / f"{video.id}.segments.json"

    text_path.write_text(transcription.text, encoding="utf-8")
    segments_path.write_text(
        json.dumps(transcription.segments, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    transcript = video.transcript
    if transcript is None:
        transcript = Transcript(video_id=video.id)
        db.add(transcript)

    transcript.text = transcription.text
    transcript.language = transcription.language
    transcript.file_path = str(text_path)
    transcript.segments_json_path = str(segments_path)

    db.commit()
    db.refresh(transcript)
    return transcript


def get_transcript(db: Session, video_id: str) -> Transcript | None:
    return db.query(Transcript).filter(Transcript.video_id == video_id).first()
