from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdentifierMixin, TimestampMixin


class VoiceProfile(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "voice_profiles"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE")
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120))
    provider_id: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(16))
    version: Mapped[int] = mapped_column(default=1)
    reference_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_assets.id", ondelete="SET NULL")
    )
    reference_transcript: Mapped[str] = mapped_column(Text, default="")
    quality_report: Mapped[dict[str, Any]] = mapped_column(default=dict)
    provider_voice_name: Mapped[str | None] = mapped_column(String(120))
    is_favorite: Mapped[bool] = mapped_column(default=False)
    deleted_at: Mapped[datetime | None]


class VoiceConsentRecord(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "voice_consent_records"

    voice_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("voice_profiles.id", ondelete="CASCADE"), index=True
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    reference_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_assets.id", ondelete="SET NULL")
    )
    consented_at: Mapped[datetime]
    scope: Mapped[str] = mapped_column(String(64))
    statement: Mapped[str] = mapped_column(Text)
    speaker_name: Mapped[str] = mapped_column(String(120))
    revoked_at: Mapped[datetime | None]
    revoked_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class FavoriteVoice(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "favorite_voices"
    __table_args__ = (UniqueConstraint("user_id", "provider_id", "voice_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    provider_id: Mapped[str] = mapped_column(String(64))
    voice_id: Mapped[str] = mapped_column(String(160))


class PronunciationDictionary(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "pronunciation_dictionaries"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(default=True)


class PronunciationEntry(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "pronunciation_entries"
    __table_args__ = (UniqueConstraint("dictionary_id", "term", "language"),)

    dictionary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pronunciation_dictionaries.id", ondelete="CASCADE"), index=True
    )
    term: Mapped[str] = mapped_column(String(200))
    alias: Mapped[str] = mapped_column(String(400))
    language: Mapped[str] = mapped_column(String(16), default="*")
    case_sensitive: Mapped[bool] = mapped_column(default=False)
    whole_word: Mapped[bool] = mapped_column(default=True)
    phonetic: Mapped[str | None] = mapped_column(String(400))
    priority: Mapped[int] = mapped_column(default=0)
    enabled: Mapped[bool] = mapped_column(default=True)


class Script(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "scripts"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    language: Mapped[str] = mapped_column(String(16))
    current_version: Mapped[int] = mapped_column(default=1)


class ScriptVersion(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "script_versions"
    __table_args__ = (UniqueConstraint("script_id", "version"),)

    script_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scripts.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int]
    body: Mapped[str] = mapped_column(Text)
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class ScriptSegment(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "script_segments"
    __table_args__ = (Index("ix_script_segments_order", "generation_id", "position"),)

    generation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("speech_generations.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    paragraph_index: Mapped[int]
    display_text: Mapped[str] = mapped_column(Text)
    synthesis_text: Mapped[str] = mapped_column(Text)
    replacements: Mapped[list[Any]] = mapped_column(default=list)
    cache_key: Mapped[str] = mapped_column(String(64), index=True)
    storage_key: Mapped[str | None] = mapped_column(String(512))
    start_seconds: Mapped[float | None]
    duration_seconds: Mapped[float | None]
    inference_seconds: Mapped[float | None]
    from_cache: Mapped[bool] = mapped_column(default=False)


class SpeechGeneration(IdentifierMixin, TimestampMixin, Base):
    __tablename__ = "speech_generations"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    script_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("scripts.id", ondelete="SET NULL")
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    provider_id: Mapped[str] = mapped_column(String(64))
    model_version: Mapped[str] = mapped_column(String(64))
    voice_id: Mapped[str] = mapped_column(String(160))
    voice_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("voice_profiles.id", ondelete="SET NULL")
    )
    language: Mapped[str] = mapped_column(String(16))
    parameters: Mapped[dict[str, Any]] = mapped_column(default=dict)
    display_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    output_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_assets.id", ondelete="SET NULL")
    )
    duration_seconds: Mapped[float | None]
    inference_seconds: Mapped[float | None]
