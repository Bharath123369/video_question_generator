"""
Pydantic schemas used for request validation and response serialization.
"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models import QuestionType, VideoStatus


# ---------- Video ----------

class VideoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    status: VideoStatus
    duration_seconds: Optional[float] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class VideoListResponse(BaseModel):
    total: int
    items: List[VideoResponse]


# ---------- Transcript ----------

class TranscriptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    video_id: str
    text: str
    language: Optional[str] = None
    created_at: datetime


# ---------- Question generation ----------

class QuestionGenerateRequest(BaseModel):
    num_questions: int = Field(default=5, ge=1, le=50)
    question_type: QuestionType = QuestionType.MCQ
    difficulty: Optional[str] = Field(
        default="medium", description="easy | medium | hard"
    )
    focus: Optional[str] = Field(
        default=None, description="Optional topic/instruction to focus questions on"
    )


class QuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    video_id: str
    question_type: QuestionType
    question_text: str
    options: Optional[List[str]] = None
    correct_answer: Optional[str] = None
    explanation: Optional[str] = None
    created_at: datetime


class QuestionListResponse(BaseModel):
    total: int
    items: List[QuestionResponse]


# ---------- Generic ----------

class ProcessingStatusResponse(BaseModel):
    id: str
    status: VideoStatus
    error_message: Optional[str] = None


class ErrorResponse(BaseModel):
    detail: str
