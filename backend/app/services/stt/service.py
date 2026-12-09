from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import NotFoundError, UnavailableError, ValidationFailedError
from app.db.models import (
    Job,
    Transcription,
    TranscriptSegment,
    TranscriptVersion,
    WordTimestamp,
)
from app.providers.stt.registry import get_stt_provider
from app.schemas.stt import SearchReplace, TranscribeRequest, TranscriptEdit
from app.services.assets.service import get_asset
from app.services.jobs import service as jobs
from app.services.jobs.states import JobQueue
from app.services.projects.service import ensure_project


def get_transcription(
    db: Session, principal: Principal, transcription_id: uuid.UUID
) -> Transcription:
    item = db.scalar(
        select(Transcription).where(
            Transcription.id == transcription_id,
            Transcription.workspace_id == principal.workspace_id,
        )
    )
    if item is None:
        raise NotFoundError("Transcription not found")
    return item


def segments_of(db: Session, transcription_id: uuid.UUID) -> list[TranscriptSegment]:
    return list(
        db.scalars(
            select(TranscriptSegment)
            .where(TranscriptSegment.transcription_id == transcription_id)
            .order_by(TranscriptSegment.position)
        )
    )


def words_by_segment(
    db: Session, segment_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[WordTimestamp]]:
    grouped: dict[uuid.UUID, list[WordTimestamp]] = {segment_id: [] for segment_id in segment_ids}
    if not segment_ids:
        return grouped
    rows = db.scalars(
        select(WordTimestamp)
        .where(WordTimestamp.segment_id.in_(segment_ids))
        .order_by(WordTimestamp.segment_id, WordTimestamp.position)
    )
    for word in rows:
        grouped[word.segment_id].append(word)
    return grouped


def start_transcription(
    db: Session, principal: Principal, payload: TranscribeRequest
) -> tuple[Transcription, Job]:
    ensure_project(db, principal, payload.project_id)
    asset = get_asset(db, principal.workspace_id, payload.asset_id)
    if asset.kind not in ("audio", "video"):
        raise ValidationFailedError("Only audio or video assets can be transcribed")
    if not asset.media_info.get("has_audio"):
        raise ValidationFailedError("This media has no audio track")
    info = get_stt_provider(payload.model_id).info()
    if not info.available:
        raise UnavailableError(f"{info.name} is unavailable: {info.unavailable_reason}")
    transcription = Transcription(
        workspace_id=principal.workspace_id,
        project_id=payload.project_id or asset.project_id,
        asset_id=asset.id,
        created_by_id=principal.user_id,
        provider_id=info.id,
        model_version=info.model_version,
        requested_language=payload.language,
        speakers={},
    )
    db.add(transcription)
    db.flush()
    job = jobs.create_job(
        db,
        principal,
        kind="stt.transcribe",
        queue=JobQueue.STT,
        parameters={"transcription_id": str(transcription.id), **payload.model_dump(mode="json")},
        project_id=transcription.project_id,
    )
    return transcription, job


def snapshot(db: Session, transcription: Transcription) -> list[dict[str, Any]]:
    segments = segments_of(db, transcription.id)
    words = words_by_segment(db, [segment.id for segment in segments])
    return [
        {
            "start": segment.start_seconds,
            "end": segment.end_seconds,
            "text": segment.text,
            "speaker": segment.speaker,
            "words": [
                {
                    "word": w.word,
                    "start": w.start_seconds,
                    "end": w.end_seconds,
                    "probability": w.probability,
                    "aligned": w.aligned,
                }
                for w in words[segment.id]
            ],
        }
        for segment in segments
    ]


def record_version(
    db: Session, transcription: Transcription, author: uuid.UUID | None, note: str
) -> None:
    latest = db.scalar(
        select(func.max(TranscriptVersion.version)).where(
            TranscriptVersion.transcription_id == transcription.id
        )
    )
    version = int(latest or 0) + 1
    db.add(
        TranscriptVersion(
            transcription_id=transcription.id,
            version=version,
            author_id=author,
            note=note,
            snapshot=snapshot(db, transcription),
        )
    )
    transcription.current_version = version


def _retime_words(db: Session, segment: TranscriptSegment, new_text: str) -> None:
    """Keep word timings when the edit preserves word count; otherwise drop them honestly."""
    words = list(
        db.scalars(
            select(WordTimestamp)
            .where(WordTimestamp.segment_id == segment.id)
            .order_by(WordTimestamp.position)
        )
    )
    tokens = new_text.split()
    if len(tokens) == len(words):
        for word, token in zip(words, tokens, strict=True):
            word.word = token
        return
    for word in words:
        db.delete(word)


def apply_edits(
    db: Session, principal: Principal, transcription: Transcription, payload: TranscriptEdit
) -> None:
    segments = {segment.id: segment for segment in segments_of(db, transcription.id)}
    for edit in payload.edits:
        segment = segments.get(edit.segment_id)
        if segment is None:
            raise ValidationFailedError("Segment does not belong to this transcription")
        if edit.text is not None and edit.text.strip() != segment.text:
            _retime_words(db, segment, edit.text.strip())
            segment.text = edit.text.strip()
        if edit.speaker is not None:
            segment.speaker = edit.speaker or None
    db.flush()
    record_version(db, transcription, principal.user_id, payload.note or "Edited transcript")


def search_replace(
    db: Session, principal: Principal, transcription: Transcription, payload: SearchReplace
) -> int:
    flags = 0 if payload.case_sensitive else re.IGNORECASE
    escaped = re.escape(payload.find)
    pattern = re.compile(rf"(?<!\w){escaped}(?!\w)" if payload.whole_word else escaped, flags)
    changed = 0
    for segment in segments_of(db, transcription.id):
        updated, count = pattern.subn(payload.replace, segment.text)
        if count:
            _retime_words(db, segment, updated)
            segment.text = updated
            changed += count
    if changed:
        db.flush()
        record_version(db, transcription, principal.user_id, f"Replaced '{payload.find}'")
    return changed


def restore_version(
    db: Session, principal: Principal, transcription: Transcription, version: int
) -> None:
    target = db.scalar(
        select(TranscriptVersion).where(
            TranscriptVersion.transcription_id == transcription.id,
            TranscriptVersion.version == version,
        )
    )
    if target is None:
        raise NotFoundError("Version not found")
    for segment in segments_of(db, transcription.id):
        db.delete(segment)
    db.flush()
    persist_segments(db, transcription, target.snapshot)
    record_version(db, transcription, principal.user_id, f"Restored version {version}")


def persist_segments(
    db: Session, transcription: Transcription, items: list[dict[str, Any]]
) -> None:
    for position, item in enumerate(items):
        segment = TranscriptSegment(
            transcription_id=transcription.id,
            position=position,
            start_seconds=float(item["start"]),
            end_seconds=float(item["end"]),
            text=str(item["text"]),
            speaker=item.get("speaker"),
            average_log_probability=item.get("average_log_probability"),
            no_speech_probability=item.get("no_speech_probability"),
        )
        db.add(segment)
        db.flush()
        for index, word in enumerate(item.get("words") or []):
            db.add(
                WordTimestamp(
                    segment_id=segment.id,
                    position=index,
                    word=str(word["word"]),
                    start_seconds=float(word["start"]),
                    end_seconds=float(word["end"]),
                    probability=word.get("probability"),
                    aligned=bool(word.get("aligned", False)),
                )
            )
