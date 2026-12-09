from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.api.v1.dependencies.auth import DbSession, Generator, Reader
from app.providers.tts.registry import list_tts_providers
from app.schemas.common import PageParams
from app.schemas.jobs import JobRead
from app.schemas.tts import (
    GenerateRequest,
    GenerationAccepted,
    GenerationRead,
    PreviewRequest,
    TTSModelRead,
)
from app.services.jobs import service as jobs
from app.services.tts import service

router = APIRouter(prefix="/tts", tags=["text-to-speech"])


@router.get("/models", response_model=list[TTSModelRead])
def tts_models(_: Reader) -> list[TTSModelRead]:
    """TTS engines in preference order with the languages, voices and controls they support."""
    return [TTSModelRead.model_validate(info.to_dict()) for info in list_tts_providers()]


def _accept(db: DbSession, generation: object, job: object) -> GenerationAccepted:
    from app.db.models import Job, SpeechGeneration

    assert isinstance(generation, SpeechGeneration) and isinstance(job, Job)
    jobs.dispatch(db, job)
    return GenerationAccepted(
        generation=service.to_read(db, generation, include_segments=False),
        job=JobRead.model_validate(job),
    )


@router.post("/generate", response_model=GenerationAccepted, status_code=status.HTTP_202_ACCEPTED)
def generate(payload: GenerateRequest, principal: Generator, db: DbSession) -> GenerationAccepted:
    generation, job = service.start_generation(db, principal, payload, preview=False)
    return _accept(db, generation, job)


@router.post("/preview", response_model=GenerationAccepted, status_code=status.HTTP_202_ACCEPTED)
def preview(payload: PreviewRequest, principal: Generator, db: DbSession) -> GenerationAccepted:
    generation, job = service.start_generation(db, principal, payload, preview=True)
    return _accept(db, generation, job)


@router.get("/generations", response_model=list[GenerationRead])
def list_generations(
    principal: Reader,
    db: DbSession,
    page: PageParams = Depends(),
    project_id: uuid.UUID | None = None,
) -> list[GenerationRead]:
    rows = service.list_generations(db, principal, project_id, page.limit, page.offset)
    return [service.to_read(db, row, include_segments=False) for row in rows]


@router.get("/generations/{generation_id}", response_model=GenerationRead)
def get_generation(generation_id: uuid.UUID, principal: Reader, db: DbSession) -> GenerationRead:
    return service.to_read(db, service.get_generation(db, principal, generation_id))
