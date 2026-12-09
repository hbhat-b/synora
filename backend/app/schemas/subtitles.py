from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import ApiModel


class SubtitleStyle(ApiModel):
    font: str = Field(default="DejaVu Sans", max_length=60)
    size: int = Field(default=44, ge=12, le=160)
    color: str = Field(default="#F8FAFC", pattern=r"^#[0-9A-Fa-f]{6}$")
    background_opacity: float = Field(default=0.55, ge=0, le=1)
    position: Literal["bottom", "middle", "top"] = "bottom"
    margin: int = Field(default=60, ge=0, le=600)
    max_lines: int = Field(default=2, ge=1, le=4)
    max_chars_per_line: int = Field(default=42, ge=16, le=80)
    bold: bool = False


class GenerateSubtitles(ApiModel):
    source: Literal["transcription", "speech_generation"]
    source_id: uuid.UUID
    name: str = Field(default="Captions", max_length=200)
    project_id: uuid.UUID | None = None
    style: SubtitleStyle = Field(default_factory=SubtitleStyle)


class CueRead(ApiModel):
    position: int
    start_seconds: float
    end_seconds: float
    text: str


class CueWrite(ApiModel):
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(gt=0)
    text: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def ordered(self) -> CueWrite:
        if self.end_seconds <= self.start_seconds:
            raise ValueError("cue must end after it starts")
        return self


class CueIssueRead(ApiModel):
    index: int
    kind: str
    message: str


class SubtitleTrackRead(ApiModel):
    id: uuid.UUID
    project_id: uuid.UUID | None
    name: str
    language: str
    source: str
    source_id: uuid.UUID | None
    style: dict[str, object]
    created_at: datetime
    updated_at: datetime
    cues: list[CueRead] = Field(default_factory=list)
    issues: list[CueIssueRead] = Field(default_factory=list)


class SubtitleTrackUpdate(ApiModel):
    name: str | None = Field(default=None, max_length=200)
    style: SubtitleStyle | None = None
    cues: list[CueWrite] | None = Field(default=None, max_length=10000)


class SearchReplaceCues(ApiModel):
    find: str = Field(min_length=1, max_length=200)
    replace: str = Field(max_length=200)
    case_sensitive: bool = False


class RemoveStreamsRequest(ApiModel):
    asset_id: uuid.UUID
