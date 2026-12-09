from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdentifierMixin, TimestampMixin


class VideoScene(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "video_scenes"
    __table_args__ = (Index("ix_video_scenes_order", "asset_id", "position"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("media_assets.id", ondelete="CASCADE"))
    analysis_job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL")
    )
    position: Mapped[int]
    start_seconds: Mapped[float]
    end_seconds: Mapped[float]
    thumbnail_key: Mapped[str | None] = mapped_column(String(512))
    change_score: Mapped[float | None]
    motion_ratio: Mapped[float | None]
    description: Mapped[str] = mapped_column(Text, default="")
    description_source: Mapped[str] = mapped_column(String(32), default="none")


class NarrationMapping(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "narration_mappings"
    __table_args__ = (Index("ix_narration_mappings_order", "sync_plan_id", "position"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    sync_plan_id: Mapped[uuid.UUID] = mapped_column(index=True)
    scene_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("video_scenes.id", ondelete="CASCADE"))
    position: Mapped[int]
    original_text: Mapped[str] = mapped_column(Text, default="")
    replacement_text: Mapped[str] = mapped_column(Text, default="")
    original_start: Mapped[float]
    original_end: Mapped[float]
    narration_start: Mapped[float]
    narration_end: Mapped[float]
    proposed_start: Mapped[float]
    proposed_end: Mapped[float]
    adjustment: Mapped[dict[str, Any]] = mapped_column(default=dict)
    confidence: Mapped[float]
    confidence_detail: Mapped[dict[str, Any]] = mapped_column(default=dict)
    ambiguous: Mapped[bool] = mapped_column(default=False)
    locked: Mapped[bool] = mapped_column(default=False)
    approved_at: Mapped[datetime | None]


class Timeline(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "timelines"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    current_version: Mapped[int] = mapped_column(default=1)
    document: Mapped[dict[str, Any]] = mapped_column(default=dict)


class TimelineVersion(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "timeline_versions"
    __table_args__ = (UniqueConstraint("timeline_id", "version"),)

    timeline_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timelines.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int]
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str] = mapped_column(String(255), default="")
    document: Mapped[dict[str, Any]]


class TimelineTrack(IdentifierMixin, Base):
    __tablename__ = "timeline_tracks"
    __table_args__ = (UniqueConstraint("timeline_version_id", "position"),)

    timeline_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timeline_versions.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(120))
    muted: Mapped[bool] = mapped_column(default=False)
    solo: Mapped[bool] = mapped_column(default=False)
    volume: Mapped[float] = mapped_column(default=1.0)


class TimelineClip(IdentifierMixin, Base):
    __tablename__ = "timeline_clips"

    track_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timeline_tracks.id", ondelete="CASCADE"), index=True
    )
    asset_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_assets.id", ondelete="SET NULL")
    )
    source_start: Mapped[float]
    source_end: Mapped[float]
    timeline_start: Mapped[float]
    parameters: Mapped[dict[str, Any]] = mapped_column(default=dict)


class SubtitleTrack(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "subtitle_tracks"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    language: Mapped[str] = mapped_column(String(16), default="und")
    source: Mapped[str] = mapped_column(String(32))
    source_id: Mapped[uuid.UUID | None]
    style: Mapped[dict[str, Any]] = mapped_column(default=dict)


class SubtitleCue(IdentifierMixin, Base):
    __tablename__ = "subtitle_cues"
    __table_args__ = (Index("ix_subtitle_cues_order", "track_id", "position"),)

    track_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subtitle_tracks.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    start_seconds: Mapped[float]
    end_seconds: Mapped[float]
    text: Mapped[str] = mapped_column(Text)
    words: Mapped[list[Any]] = mapped_column(default=list)
