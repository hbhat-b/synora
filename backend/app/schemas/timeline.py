"""Timeline document: the edit decision list that is the source of truth for video edits."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from app.schemas.common import ApiModel

TrackKind = Literal[
    "video",
    "original_audio",
    "narration",
    "music",
    "subtitles",
    "image_overlay",
    "text_overlay",
    "markers",
]


class MediaClip(ApiModel):
    type: Literal["media"] = "media"
    id: str = Field(min_length=1, max_length=40)
    asset_id: uuid.UUID
    source_start: float = Field(ge=0)
    source_end: float = Field(gt=0)
    timeline_start: float = Field(ge=0)
    volume: float = Field(default=1.0, ge=0, le=4)
    hold_seconds: float = Field(default=0, ge=0, le=600)

    @model_validator(mode="after")
    def ordered(self) -> MediaClip:
        if self.source_end <= self.source_start:
            raise ValueError("clip source_end must be after source_start")
        return self

    @property
    def duration(self) -> float:
        return self.source_end - self.source_start + self.hold_seconds


class ImageOverlayClip(ApiModel):
    type: Literal["image"] = "image"
    id: str = Field(min_length=1, max_length=40)
    asset_id: uuid.UUID
    timeline_start: float = Field(ge=0)
    duration: float = Field(gt=0, le=36000)
    x: float = Field(default=0, ge=0, le=1)
    y: float = Field(default=0, ge=0, le=1)
    width: float = Field(default=0.25, gt=0, le=1)
    opacity: float = Field(default=1, ge=0, le=1)


class TextOverlayClip(ApiModel):
    type: Literal["text"] = "text"
    id: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=500)
    timeline_start: float = Field(ge=0)
    duration: float = Field(gt=0, le=36000)
    x: float = Field(default=0.05, ge=0, le=1)
    y: float = Field(default=0.05, ge=0, le=1)
    font_size: int = Field(default=36, ge=8, le=200)
    color: str = Field(default="#F8FAFC", pattern=r"^#[0-9A-Fa-f]{6}$")
    background: str | None = Field(default="#0B1020", pattern=r"^#[0-9A-Fa-f]{6}$")
    background_opacity: float = Field(default=0.6, ge=0, le=1)


class SubtitleClip(ApiModel):
    type: Literal["subtitles"] = "subtitles"
    id: str = Field(min_length=1, max_length=40)
    subtitle_track_id: uuid.UUID
    burn_in: bool = True


class Marker(ApiModel):
    type: Literal["marker"] = "marker"
    id: str = Field(min_length=1, max_length=40)
    time: float = Field(ge=0)
    label: str = Field(default="", max_length=120)


Clip = Annotated[
    MediaClip | ImageOverlayClip | TextOverlayClip | SubtitleClip | Marker,
    Field(discriminator="type"),
]


class Track(ApiModel):
    id: str = Field(min_length=1, max_length=40)
    kind: TrackKind
    name: str = Field(max_length=120)
    muted: bool = False
    solo: bool = False
    volume: float = Field(default=1.0, ge=0, le=4)
    clips: list[Clip] = Field(default_factory=list, max_length=2000)


class TimelineDocument(ApiModel):
    version: Literal[1] = 1
    width: int = Field(ge=16, le=7680)
    height: int = Field(ge=16, le=4320)
    fps: float = Field(gt=0, le=240)
    tracks: list[Track] = Field(max_length=32)

    @model_validator(mode="after")
    def consistent(self) -> TimelineDocument:
        identifiers = [track.id for track in self.tracks]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("track ids must be unique")
        for track in self.tracks:
            allowed = _ALLOWED_CLIPS[track.kind]
            for clip in track.clips:
                if clip.type not in allowed:
                    raise ValueError(f"{clip.type} clips are not allowed on {track.kind} tracks")
        return self

    def duration(self) -> float:
        end = 0.0
        for track in self.tracks:
            for clip in track.clips:
                if isinstance(clip, MediaClip | ImageOverlayClip | TextOverlayClip):
                    end = max(end, clip.timeline_start + clip.duration)
        return round(end, 3)


_ALLOWED_CLIPS: dict[str, set[str]] = {
    "video": {"media"},
    "original_audio": {"media"},
    "narration": {"media"},
    "music": {"media"},
    "subtitles": {"subtitles"},
    "image_overlay": {"image"},
    "text_overlay": {"text"},
    "markers": {"marker"},
}


class TimelineCreate(ApiModel):
    project_id: uuid.UUID
    name: str = Field(default="Main timeline", max_length=200)
    source_asset_id: uuid.UUID | None = None


class TimelineSave(ApiModel):
    document: TimelineDocument
    expected_version: int = Field(ge=1)
    note: str = Field(default="", max_length=255)
    autosave: bool = False


class TimelineRead(ApiModel):
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    current_version: int
    document: dict[str, Any]
    updated_at: datetime


class TimelineVersionRead(ApiModel):
    version: int
    note: str
    created_at: datetime


class RenderPreset(ApiModel):
    preset: Literal["original", "1080p", "720p", "custom"] = "original"
    width: int | None = Field(default=None, ge=16, le=7680)
    height: int | None = Field(default=None, ge=16, le=4320)


class VideoRenderRequest(RenderPreset):
    timeline_id: uuid.UUID
    preview: bool = False
