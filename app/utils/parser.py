"""
Helpers for chunking transcript text and parsing LLM JSON responses into
clean, validated question dictionaries.
"""
import json
import re
from typing import Any


def chunk_text(text: str, chunk_size: int) -> list[str]:
    """
    Split text into roughly `chunk_size`-character chunks, preferring to
    break on sentence boundaries so context isn't cut mid-sentence.
    """
    text = text.strip()
    if len(text) <= chunk_size:
        return [text] if text else []

    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks: list[str] = []
    current = ""

    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= chunk_size:
            current = f"{current} {sentence}".strip()
        else:
            if current:
                chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)

    return chunks


def extract_json_array(raw_text: str) -> Any:
    """
    Extract and parse a JSON array from an LLM response, tolerating
    markdown code fences or minor surrounding text that some models add
    despite instructions.
    """
    text = raw_text.strip()

    # Strip markdown code fences if present.
    fence_match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1).strip()

    # If there's still leading/trailing junk, isolate the outermost array.
    if not text.startswith("["):
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]

    return json.loads(text)


def normalize_questions(
    raw_items: list[dict], question_type: str
) -> list[dict]:
    """
    Validate and normalize a list of raw question dicts coming from the LLM
    into a consistent shape, dropping malformed entries rather than failing
    the whole batch.
    """
    normalized: list[dict] = []

    for item in raw_items:
        if not isinstance(item, dict):
            continue
        question_text = str(item.get("question_text", "")).strip()
        if not question_text:
            continue

        options = item.get("options")
        if isinstance(options, list):
            options = [str(o).strip() for o in options if str(o).strip()]
        else:
            options = None

        if question_type == "mcq" and (not options or len(options) < 2):
            continue

        normalized.append(
            {
                "question_type": question_type,
                "question_text": question_text,
                "options": options,
                "correct_answer": (
                    str(item.get("correct_answer")).strip()
                    if item.get("correct_answer") is not None
                    else None
                ),
                "explanation": (
                    str(item.get("explanation")).strip()
                    if item.get("explanation") is not None
                    else None
                ),
            }
        )

    return normalized


def dedupe_questions(questions: list[dict]) -> list[dict]:
    """Remove near-duplicate questions based on a normalized text key."""
    seen: set[str] = set()
    unique: list[dict] = []
    for q in questions:
        key = re.sub(r"\W+", "", q["question_text"].lower())
        if key in seen:
            continue
        seen.add(key)
        unique.append(q)
    return unique
