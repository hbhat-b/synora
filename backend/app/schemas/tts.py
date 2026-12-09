from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.common import ApiModel
from app.schemas.jobs import JobRead

MAX_SCRIPT_CHARACTERS = 100_000


class PauseConfig(ApiModel):
    sentence_ms: int = Field(default=350, ge=0, le=3000)
    paragraph_ms: int = Field(default=800, ge=0, le=5000)


class GenerateRequest(ApiModel):
    text: str = Field(min_length=1, max_length=MAX_SCRIPT_CHARACTERS)
    provider_id: str = Field(max_length=64)
    voice: str = Field(min_length=1, max_length=160)
    language: str = Field(min_length=2, max_length=16)
    parameters: dict[str, Any] = Field(default_factory=dict)
    pauses: PauseConfig = Field(default_factory=PauseConfig)
    project_id: uuid.UUID | None = None
    title: str = Field(default="", max_length=200)
    previous_generation_id: uuid.UUID | None = None
    regenerate_positions: list[int] = Field(default_factory=list, max_length=500)
    voice_profile_id: uuid.UUID | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)


class PreviewRequest(ApiModel):
    text: str = Field(min_length=1, max_length=500)
    provider_id: str = Field(max_length=64)
    voice: str = Field(min_length=1, max_length=160)
    language: str = Field(min_length=2, max_length=16)
    parameters: dict[str, Any] = Field(default_factory=dict)
    project_id: uuid.UUID | None = None
    voice_profile_id: uuid.UUID | None = None


class SegmentRead(ApiModel):
    position: int
    paragraph_index: int
    display_text: str
    synthesis_text: str
    replacements: list[dict[str, Any]]
    start_seconds: float | None
    duration_seconds: float | None
    inference_seconds: float | None
    from_cache: bool


class GenerationOutput(ApiModel):
    format: str
    asset_id: uuid.UUID


class GenerationRead(ApiModel):
    id: uuid.UUID
    project_id: uuid.UUID | None
    provider_id: str
    model_version: str
    voice_id: str
    voice_profile_id: uuid.UUID | None
    language: str
    parameters: dict[str, Any]
    display_text: str
    status: str
    output_asset_id: uuid.UUID | None
    duration_seconds: float | None
    inference_seconds: float | None
    created_at: datetime
    outputs: list[GenerationOutput] = Field(default_factory=list)
    segments: list[SegmentRead] = Field(default_factory=list)


class GenerationAccepted(ApiModel):
    generation: GenerationRead
    job: JobRead


class ParameterRead(ApiModel):
    name: str
    label: str
    kind: str
    default: float | str | bool
    minimum: float | None
    maximum: float | None
    step: float | None
    description: str


class VoiceRead(ApiModel):
    id: str
    name: str
    languages: list[str]
    gender: str | None
    description: str
    synthetic: bool


class LanguageRead(ApiModel):
    code: str
    name: str


class TTSModelRead(ApiModel):
    id: str
    name: str
    model_version: str
    license: str
    available: bool
    unavailable_reason: str | None
    capabilities: list[str]
    languages: list[LanguageRead]
    voices: list[VoiceRead]
    parameters: list[ParameterRead]
    sample_rate: int
    max_segment_chars: int
    expressive_tags: list[str]
