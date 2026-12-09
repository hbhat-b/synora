from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import NotFoundError, UnavailableError, ValidationFailedError
from app.db.models import Job, ScriptSegment, SpeechGeneration
from app.providers.tts.base import ProviderInfo, TTSProviderError, validate_parameters
from app.providers.tts.registry import get_tts_provider
from app.schemas.tts import (
    GenerateRequest,
    GenerationOutput,
    GenerationRead,
    PreviewRequest,
    SegmentRead,
)
from app.services.jobs import service as jobs
from app.services.jobs.states import JobQueue
from app.services.projects.service import ensure_project
from app.services.voices.consent import ensure_voice_usable

PREVIEW_PRIORITY = 9
GENERATION_PRIORITY = 5


def get_generation(db: Session, principal: Principal, generation_id: uuid.UUID) -> SpeechGeneration:
    generation = db.scalar(
        select(SpeechGeneration).where(
            SpeechGeneration.id == generation_id,
            SpeechGeneration.workspace_id == principal.workspace_id,
        )
    )
    if generation is None:
        raise NotFoundError("Generation not found")
    return generation


def resolve_provider(provider_id: str) -> ProviderInfo:
    try:
        info = get_tts_provider(provider_id).info()
    except TTSProviderError as error:
        raise ValidationFailedError(str(error)) from error
    if not info.available:
        raise UnavailableError(f"{info.name} is unavailable: {info.unavailable_reason}")
    return info


def _validate_voice(info: ProviderInfo, voice: str, language: str) -> None:
    if language not in {item.code for item in info.languages}:
        raise ValidationFailedError(f"{info.name} does not support language {language!r}")
    if info.voice(voice) is None:
        raise ValidationFailedError(f"Voice {voice!r} is not available for {info.name}")


def _parameters(info: ProviderInfo, parameters: dict[str, Any]) -> dict[str, Any]:
    try:
        return validate_parameters(info, parameters)
    except (TTSProviderError, ValueError) as error:
        raise ValidationFailedError(str(error)) from error


def start_generation(
    db: Session, principal: Principal, payload: GenerateRequest | PreviewRequest, *, preview: bool
) -> tuple[SpeechGeneration, Job]:
    ensure_project(db, principal, payload.project_id)
    voice_version = 1
    if payload.voice_profile_id:
        profile = ensure_voice_usable(db, principal, payload.voice_profile_id, payload.provider_id)
        voice_version = profile.version
    info = resolve_provider(payload.provider_id)
    if not payload.voice_profile_id:
        _validate_voice(info, payload.voice, payload.language)
    parameters = _parameters(info, payload.parameters)
    options: dict[str, Any] = {"preview": preview, "voice_version": voice_version}
    if isinstance(payload, GenerateRequest):
        options["pauses"] = payload.pauses.model_dump()
        options["title"] = payload.title
        options["force_positions"] = sorted(set(payload.regenerate_positions))
        if payload.previous_generation_id:
            get_generation(db, principal, payload.previous_generation_id)
            options["previous_generation_id"] = str(payload.previous_generation_id)
    generation = SpeechGeneration(
        workspace_id=principal.workspace_id,
        project_id=payload.project_id,
        created_by_id=principal.user_id,
        provider_id=info.id,
        model_version=info.model_version,
        voice_id=payload.voice,
        voice_profile_id=payload.voice_profile_id,
        language=payload.language,
        parameters={**parameters, "_options": options},
        display_text=payload.text,
    )
    db.add(generation)
    db.flush()
    idempotency = payload.idempotency_key if isinstance(payload, GenerateRequest) else None
    job = jobs.create_job(
        db,
        principal,
        kind="tts.preview" if preview else "tts.generate",
        queue=JobQueue.TTS,
        parameters={"generation_id": str(generation.id)},
        project_id=payload.project_id,
        idempotency_key=idempotency,
        priority=PREVIEW_PRIORITY if preview else GENERATION_PRIORITY,
    )
    return generation, job


def to_read(
    db: Session, generation: SpeechGeneration, include_segments: bool = True
) -> GenerationRead:
    read = GenerationRead.model_validate(generation)
    read.parameters = {k: v for k, v in generation.parameters.items() if not k.startswith("_")}
    read.outputs = [
        GenerationOutput.model_validate(item) for item in generation.parameters.get("_outputs", [])
    ]
    if include_segments:
        segments = db.scalars(
            select(ScriptSegment)
            .where(ScriptSegment.generation_id == generation.id)
            .order_by(ScriptSegment.position)
        )
        read.segments = [SegmentRead.model_validate(segment) for segment in segments]
    return read


def list_generations(
    db: Session, principal: Principal, project_id: uuid.UUID | None, limit: int, offset: int
) -> list[SpeechGeneration]:
    query = select(SpeechGeneration).where(SpeechGeneration.workspace_id == principal.workspace_id)
    if project_id:
        query = query.where(SpeechGeneration.project_id == project_id)
    query = query.order_by(SpeechGeneration.created_at.desc()).limit(limit).offset(offset)
    return list(db.scalars(query))
