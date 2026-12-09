from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.common import ApiModel


class AnalyzeVideoRequest(ApiModel):
    asset_id: uuid.UUID
    threshold: float = Field(default=27.0, ge=5, le=80)


class SceneRead(ApiModel):
    id: uuid.UUID
    position: int
    start_seconds: float
    end_seconds: float
    thumbnail_key: str | None
    change_score: float | None
    motion_ratio: float | None
    description: str
    description_source: str


class Anchor(ApiModel):
    scene: int = Field(ge=0)
    narration_seconds: float = Field(ge=0)


class MapNarrationRequest(ApiModel):
    project_id: uuid.UUID
    video_asset_id: uuid.UUID
    replacement_asset_id: uuid.UUID
    original_transcription_id: uuid.UUID | None = None
    stt_model_id: str = Field(default="faster-whisper-small", max_length=64)
    language: str | None = Field(default=None, max_length=16)
    scene_descriptions: dict[int, str] = Field(default_factory=dict)
    anchors: list[Anchor] = Field(default_factory=list, max_length=200)
    threshold: float = Field(default=27.0, ge=5, le=80)


class MappingRead(ApiModel):
    id: uuid.UUID
    position: int
    scene_id: uuid.UUID
    original_text: str
    replacement_text: str
    original_start: float
    original_end: float
    narration_start: float
    narration_end: float
    proposed_start: float
    proposed_end: float
    adjustment: dict[str, Any]
    confidence: float
    confidence_detail: dict[str, Any]
    ambiguous: bool
    locked: bool
    approved_at: datetime | None


class SyncPlanRead(ApiModel):
    id: uuid.UUID
    status: str
    project_id: uuid.UUID | None
    video_asset_id: str
    replacement_asset_id: str
    semantic: bool
    notes: list[str]
    mappings: list[MappingRead]
    scenes: list[SceneRead]
    approved: bool
    timeline_id: str | None


class MappingUpdate(ApiModel):
    narration_start: float | None = Field(default=None, ge=0)
    narration_end: float | None = Field(default=None, ge=0)
    locked: bool | None = None


class ApproveResult(ApiModel):
    timeline_id: uuid.UUID
    plan: SyncPlanRead
