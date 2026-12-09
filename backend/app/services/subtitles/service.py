from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import NotFoundError, ValidationFailedError
from app.db.models import ScriptSegment, SpeechGeneration, SubtitleCue, SubtitleTrack
from app.media.subtitles.cues import Cue, CueRules, build_cues, validate_cues
from app.media.subtitles.formats import AssStyle
from app.schemas.subtitles import (
    CueIssueRead,
    CueRead,
    CueWrite,
    GenerateSubtitles,
    SubtitleStyle,
    SubtitleTrackRead,
)
from app.services.projects.service import ensure_project
from app.services.stt.service import get_transcription, snapshot

ALIGNMENT = {"bottom": 2, "middle": 5, "top": 8}


def get_track(db: Session, principal: Principal, track_id: uuid.UUID) -> SubtitleTrack:
    track = db.scalar(
        select(SubtitleTrack).where(
            SubtitleTrack.id == track_id, SubtitleTrack.workspace_id == principal.workspace_id
        )
    )
    if track is None:
        raise NotFoundError("Subtitle track not found")
    return track


def cues_of(db: Session, track_id: uuid.UUID) -> list[Cue]:
    rows = db.scalars(
        select(SubtitleCue).where(SubtitleCue.track_id == track_id).order_by(SubtitleCue.position)
    )
    return [Cue(row.start_seconds, row.end_seconds, row.text, list(row.words)) for row in rows]


def replace_cues(db: Session, track: SubtitleTrack, cues: list[Cue]) -> None:
    db.execute(delete(SubtitleCue).where(SubtitleCue.track_id == track.id))
    for position, cue in enumerate(sorted(cues, key=lambda item: item.start)):
        db.add(
            SubtitleCue(
                track_id=track.id,
                position=position,
                start_seconds=round(cue.start, 3),
                end_seconds=round(cue.end, 3),
                text=cue.text,
                words=cue.words,
            )
        )
    db.flush()


def to_read(db: Session, track: SubtitleTrack) -> SubtitleTrackRead:
    cues = cues_of(db, track.id)
    read = SubtitleTrackRead.model_validate(track)
    read.cues = [
        CueRead(position=i, start_seconds=c.start, end_seconds=c.end, text=c.text)
        for i, c in enumerate(cues)
    ]
    read.issues = [
        CueIssueRead(index=i.index, kind=i.kind, message=i.message) for i in validate_cues(cues)
    ]
    return read


def _rules(style: SubtitleStyle) -> CueRules:
    return CueRules(max_chars_per_line=style.max_chars_per_line, max_lines=style.max_lines)


def _generation_segments(
    db: Session, principal: Principal, generation_id: uuid.UUID
) -> tuple[list[dict[str, Any]], str]:
    generation = db.scalar(
        select(SpeechGeneration).where(
            SpeechGeneration.id == generation_id,
            SpeechGeneration.workspace_id == principal.workspace_id,
        )
    )
    if generation is None:
        raise NotFoundError("Speech generation not found")
    if generation.status != "completed":
        raise ValidationFailedError("Generation has not completed")
    rows = db.scalars(
        select(ScriptSegment)
        .where(ScriptSegment.generation_id == generation.id)
        .order_by(ScriptSegment.position)
    )
    segments = [
        {
            "start": row.start_seconds or 0.0,
            "end": (row.start_seconds or 0.0) + (row.duration_seconds or 0.0),
            "text": row.display_text,
        }
        for row in rows
    ]
    return segments, generation.language


def generate(db: Session, principal: Principal, payload: GenerateSubtitles) -> SubtitleTrack:
    """Captions use final narration timing; TTS captions keep the written display text."""
    ensure_project(db, principal, payload.project_id)
    if payload.source == "transcription":
        transcription = get_transcription(db, principal, payload.source_id)
        segments, language = snapshot(db, transcription), transcription.language or "und"
        project_id = payload.project_id or transcription.project_id
    else:
        segments, language = _generation_segments(db, principal, payload.source_id)
        project_id = payload.project_id
    cues = build_cues(segments, _rules(payload.style))
    if not cues:
        raise ValidationFailedError("The source has no timed text to caption")
    track = SubtitleTrack(
        workspace_id=principal.workspace_id,
        project_id=project_id,
        name=payload.name,
        language=language,
        source=payload.source,
        source_id=payload.source_id,
        style=payload.style.model_dump(),
    )
    db.add(track)
    db.flush()
    replace_cues(db, track, cues)
    return track


def import_track(
    db: Session, principal: Principal, name: str, cues: list[Cue], project_id: uuid.UUID | None
) -> SubtitleTrack:
    ensure_project(db, principal, project_id)
    track = SubtitleTrack(
        workspace_id=principal.workspace_id,
        project_id=project_id,
        name=name,
        source="import",
        style=SubtitleStyle().model_dump(),
    )
    db.add(track)
    db.flush()
    replace_cues(db, track, cues)
    return track


def write_cues(db: Session, track: SubtitleTrack, cues: list[CueWrite]) -> None:
    replace_cues(db, track, [Cue(c.start_seconds, c.end_seconds, c.text) for c in cues])


def search_replace(
    db: Session, track: SubtitleTrack, find: str, replace: str, case_sensitive: bool
) -> int:
    pattern = re.compile(re.escape(find), 0 if case_sensitive else re.IGNORECASE)
    total = 0
    for row in db.scalars(select(SubtitleCue).where(SubtitleCue.track_id == track.id)):
        updated, count = pattern.subn(replace, row.text)
        if count:
            row.text, total = updated, total + count
    return total


def ass_style(style: dict[str, Any], height: int) -> AssStyle:
    parsed = SubtitleStyle.model_validate(style or {})
    red, green, blue = parsed.color[1:3], parsed.color[3:5], parsed.color[5:7]
    alpha = format(round((1 - parsed.background_opacity) * 255), "02X")
    scale = height / 1080
    return AssStyle(
        font=parsed.font,
        size=max(12, int(parsed.size * scale)),
        primary_colour=f"&H00{blue}{green}{red}".upper(),
        back_colour=f"&H{alpha}000000",
        bold=parsed.bold,
        alignment=ALIGNMENT[parsed.position],
        margin_vertical=int(parsed.margin * scale),
        border_style=3 if parsed.background_opacity > 0 else 1,
    )
