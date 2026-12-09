from __future__ import annotations

import contextlib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models import MediaAsset, SpeechGeneration, VoiceProfile
from app.providers.storage.factory import get_storage
from app.providers.tts.base import TTSProviderError
from app.services.voices.consent import active_consent


@dataclass(frozen=True)
class VoiceRequest:
    voice: str
    reference_audio: Path | None = None
    reference_text: str | None = None


def resolve_voice_request(db: Session, generation: SpeechGeneration) -> VoiceRequest:
    """Map a generation to provider voice inputs, re-checking consent at execution time."""
    if generation.voice_profile_id is None:
        return VoiceRequest(voice=generation.voice_id)
    profile = db.get(VoiceProfile, generation.voice_profile_id)
    if profile is None or profile.deleted_at is not None:
        raise TTSProviderError("Voice profile was deleted")
    if active_consent(db, profile.id) is None:
        raise TTSProviderError("Voice consent was revoked; generation is not permitted")
    reference: Path | None = None
    if profile.reference_asset_id:
        asset = db.get(MediaAsset, profile.reference_asset_id)
        if asset is not None and asset.deleted_at is None:
            reference = get_storage().local_path(asset.storage_key)
    voice = profile.provider_voice_name or generation.voice_id
    return VoiceRequest(voice, reference, profile.reference_transcript or None)


@contextlib.contextmanager
def generation_status_guard(db: Session, generation: SpeechGeneration) -> Iterator[None]:
    """Keep the generation's status consistent with its job when processing stops early."""
    try:
        yield
    except BaseException as error:
        db.rollback()
        generation.status = "cancelled" if type(error).__name__ == "JobCancelledError" else "failed"
        db.commit()
        raise
