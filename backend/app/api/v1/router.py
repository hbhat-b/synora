from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routes import (
    assets,
    audio,
    auth,
    health,
    jobs,
    models,
    projects,
    pronunciations,
    stt,
    subtitles,
    timelines,
    tts,
    usage,
    voices,
)

api_router = APIRouter()
for module in (
    health,
    auth,
    projects,
    assets,
    audio,
    jobs,
    usage,
    models,
    tts,
    pronunciations,
    stt,
    voices,
    timelines,
    subtitles,
):
    api_router.include_router(module.router)
