from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdentifierMixin, TimestampMixin


class Transcription(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "transcriptions"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("media_assets.id", ondelete="CASCADE"))
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    provider_id: Mapped[str] = mapped_column(String(64))
    model_version: Mapped[str] = mapped_column(String(64))
    language: Mapped[str | None] = mapped_column(String(16))
    language_probability: Mapped[float | None]
    requested_language: Mapped[str | None] = mapped_column(String(16))
    timestamp_precision: Mapped[str] = mapped_column(String(32), default="segment")
    alignment_note: Mapped[str] = mapped_column(Text, default="")
    diarized: Mapped[bool] = mapped_column(default=False)
    speakers: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    current_version: Mapped[int] = mapped_column(default=1)
    duration_seconds: Mapped[float | None]
    inference_seconds: Mapped[float | None]


class TranscriptVersion(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "transcript_versions"
    __table_args__ = (UniqueConstraint("transcription_id", "version"),)

    transcription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcriptions.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int]
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str] = mapped_column(String(255), default="")
    snapshot: Mapped[list[Any]]


class TranscriptSegment(IdentifierMixin, Base):
    __tablename__ = "transcript_segments"
    __table_args__ = (Index("ix_transcript_segments_order", "transcription_id", "position"),)

    transcription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcriptions.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    start_seconds: Mapped[float]
    end_seconds: Mapped[float]
    text: Mapped[str] = mapped_column(Text)
    speaker: Mapped[str | None] = mapped_column(String(64))
    average_log_probability: Mapped[float | None]
    no_speech_probability: Mapped[float | None]


class WordTimestamp(IdentifierMixin, Base):
    __tablename__ = "word_timestamps"
    __table_args__ = (Index("ix_word_timestamps_order", "segment_id", "position"),)

    segment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcript_segments.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    word: Mapped[str] = mapped_column(String(200))
    start_seconds: Mapped[float]
    end_seconds: Mapped[float]
    probability: Mapped[float | None]
    aligned: Mapped[bool] = mapped_column(default=False)
