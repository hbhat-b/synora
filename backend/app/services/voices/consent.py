"""Voice consent enforcement shared by generation and Voice Lab."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import NotFoundError, PermissionDeniedError, ValidationFailedError
from app.db.models import VoiceConsentRecord, VoiceProfile


def active_consent(db: Session, profile_id: uuid.UUID) -> VoiceConsentRecord | None:
    return db.scalar(
        select(VoiceConsentRecord)
        .where(
            VoiceConsentRecord.voice_profile_id == profile_id,
            VoiceConsentRecord.revoked_at.is_(None),
        )
        .order_by(VoiceConsentRecord.consented_at.desc())
    )


def ensure_voice_usable(
    db: Session, principal: Principal, profile_id: uuid.UUID, provider_id: str
) -> VoiceProfile:
    """Refuse generation with a cloned voice unless an unrevoked consent record exists."""
    profile = db.scalar(
        select(VoiceProfile).where(
            VoiceProfile.id == profile_id,
            VoiceProfile.workspace_id == principal.workspace_id,
            VoiceProfile.deleted_at.is_(None),
        )
    )
    if profile is None:
        raise NotFoundError("Voice profile not found")
    if profile.provider_id != provider_id:
        raise ValidationFailedError("Voice profile belongs to a different model")
    if active_consent(db, profile.id) is None:
        raise PermissionDeniedError(
            "Consent for this voice profile has been revoked or was never recorded"
        )
    return profile
