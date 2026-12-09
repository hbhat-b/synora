from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.common import ApiModel
from app.schemas.jobs import JobRead

CONSENT_SCOPES = ("personal", "workspace", "commercial")


class ConsentRead(ApiModel):
    id: uuid.UUID
    consented_at: datetime
    scope: str
    speaker_name: str
    statement: str
    revoked_at: datetime | None
    reference_asset_id: uuid.UUID | None


class VoiceProfileRead(ApiModel):
    id: uuid.UUID
    name: str
    provider_id: str
    language: str
    version: int
    project_id: uuid.UUID | None
    reference_asset_id: uuid.UUID | None
    reference_transcript: str
    quality_report: dict[str, Any]
    provider_voice_name: str | None
    is_favorite: bool
    created_at: datetime
    updated_at: datetime
    consent_active: bool = False
    consents: list[ConsentRead] = Field(default_factory=list)


class VoiceProfileAccepted(ApiModel):
    profile: VoiceProfileRead
    job: JobRead


class LibraryVoice(ApiModel):
    provider_id: str
    provider_name: str
    id: str
    name: str
    languages: list[str]
    gender: str | None
    description: str
    synthetic: bool
    available: bool
    favorite: bool


class FavoriteToggle(ApiModel):
    provider_id: str = Field(max_length=64)
    voice_id: str = Field(max_length=160)
    favorite: bool


class RevokeRequest(ApiModel):
    reason: str = Field(default="", max_length=500)
    delete_reference: bool = False
