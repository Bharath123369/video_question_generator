"""
Prompt templates used to ask the LLM to generate questions from a transcript.
"""

SYSTEM_PROMPT = """You are an expert instructional designer who writes assessment \
questions from video transcripts. You always respond with strictly valid JSON \
and nothing else - no markdown fences, no commentary."""


def build_question_prompt(
    transcript_text: str,
    num_questions: int,
    question_type: str,
    difficulty: str = "medium",
    focus: str | None = None,
) -> str:
    """
    Build the user prompt sent to the LLM for question generation.
    """
    focus_instruction = f"\nFocus specifically on: {focus}" if focus else ""

    if question_type == "mcq":
        format_instruction = """Return a JSON array where each item has this shape:
{
  "question_text": "string",
  "options": ["string", "string", "string", "string"],
  "correct_answer": "string (must exactly match one of the options)",
  "explanation": "string, brief reason the answer is correct"
}
Each question must have exactly 4 options with exactly one correct answer."""
    elif question_type == "true_false":
        format_instruction = """Return a JSON array where each item has this shape:
{
  "question_text": "string, a statement that is either true or false",
  "options": ["True", "False"],
  "correct_answer": "True or False",
  "explanation": "string, brief reason the answer is correct"
}"""
    else:  # short_answer
        format_instruction = """Return a JSON array where each item has this shape:
{
  "question_text": "string",
  "options": null,
  "correct_answer": "string, the expected concise answer",
  "explanation": "string, brief reason / supporting detail"
}"""

    return f"""Based on the following video transcript, generate exactly {num_questions} \
{difficulty}-difficulty {question_type.replace('_', ' ')} questions that test comprehension \
of the material.{focus_instruction}

Rules:
- Base every question strictly on content present in the transcript.
- Do not invent facts not supported by the transcript.
- Vary what each question tests (avoid duplicates or near-duplicates).
- {format_instruction}
- Respond with ONLY the JSON array, no surrounding text.

Transcript:
\"\"\"
{transcript_text}
\"\"\"
"""
