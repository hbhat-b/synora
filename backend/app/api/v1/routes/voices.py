from __future__ import annotations

import uuid

from fastapi import APIRouter, File, Form, Request, UploadFile, status

from app.api.v1.dependencies.auth import DbSession, Deleter, Generator, Reader, Writer, client_ip
from app.schemas.jobs import JobRead
from app.schemas.voices import (
    FavoriteToggle,
    LibraryVoice,
    RevokeRequest,
    VoiceProfileAccepted,
    VoiceProfileRead,
)
from app.services.audit import record_audit
from app.services.jobs import service as jobs
from app.services.voices import service

router = APIRouter(prefix="/voices", tags=["voice-lab"])


@router.get("", response_model=list[LibraryVoice])
def list_library(principal: Reader, db: DbSession) -> list[LibraryVoice]:
    """Built-in synthetic voices of every TTS model, with the caller's favorites."""
    return service.library(db, principal)


@router.get("/cloning")
def cloning_status(_: Reader) -> dict[str, str | None]:
    return service.cloning_available()


@router.post("/favorites", status_code=status.HTTP_204_NO_CONTENT)
def favorite(payload: FavoriteToggle, principal: Reader, db: DbSession) -> None:
    service.set_favorite(db, principal, payload.provider_id, payload.voice_id, payload.favorite)
    db.commit()


@router.get("/profiles", response_model=list[VoiceProfileRead])
def list_profiles(principal: Reader, db: DbSession) -> list[VoiceProfileRead]:
    return [service.to_read(db, profile) for profile in service.list_profiles(db, principal)]


@router.post("", response_model=VoiceProfileAccepted, status_code=status.HTTP_202_ACCEPTED)
def create_profile(
    principal: Generator,
    db: DbSession,
    request: Request,
    reference: UploadFile = File(...),
    name: str = Form(..., min_length=1, max_length=120),
    language: str = Form(..., max_length=16),
    provider_id: str = Form(default="maya2-native", max_length=64),
    reference_transcript: str = Form(default="", max_length=2000),
    consent_confirmed: bool = Form(...),
    speaker_name: str = Form(..., max_length=120),
    consent_scope: str = Form(default="workspace", max_length=32),
    project_id: uuid.UUID | None = Form(default=None),
) -> VoiceProfileAccepted:
    profile, job = service.create_profile(
        db,
        principal,
        name=name,
        language=language,
        provider_id=provider_id,
        transcript=reference_transcript,
        filename=reference.filename or "reference.wav",
        source=reference.file,
        consent_confirmed=consent_confirmed,
        speaker_name=speaker_name,
        scope=consent_scope,
        project_id=project_id,
    )
    record_audit(
        db,
        "voice.consent.recorded",
        principal=principal,
        resource_type="voice_profile",
        resource_id=profile.id,
        ip_address=client_ip(request),
        details={"scope": consent_scope, "provider": provider_id},
    )
    jobs.dispatch(db, job)
    return VoiceProfileAccepted(
        profile=service.to_read(db, profile), job=JobRead.model_validate(job)
    )


@router.get("/profiles/{profile_id}", response_model=VoiceProfileRead)
def get_profile(profile_id: uuid.UUID, principal: Reader, db: DbSession) -> VoiceProfileRead:
    return service.to_read(db, service.get_profile(db, principal, profile_id))


@router.post("/profiles/{profile_id}/reference", response_model=VoiceProfileAccepted)
def new_version(
    profile_id: uuid.UUID,
    principal: Generator,
    db: DbSession,
    request: Request,
    reference: UploadFile = File(...),
    reference_transcript: str = Form(default=""),
    consent_confirmed: bool = Form(...),
    speaker_name: str = Form(..., max_length=120),
    consent_scope: str = Form(default="workspace", max_length=32),
) -> VoiceProfileAccepted:
    profile = service.get_profile(db, principal, profile_id)
    job = service.new_reference_version(
        db,
        principal,
        profile,
        filename=reference.filename or "reference.wav",
        source=reference.file,
        transcript=reference_transcript,
        consent_confirmed=consent_confirmed,
        speaker_name=speaker_name,
        scope=consent_scope,
    )
    record_audit(
        db,
        "voice.consent.recorded",
        principal=principal,
        resource_type="voice_profile",
        resource_id=profile.id,
        ip_address=client_ip(request),
        details={"version": profile.version},
    )
    jobs.dispatch(db, job)
    return VoiceProfileAccepted(
        profile=service.to_read(db, profile), job=JobRead.model_validate(job)
    )


@router.post("/profiles/{profile_id}/revoke", response_model=VoiceProfileRead)
def revoke_consent(
    profile_id: uuid.UUID,
    payload: RevokeRequest,
    principal: Writer,
    db: DbSession,
    request: Request,
) -> VoiceProfileRead:
    profile = service.get_profile(db, principal, profile_id)
    count = service.revoke(db, principal, profile, payload.delete_reference)
    record_audit(
        db,
        "voice.consent.revoked",
        principal=principal,
        resource_type="voice_profile",
        resource_id=profile.id,
        ip_address=client_ip(request),
        details={"records": count, "reference_deleted": payload.delete_reference},
    )
    db.commit()
    return service.to_read(db, profile)


@router.post("/profiles/{profile_id}/favorite", response_model=VoiceProfileRead)
def favorite_profile(profile_id: uuid.UUID, principal: Writer, db: DbSession) -> VoiceProfileRead:
    profile = service.get_profile(db, principal, profile_id)
    profile.is_favorite = not profile.is_favorite
    db.commit()
    return service.to_read(db, profile)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(
    profile_id: uuid.UUID, principal: Deleter, db: DbSession, request: Request
) -> None:
    profile = service.get_profile(db, principal, profile_id)
    service.delete_profile(db, principal, profile)
    record_audit(
        db,
        "voice.profile.deleted",
        principal=principal,
        resource_type="voice_profile",
        resource_id=profile.id,
        ip_address=client_ip(request),
    )
    db.commit()
