"""
Application entrypoint. Run with:

    uvicorn app.main:app --reload
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import router as api_router
from app.config import settings
from app.database import init_db

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Upload a video, get an automatic transcript (via Whisper), and generate "
        "comprehension questions (MCQ / short answer / true-false) from its content."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/", tags=["health"])
def root():
    return {"app": settings.APP_NAME, "status": "ok"}


@app.get("/health", tags=["health"])
def health():
    return {"status": "healthy"}


app.include_router(api_router, prefix=settings.API_PREFIX, tags=["video-question-generator"])
