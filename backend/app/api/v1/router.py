from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routes import (
    assets,
    auth,
    health,
    jobs,
    models,
    projects,
    pronunciations,
    stt,
    tts,
    usage,
)

api_router = APIRouter()
for module in (health, auth, projects, assets, jobs, usage, models, tts, pronunciations, stt):
    api_router.include_router(module.router)
