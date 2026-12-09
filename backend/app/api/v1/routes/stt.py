from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy import select

from app.api.v1.dependencies.auth import DbSession, Generator, Reader, Writer
from app.db.models import Transcription, TranscriptVersion
from app.providers.stt.registry import list_stt_providers
from app.schemas.common import PageParams
from app.schemas.jobs import JobRead
from app.schemas.stt import (
    SearchReplace,
    SpeakerRename,
    STTModelRead,
    TranscribeRequest,
    TranscriptEdit,
    TranscriptionAccepted,
    TranscriptionRead,
    TranscriptSegmentRead,
    VersionRead,
    WordRead,
)
from app.services.jobs import service as jobs
from app.services.stt import service
from app.services.stt.exports import MEDIA_TYPES, export_transcript

router = APIRouter(prefix="/stt", tags=["speech-to-text"])


def to_read(db: DbSession, item: Transcription, include_segments: bool = True) -> TranscriptionRead:
    read = TranscriptionRead.model_validate(item)
    if include_segments:
        segments = service.segments_of(db, item.id)
        words = service.words_by_segment(db, [segment.id for segment in segments])
        read.segments = [
            TranscriptSegmentRead.model_validate(segment).model_copy(
                update={"words": [WordRead.model_validate(word) for word in words[segment.id]]}
            )
            for segment in segments
        ]
    return read


@router.get("/models", response_model=list[STTModelRead])
def stt_models(_: Reader) -> list[STTModelRead]:
    return [STTModelRead.model_validate(info.to_dict()) for info in list_stt_providers()]


@router.post(
    "/transcribe", response_model=TranscriptionAccepted, status_code=status.HTTP_202_ACCEPTED
)
def transcribe(
    payload: TranscribeRequest, principal: Generator, db: DbSession
) -> TranscriptionAccepted:
    transcription, job = service.start_transcription(db, principal, payload)
    jobs.dispatch(db, job)
    db.refresh(transcription)
    return TranscriptionAccepted(
        transcription=to_read(db, transcription, include_segments=False),
        job=JobRead.model_validate(job),
    )


@router.get("/transcriptions", response_model=list[TranscriptionRead])
def list_transcriptions(
    principal: Reader,
    db: DbSession,
    page: PageParams = Depends(),
    project_id: uuid.UUID | None = None,
    asset_id: uuid.UUID | None = None,
) -> list[TranscriptionRead]:
    query = select(Transcription).where(Transcription.workspace_id == principal.workspace_id)
    if project_id:
        query = query.where(Transcription.project_id == project_id)
    if asset_id:
        query = query.where(Transcription.asset_id == asset_id)
    rows = db.scalars(
        query.order_by(Transcription.created_at.desc()).limit(page.limit).offset(page.offset)
    )
    return [to_read(db, row, include_segments=False) for row in rows]


@router.get("/transcriptions/{transcription_id}", response_model=TranscriptionRead)
def get_transcription(
    transcription_id: uuid.UUID, principal: Reader, db: DbSession
) -> TranscriptionRead:
    return to_read(db, service.get_transcription(db, principal, transcription_id))


@router.patch("/transcriptions/{transcription_id}", response_model=TranscriptionRead)
def edit_transcription(
    transcription_id: uuid.UUID, payload: TranscriptEdit, principal: Writer, db: DbSession
) -> TranscriptionRead:
    item = service.get_transcription(db, principal, transcription_id)
    service.apply_edits(db, principal, item, payload)
    db.commit()
    return to_read(db, item)


@router.post("/transcriptions/{transcription_id}/replace", response_model=TranscriptionRead)
def replace_text(
    transcription_id: uuid.UUID, payload: SearchReplace, principal: Writer, db: DbSession
) -> TranscriptionRead:
    item = service.get_transcription(db, principal, transcription_id)
    service.search_replace(db, principal, item, payload)
    db.commit()
    return to_read(db, item)


@router.post("/transcriptions/{transcription_id}/speakers", response_model=TranscriptionRead)
def rename_speaker(
    transcription_id: uuid.UUID, payload: SpeakerRename, principal: Writer, db: DbSession
) -> TranscriptionRead:
    item = service.get_transcription(db, principal, transcription_id)
    item.speakers = {**item.speakers, payload.speaker: payload.name}
    db.commit()
    return to_read(db, item)


@router.get("/transcriptions/{transcription_id}/versions", response_model=list[VersionRead])
def list_versions(
    transcription_id: uuid.UUID, principal: Reader, db: DbSession
) -> list[VersionRead]:
    item = service.get_transcription(db, principal, transcription_id)
    rows = db.scalars(
        select(TranscriptVersion)
        .where(TranscriptVersion.transcription_id == item.id)
        .order_by(TranscriptVersion.version.desc())
    )
    return [VersionRead.model_validate(row) for row in rows]


@router.post(
    "/transcriptions/{transcription_id}/versions/{version}/restore",
    response_model=TranscriptionRead,
)
def restore(
    transcription_id: uuid.UUID, version: int, principal: Writer, db: DbSession
) -> TranscriptionRead:
    item = service.get_transcription(db, principal, transcription_id)
    service.restore_version(db, principal, item, version)
    db.commit()
    return to_read(db, item)


@router.get("/transcriptions/{transcription_id}/export")
def export(
    transcription_id: uuid.UUID,
    principal: Reader,
    db: DbSession,
    format: Literal["txt", "json", "csv", "srt", "vtt"] = Query(default="srt"),
) -> Response:
    item = service.get_transcription(db, principal, transcription_id)
    meta = {
        "language": item.language,
        "model": item.provider_id,
        "timestamp_precision": item.timestamp_precision,
    }
    body = export_transcript(service.snapshot(db, item), format, meta, item.speakers)
    filename = f"synora-transcript-{str(item.id)[:8]}.{format}"
    return Response(
        body,
        media_type=MEDIA_TYPES[format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
