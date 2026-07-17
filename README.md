# Video Question Generator

Upload a video, get an automatic transcript via [OpenAI Whisper](https://github.com/openai/whisper),
and generate comprehension questions (multiple-choice, short-answer, or true/false) from its
spoken content using an LLM.

## Pipeline

```
Video upload -> ffmpeg audio extraction -> Whisper transcription -> LLM question generation
```

1. **Upload** (`POST /api/v1/videos/upload`) — the video is saved to disk and a background task
   starts processing it immediately.
2. **Audio extraction** — `ffmpeg` pulls a mono 16kHz WAV track out of the video.
3. **Transcription** — the WAV file is transcribed locally with Whisper; the transcript text and
   timestamped segments are saved to disk and the database.
4. **Question generation** (`POST /api/v1/videos/{id}/questions`) — the transcript is chunked and
   sent to an LLM (OpenAI-compatible chat completions API) with a structured prompt asking for
   JSON-formatted questions, which are parsed, validated, deduplicated, and stored.

## Project layout

```
app/
├── main.py              # FastAPI app + startup
├── config.py             # Environment-driven settings
├── database.py            # SQLAlchemy engine/session
├── api.py                # All HTTP routes
├── models.py              # SQLAlchemy ORM models
├── schemas.py             # Pydantic request/response models
├── services/
│   ├── video_service.py       # Upload handling + pipeline orchestration
│   ├── audio_service.py       # ffmpeg audio extraction
│   ├── whisper_service.py     # Whisper transcription
│   ├── transcript_service.py  # Transcript persistence
│   └── question_service.py    # LLM-based question generation
├── utils/
│   ├── ffmpeg.py           # ffmpeg/ffprobe subprocess wrappers
│   ├── parser.py            # Text chunking + LLM JSON parsing
│   └── prompts.py           # LLM prompt templates
├── uploads/               # Uploaded video files (gitignored contents)
├── audio/                 # Extracted audio files
└── transcripts/           # Transcript text + segment JSON
```

## Requirements

- Python 3.11+
- `ffmpeg` installed and on your `PATH` (the Docker image installs this for you)
- An OpenAI API key (or compatible endpoint) if you want question generation — transcription
  itself runs locally and does not need one

## Running locally

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # then edit .env — at minimum set OPENAI_API_KEY

uvicorn app.main:app --reload
```

The API is now available at `http://localhost:8000`, with interactive docs at
`http://localhost:8000/docs`.

## Running with Docker

```bash
cp .env.example .env            # then edit .env
docker compose up --build
```

This builds the image (installing `ffmpeg` and all Python dependencies, including Whisper) and
starts the API on port `8000`. Uploaded videos, extracted audio, transcripts, and the SQLite
database are persisted via bind-mounted volumes.

> **Note:** `openai-whisper` pulls in `torch`, so the first build can take a while and the image
> is a few GB. For faster/lighter transcription you can swap `whisper_service.py` to use
> `faster-whisper` instead — the rest of the pipeline doesn't need to change.

## API reference

All routes are prefixed with `/api/v1` (configurable via `API_PREFIX`).

| Method | Path                              | Description                                   |
|--------|-----------------------------------|------------------------------------------------|
| POST   | `/videos/upload`                  | Upload a video; starts processing in the background |
| GET    | `/videos`                         | List uploaded videos                            |
| GET    | `/videos/{video_id}`              | Get a video's metadata + status                 |
| GET    | `/videos/{video_id}/status`       | Poll processing status                          |
| POST   | `/videos/{video_id}/reprocess`    | Re-run audio extraction + transcription         |
| DELETE | `/videos/{video_id}`              | Delete a video and its associated files/records |
| GET    | `/videos/{video_id}/transcript`   | Get the transcript text                         |
| POST   | `/videos/{video_id}/questions`    | Generate questions from the transcript          |
| GET    | `/videos/{video_id}/questions`    | List previously generated questions             |

### Example: upload + generate questions

```bash
# 1. Upload
curl -X POST http://localhost:8000/api/v1/videos/upload \
  -F "file=@lecture.mp4"
# -> { "id": "...", "status": "uploaded", ... }

# 2. Poll status until it's "transcribed"
curl http://localhost:8000/api/v1/videos/<video_id>/status

# 3. Generate 5 multiple-choice questions
curl -X POST http://localhost:8000/api/v1/videos/<video_id>/questions \
  -H "Content-Type: application/json" \
  -d '{"num_questions": 5, "question_type": "mcq", "difficulty": "medium"}'
```

A ready-to-import Postman collection covering all endpoints is included at
`postman_collection.json`.

## Configuration

See `.env.example` for the full list of environment variables (storage paths, Whisper model
size, LLM model/provider, upload limits, etc.).

## Video statuses

`uploaded` → `extracting_audio` → `transcribing` → `transcribed` → (optionally)
`generating_questions` → `completed`, or `failed` if any stage errors (see `error_message`).
