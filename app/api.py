"""
API routes for the Video Question Generator service.
"""
import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Question, Video
from app.schemas import (
    ProcessingStatusResponse,
    QuestionGenerateRequest,
    QuestionListResponse,
    QuestionResponse,
    TranscriptResponse,
    VideoListResponse,
    VideoResponse,
)
from app.services import question_service, video_service
from app.services.question_service import QuestionGenerationError
from app.services.transcript_service import get_transcript
from app.services.video_service import VideoValidationError

router = APIRouter()


def _question_to_response(question: Question) -> QuestionResponse:
    return QuestionResponse(
        id=question.id,
        video_id=question.video_id,
        question_type=question.question_type,
        question_text=question.question_text,
        options=json.loads(question.options_json) if question.options_json else None,
        correct_answer=question.correct_answer,
        explanation=question.explanation,
        created_at=question.created_at,
    )


def _get_video_or_404(db: Session, video_id: str) -> Video:
    video = video_service.get_video(db, video_id)
    if video is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
    return video


# ---------- Videos ----------

@router.post("/videos/upload", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile,
    db: Session = Depends(get_db),
):
    """Upload a video file and kick off audio extraction + transcription."""
    try:
        video = video_service.save_uploaded_video(db, file)
    except VideoValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    background_tasks.add_task(_process_video_task, video.id)
    return video


def _process_video_task(video_id: str) -> None:
    """Background task wrapper: opens its own DB session."""
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        video = video_service.get_video(db, video_id)
        if video is not None:
            video_service.process_video(db, video)
    finally:
        db.close()


@router.get("/videos", response_model=VideoListResponse)
def list_videos(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    items, total = video_service.list_videos(db, skip=skip, limit=limit)
    return VideoListResponse(total=total, items=items)


@router.get("/videos/{video_id}", response_model=VideoResponse)
def get_video(video_id: str, db: Session = Depends(get_db)):
    return _get_video_or_404(db, video_id)


@router.get("/videos/{video_id}/status", response_model=ProcessingStatusResponse)
def get_video_status(video_id: str, db: Session = Depends(get_db)):
    video = _get_video_or_404(db, video_id)
    return ProcessingStatusResponse(
        id=video.id, status=video.status, error_message=video.error_message
    )


@router.post("/videos/{video_id}/reprocess", response_model=ProcessingStatusResponse)
def reprocess_video(
    video_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
):
    """Re-run audio extraction + transcription for a video (e.g. after a failure)."""
    video = _get_video_or_404(db, video_id)
    background_tasks.add_task(_process_video_task, video.id)
    return ProcessingStatusResponse(
        id=video.id, status=video.status, error_message=video.error_message
    )


@router.delete("/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(video_id: str, db: Session = Depends(get_db)):
    video = _get_video_or_404(db, video_id)
    video_service.delete_video(db, video)
    return None


# ---------- Transcript ----------

@router.get("/videos/{video_id}/transcript", response_model=TranscriptResponse)
def get_video_transcript(video_id: str, db: Session = Depends(get_db)):
    _get_video_or_404(db, video_id)
    transcript = get_transcript(db, video_id)
    if transcript is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcript not available yet for this video.",
        )
    return transcript


# ---------- Questions ----------

@router.post(
    "/videos/{video_id}/questions",
    response_model=QuestionListResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_questions(
    video_id: str, payload: QuestionGenerateRequest, db: Session = Depends(get_db)
):
    video = _get_video_or_404(db, video_id)
    try:
        questions = question_service.generate_questions(
            db,
            video,
            num_questions=payload.num_questions,
            question_type=payload.question_type,
            difficulty=payload.difficulty or "medium",
            focus=payload.focus,
        )
    except QuestionGenerationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    items = [_question_to_response(q) for q in questions]
    return QuestionListResponse(total=len(items), items=items)


@router.get("/videos/{video_id}/questions", response_model=QuestionListResponse)
def get_video_questions(video_id: str, db: Session = Depends(get_db)):
    _get_video_or_404(db, video_id)
    questions = question_service.list_questions(db, video_id)
    items = [_question_to_response(q) for q in questions]
    return QuestionListResponse(total=len(items), items=items)
