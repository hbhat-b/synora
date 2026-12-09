from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, File, Form, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select

from app.api.v1.dependencies.auth import DbSession, Deleter, Generator, Reader, Writer
from app.core.errors import ValidationFailedError
from app.db.models import SubtitleTrack
from app.media.subtitles.formats import SubtitleParseError, parse_subtitles, to_ass, to_srt, to_vtt
from app.schemas.jobs import JobRead
from app.schemas.subtitles import (
    GenerateSubtitles,
    RemoveStreamsRequest,
    SearchReplaceCues,
    SubtitleTrackRead,
    SubtitleTrackUpdate,
)
from app.services.assets.service import get_asset
from app.services.jobs import service as jobs
from app.services.jobs.states import JobQueue
from app.services.subtitles import service

router = APIRouter(prefix="/subtitles", tags=["subtitles"])
MAX_SUBTITLE_BYTES = 2 * 1024 * 1024


@router.get("/tracks", response_model=list[SubtitleTrackRead])
def list_tracks(
    principal: Reader, db: DbSession, project_id: uuid.UUID | None = None
) -> list[SubtitleTrackRead]:
    query = select(SubtitleTrack).where(SubtitleTrack.workspace_id == principal.workspace_id)
    if project_id:
        query = query.where(SubtitleTrack.project_id == project_id)
    rows = db.scalars(query.order_by(SubtitleTrack.updated_at.desc()))
    return [SubtitleTrackRead.model_validate(row) for row in rows]


@router.post("/generate", response_model=SubtitleTrackRead, status_code=status.HTTP_201_CREATED)
def generate(payload: GenerateSubtitles, principal: Writer, db: DbSession) -> SubtitleTrackRead:
    track = service.generate(db, principal, payload)
    db.commit()
    return service.to_read(db, track)


@router.post("/import", response_model=SubtitleTrackRead, status_code=status.HTTP_201_CREATED)
def import_file(
    principal: Writer,
    db: DbSession,
    file: UploadFile = File(...),
    project_id: uuid.UUID | None = Form(default=None),
) -> SubtitleTrackRead:
    name = file.filename or "subtitles.srt"
    if not name.lower().endswith((".srt", ".vtt")):
        raise ValidationFailedError("Import accepts .srt or .vtt files")
    raw = file.file.read(MAX_SUBTITLE_BYTES + 1)
    if len(raw) > MAX_SUBTITLE_BYTES:
        raise ValidationFailedError("Subtitle file exceeds 2 MB")
    try:
        cues = parse_subtitles(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, SubtitleParseError) as error:
        raise ValidationFailedError(f"Could not read subtitles: {error}") from error
    track = service.import_track(db, principal, name.rsplit(".", 1)[0][:200], cues, project_id)
    db.commit()
    return service.to_read(db, track)


@router.get("/tracks/{track_id}", response_model=SubtitleTrackRead)
def get_track(track_id: uuid.UUID, principal: Reader, db: DbSession) -> SubtitleTrackRead:
    return service.to_read(db, service.get_track(db, principal, track_id))


@router.patch("/tracks/{track_id}", response_model=SubtitleTrackRead)
def update_track(
    track_id: uuid.UUID, payload: SubtitleTrackUpdate, principal: Writer, db: DbSession
) -> SubtitleTrackRead:
    track = service.get_track(db, principal, track_id)
    if payload.name is not None:
        track.name = payload.name
    if payload.style is not None:
        track.style = payload.style.model_dump()
    if payload.cues is not None:
        service.write_cues(db, track, payload.cues)
    db.commit()
    return service.to_read(db, track)


@router.post("/tracks/{track_id}/replace", response_model=SubtitleTrackRead)
def replace_text(
    track_id: uuid.UUID, payload: SearchReplaceCues, principal: Writer, db: DbSession
) -> SubtitleTrackRead:
    track = service.get_track(db, principal, track_id)
    service.search_replace(db, track, payload.find, payload.replace, payload.case_sensitive)
    db.commit()
    return service.to_read(db, track)


@router.delete("/tracks/{track_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_track(track_id: uuid.UUID, principal: Deleter, db: DbSession) -> None:
    db.delete(service.get_track(db, principal, track_id))
    db.commit()


@router.get("/tracks/{track_id}/export")
def export(
    track_id: uuid.UUID,
    principal: Reader,
    db: DbSession,
    format: Literal["srt", "vtt", "ass"] = Query(default="srt"),
    width: int = Query(default=1920, ge=16, le=7680),
    height: int = Query(default=1080, ge=16, le=4320),
) -> Response:
    track = service.get_track(db, principal, track_id)
    cues = service.cues_of(db, track.id)
    if format == "srt":
        body, media = to_srt(cues), "application/x-subrip"
    elif format == "vtt":
        body, media = to_vtt(cues), "text/vtt"
    else:
        body, media = (
            to_ass(cues, width, height, service.ass_style(track.style, height)),
            "text/x-ssa",
        )
    return Response(
        body,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="synora-captions.{format}"'},
    )


@router.post("/remove", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
def remove_streams(payload: RemoveStreamsRequest, principal: Generator, db: DbSession) -> JobRead:
    asset = get_asset(db, principal.workspace_id, payload.asset_id)
    if asset.kind != "video":
        raise ValidationFailedError("Choose a video asset")
    if not any(s.get("codec_type") == "subtitle" for s in asset.media_info.get("streams", [])):
        raise ValidationFailedError("This video has no separate subtitle streams")
    job = jobs.create_job(
        db,
        principal,
        kind="subtitles.remove_streams",
        queue=JobQueue.VIDEO,
        parameters={"asset_id": str(asset.id)},
        project_id=asset.project_id,
    )
    jobs.dispatch(db, job)
    return JobRead.model_validate(job)
