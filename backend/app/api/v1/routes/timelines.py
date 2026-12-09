from __future__ import annotations

import uuid

from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.v1.dependencies.auth import DbSession, Generator, Reader, Writer
from app.core.errors import ValidationFailedError
from app.db.models import Timeline, TimelineVersion
from app.schemas.jobs import JobRead
from app.schemas.timeline import (
    TimelineCreate,
    TimelineRead,
    TimelineSave,
    TimelineVersionRead,
    VideoRenderRequest,
)
from app.services.jobs import service as jobs
from app.services.jobs.states import JobQueue
from app.services.timeline import service

router = APIRouter(tags=["video"])


@router.get("/timelines", response_model=list[TimelineRead])
def list_timelines(
    principal: Reader, db: DbSession, project_id: uuid.UUID | None = None
) -> list[TimelineRead]:
    query = select(Timeline).where(Timeline.workspace_id == principal.workspace_id)
    if project_id:
        query = query.where(Timeline.project_id == project_id)
    return [
        TimelineRead.model_validate(row)
        for row in db.scalars(query.order_by(Timeline.updated_at.desc()))
    ]


@router.post("/timelines", response_model=TimelineRead, status_code=status.HTTP_201_CREATED)
def create_timeline(payload: TimelineCreate, principal: Writer, db: DbSession) -> TimelineRead:
    timeline = service.create_timeline(db, principal, payload)
    db.commit()
    return TimelineRead.model_validate(timeline)


@router.get("/timelines/{timeline_id}", response_model=TimelineRead)
def get_timeline(timeline_id: uuid.UUID, principal: Reader, db: DbSession) -> TimelineRead:
    return TimelineRead.model_validate(service.get_timeline(db, principal, timeline_id))


@router.put("/timelines/{timeline_id}", response_model=TimelineRead)
def save_timeline(
    timeline_id: uuid.UUID, payload: TimelineSave, principal: Writer, db: DbSession
) -> TimelineRead:
    timeline = service.save_timeline(
        db, principal, service.get_timeline(db, principal, timeline_id), payload
    )
    db.commit()
    return TimelineRead.model_validate(timeline)


@router.get("/timelines/{timeline_id}/versions", response_model=list[TimelineVersionRead])
def versions(timeline_id: uuid.UUID, principal: Reader, db: DbSession) -> list[TimelineVersionRead]:
    timeline = service.get_timeline(db, principal, timeline_id)
    rows = db.scalars(
        select(TimelineVersion)
        .where(TimelineVersion.timeline_id == timeline.id)
        .order_by(TimelineVersion.version.desc())
    )
    return [TimelineVersionRead.model_validate(row) for row in rows]


@router.post("/timelines/{timeline_id}/versions/{version}/restore", response_model=TimelineRead)
def restore(timeline_id: uuid.UUID, version: int, principal: Writer, db: DbSession) -> TimelineRead:
    timeline = service.restore_version(
        db, principal, service.get_timeline(db, principal, timeline_id), version
    )
    db.commit()
    return TimelineRead.model_validate(timeline)


def _queue(
    payload: VideoRenderRequest, principal: Generator, db: DbSession, preview: bool
) -> JobRead:
    timeline = service.get_timeline(db, principal, payload.timeline_id)
    if payload.preset == "custom" and not (payload.width and payload.height):
        raise ValidationFailedError("Custom renders need a width and height")
    job = jobs.create_job(
        db,
        principal,
        kind="video.render",
        queue=JobQueue.RENDER,
        parameters={**payload.model_dump(mode="json"), "preview": preview},
        project_id=timeline.project_id,
        priority=8 if preview else 5,
    )
    jobs.dispatch(db, job)
    return JobRead.model_validate(job)


@router.post("/video/render", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
def render(payload: VideoRenderRequest, principal: Generator, db: DbSession) -> JobRead:
    return _queue(payload, principal, db, preview=False)


@router.post("/video/preview", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
def preview(payload: VideoRenderRequest, principal: Generator, db: DbSession) -> JobRead:
    return _queue(payload, principal, db, preview=True)
