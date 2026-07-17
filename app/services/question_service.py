"""
Question service: generates comprehension questions from a video's
transcript using an LLM (OpenAI-compatible chat completions API).
"""
import json
import math

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Question, QuestionType, Video
from app.utils.parser import (
    chunk_text,
    dedupe_questions,
    extract_json_array,
    normalize_questions,
)
from app.utils.prompts import SYSTEM_PROMPT, build_question_prompt


class QuestionGenerationError(RuntimeError):
    pass


def _call_llm(prompt: str) -> str:
    """
    Call the configured LLM and return the raw text response.
    Raises QuestionGenerationError if no API key is configured or the
    call fails.
    """
    if not settings.OPENAI_API_KEY:
        raise QuestionGenerationError(
            "OPENAI_API_KEY is not configured. Set it in your .env file to enable "
            "question generation."
        )

    from openai import OpenAI  # imported lazily; optional dependency at runtime

    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL or None,
    )

    try:
        response = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
        )
    except Exception as exc:  # noqa: BLE001
        raise QuestionGenerationError(f"LLM request failed: {exc}") from exc

    return response.choices[0].message.content or ""


def generate_questions(
    db: Session,
    video: Video,
    num_questions: int = 5,
    question_type: QuestionType = QuestionType.MCQ,
    difficulty: str = "medium",
    focus: str | None = None,
) -> list[Question]:
    """
    Generate `num_questions` questions from the video's transcript,
    persist them, and return the created Question rows. Any previously
    generated questions for this video are replaced.
    """
    if video.transcript is None or not video.transcript.text.strip():
        raise QuestionGenerationError(
            "This video has no transcript yet. Process the video before "
            "generating questions."
        )

    chunks = chunk_text(video.transcript.text, settings.TRANSCRIPT_CHUNK_SIZE)
    if not chunks:
        raise QuestionGenerationError("Transcript is empty; cannot generate questions.")

    # Spread the requested question count across chunks proportionally.
    per_chunk = max(1, math.ceil(num_questions / len(chunks)))

    collected: list[dict] = []
    for chunk in chunks:
        if len(collected) >= num_questions:
            break
        prompt = build_question_prompt(
            transcript_text=chunk,
            num_questions=per_chunk,
            question_type=question_type.value,
            difficulty=difficulty,
            focus=focus,
        )
        raw_response = _call_llm(prompt)
        try:
            parsed = extract_json_array(raw_response)
        except (json.JSONDecodeError, ValueError) as exc:
            raise QuestionGenerationError(
                f"Failed to parse LLM response as JSON: {exc}"
            ) from exc

        normalized = normalize_questions(parsed, question_type.value)
        collected.extend(normalized)

    collected = dedupe_questions(collected)[:num_questions]

    if not collected:
        raise QuestionGenerationError(
            "The LLM did not return any valid questions. Try again or adjust "
            "the request parameters."
        )

    # Replace any previously generated questions for this video.
    db.query(Question).filter(Question.video_id == video.id).delete()

    created: list[Question] = []
    for item in collected:
        question = Question(
            video_id=video.id,
            question_type=question_type,
            question_text=item["question_text"],
            options_json=(
                json.dumps(item["options"], ensure_ascii=False) if item["options"] else None
            ),
            correct_answer=item["correct_answer"],
            explanation=item["explanation"],
        )
        db.add(question)
        created.append(question)

    db.commit()
    for question in created:
        db.refresh(question)

    return created


def list_questions(db: Session, video_id: str) -> list[Question]:
    return (
        db.query(Question)
        .filter(Question.video_id == video_id)
        .order_by(Question.created_at.asc())
        .all()
    )
