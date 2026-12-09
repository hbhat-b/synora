from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from typing import BinaryIO

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import NotFoundError, ValidationFailedError
from app.db.models import FavoriteVoice, Job, VoiceConsentRecord, VoiceProfile
from app.providers.tts.base import TTSCapability
from app.providers.tts.registry import get_tts_provider, list_tts_providers
from app.schemas.voices import CONSENT_SCOPES, ConsentRead, LibraryVoice, VoiceProfileRead
from app.services.assets.service import soft_delete_asset, upload_asset
from app.services.jobs import service as jobs
from app.services.jobs.states import JobQueue
from app.services.projects.service import ensure_project
from app.services.voices.consent import active_consent

DEFAULT_STATEMENT = (
    "I confirm that I am the speaker in this recording, or that I have the speaker's explicit "
    "permission to create and use a synthetic version of this voice within the stated scope."
)
CLONING_PROVIDERS = ("maya2-native",)


def get_profile(db: Session, principal: Principal, profile_id: uuid.UUID) -> VoiceProfile:
    profile = db.scalar(
        select(VoiceProfile).where(
            VoiceProfile.id == profile_id,
            VoiceProfile.workspace_id == principal.workspace_id,
            VoiceProfile.deleted_at.is_(None),
        )
    )
    if profile is None:
        raise NotFoundError("Voice profile not found")
    return profile


def to_read(db: Session, profile: VoiceProfile) -> VoiceProfileRead:
    read = VoiceProfileRead.model_validate(profile)
    consents = db.scalars(
        select(VoiceConsentRecord)
        .where(VoiceConsentRecord.voice_profile_id == profile.id)
        .order_by(VoiceConsentRecord.consented_at.desc())
    )
    read.consents = [ConsentRead.model_validate(item) for item in consents]
    read.consent_active = active_consent(db, profile.id) is not None
    return read


def list_profiles(db: Session, principal: Principal) -> list[VoiceProfile]:
    return list(
        db.scalars(
            select(VoiceProfile)
            .where(
                VoiceProfile.workspace_id == principal.workspace_id,
                VoiceProfile.deleted_at.is_(None),
            )
            .order_by(VoiceProfile.updated_at.desc())
        )
    )


def _validate_consent(confirmed: bool, speaker_name: str, scope: str) -> None:
    if not confirmed:
        raise ValidationFailedError("Explicit consent confirmation is required to create a voice")
    if not speaker_name.strip():
        raise ValidationFailedError("Name the person whose voice this is")
    if scope not in CONSENT_SCOPES:
        raise ValidationFailedError(f"Consent scope must be one of {', '.join(CONSENT_SCOPES)}")


def create_profile(
    db: Session,
    principal: Principal,
    *,
    name: str,
    language: str,
    provider_id: str,
    transcript: str,
    filename: str,
    source: BinaryIO,
    consent_confirmed: bool,
    speaker_name: str,
    scope: str,
    project_id: uuid.UUID | None,
) -> tuple[VoiceProfile, Job]:
    _validate_consent(consent_confirmed, speaker_name, scope)
    if provider_id not in CLONING_PROVIDERS:
        raise ValidationFailedError(
            "Only models with voice cloning support can use reference voices"
        )
    if not re.fullmatch(r"[a-z]{2,3}(-[a-z0-9]{2,8})?", language):
        raise ValidationFailedError("Invalid language code")
    ensure_project(db, principal, project_id)
    asset = upload_asset(db, principal, filename=filename, source=source, project_id=project_id)
    if asset.kind != "audio":
        raise ValidationFailedError("Reference must be an audio recording")
    assert principal.user_id is not None
    profile = VoiceProfile(
        workspace_id=principal.workspace_id,
        project_id=project_id,
        owner_id=principal.user_id,
        name=name.strip()[:120],
        provider_id=provider_id,
        language=language,
        reference_asset_id=asset.id,
        reference_transcript=transcript.strip(),
    )
    db.add(profile)
    db.flush()
    db.add(
        VoiceConsentRecord(
            voice_profile_id=profile.id,
            owner_id=principal.user_id,
            reference_asset_id=asset.id,
            consented_at=datetime.now(UTC),
            scope=scope,
            statement=DEFAULT_STATEMENT,
            speaker_name=speaker_name.strip()[:120],
        )
    )
    job = jobs.create_job(
        db,
        principal,
        kind="voice.analyze",
        queue=JobQueue.STT,
        parameters={"profile_id": str(profile.id)},
        project_id=project_id,
    )
    return profile, job


def new_reference_version(
    db: Session,
    principal: Principal,
    profile: VoiceProfile,
    *,
    filename: str,
    source: BinaryIO,
    transcript: str,
    consent_confirmed: bool,
    speaker_name: str,
    scope: str,
) -> Job:
    _validate_consent(consent_confirmed, speaker_name, scope)
    asset = upload_asset(
        db, principal, filename=filename, source=source, project_id=profile.project_id
    )
    assert principal.user_id is not None
    profile.reference_asset_id = asset.id
    profile.reference_transcript = transcript.strip()
    profile.version += 1
    profile.provider_voice_name = None
    profile.quality_report = {}
    db.add(
        VoiceConsentRecord(
            voice_profile_id=profile.id,
            owner_id=principal.user_id,
            reference_asset_id=asset.id,
            consented_at=datetime.now(UTC),
            scope=scope,
            statement=DEFAULT_STATEMENT,
            speaker_name=speaker_name.strip()[:120],
        )
    )
    return jobs.create_job(
        db,
        principal,
        kind="voice.analyze",
        queue=JobQueue.STT,
        parameters={"profile_id": str(profile.id)},
        project_id=profile.project_id,
    )


def revoke(db: Session, principal: Principal, profile: VoiceProfile, delete_reference: bool) -> int:
    now = datetime.now(UTC)
    revoked = 0
    for record in db.scalars(
        select(VoiceConsentRecord).where(
            VoiceConsentRecord.voice_profile_id == profile.id,
            VoiceConsentRecord.revoked_at.is_(None),
        )
    ):
        record.revoked_at = now
        record.revoked_by_id = principal.user_id
        revoked += 1
    if delete_reference and profile.reference_asset_id:
        soft_delete_asset(db, principal, profile.reference_asset_id)
        profile.reference_asset_id = None
    return revoked


def delete_profile(db: Session, principal: Principal, profile: VoiceProfile) -> None:
    revoke(db, principal, profile, delete_reference=True)
    profile.deleted_at = datetime.now(UTC)


def library(db: Session, principal: Principal) -> list[LibraryVoice]:
    favorites = {
        (row.provider_id, row.voice_id)
        for row in db.scalars(
            select(FavoriteVoice).where(FavoriteVoice.user_id == principal.user_id)
        )
    }
    voices: list[LibraryVoice] = []
    for info in list_tts_providers():
        for voice in info.voices:
            if not voice.synthetic:
                continue
            voices.append(
                LibraryVoice(
                    provider_id=info.id,
                    provider_name=info.name,
                    id=voice.id,
                    name=voice.name,
                    languages=list(voice.languages),
                    gender=voice.gender,
                    description=voice.description,
                    synthetic=True,
                    available=info.available,
                    favorite=(info.id, voice.id) in favorites,
                )
            )
    return voices


def set_favorite(
    db: Session, principal: Principal, provider_id: str, voice_id: str, favorite: bool
) -> None:
    existing = db.scalar(
        select(FavoriteVoice).where(
            FavoriteVoice.user_id == principal.user_id,
            FavoriteVoice.provider_id == provider_id,
            FavoriteVoice.voice_id == voice_id,
        )
    )
    if favorite and existing is None:
        assert principal.user_id is not None
        db.add(FavoriteVoice(user_id=principal.user_id, provider_id=provider_id, voice_id=voice_id))
    elif not favorite and existing is not None:
        db.delete(existing)


def cloning_available() -> dict[str, str | None]:
    result: dict[str, str | None] = {}
    for provider_id in CLONING_PROVIDERS:
        info = get_tts_provider(provider_id).info()
        ok = info.available and info.supports(TTSCapability.VOICE_CLONING)
        result[provider_id] = (
            None if ok else (info.unavailable_reason or "Voice cloning unsupported")
        )
    return result
