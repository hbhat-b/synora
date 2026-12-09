from __future__ import annotations

import json
import uuid
from collections.abc import Iterator

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.api.v1.dependencies.auth import DbSession, Generator, Reader, client_ip
from app.schemas.common import Page, PageParams
from app.schemas.jobs import JobEventRead, JobRead
from app.services.audit import record_audit
from app.services.jobs import events, service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=Page[JobRead])
def list_jobs(
    principal: Reader,
    db: DbSession,
    page: PageParams = Depends(),
    status: str | None = Query(default=None, max_length=16),
    kind: str | None = Query(default=None, max_length=64),
    project_id: uuid.UUID | None = None,
) -> Page[JobRead]:
    rows, total = service.list_jobs(
        db,
        principal,
        status=status,
        kind=kind,
        project_id=project_id,
        limit=page.limit,
        offset=page.offset,
    )
    items = [JobRead.model_validate(row) for row in rows]
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/stream")
def stream_workspace_jobs(principal: Reader, request: Request) -> StreamingResponse:
    """Server-Sent Events feed of job updates for the caller's workspace."""

    def generate() -> Iterator[str]:
        yield "retry: 3000\n\n"
        for payload in events.subscribe(principal.workspace_id):
            if payload is None:
                yield ": keep-alive\n\n"
                continue
            yield f"event: job\ndata: {json.dumps(payload)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{job_id}", response_model=JobRead)
def get_job(job_id: uuid.UUID, principal: Reader, db: DbSession) -> JobRead:
    return JobRead.model_validate(service.get_job(db, principal, job_id))


@router.get("/{job_id}/events", response_model=list[JobEventRead])
def get_job_events(job_id: uuid.UUID, principal: Reader, db: DbSession) -> list[JobEventRead]:
    job = service.get_job(db, principal, job_id)
    return [JobEventRead.model_validate(event) for event in service.job_events(db, job)]


@router.post("/{job_id}/cancel", response_model=JobRead)
def cancel_job(job_id: uuid.UUID, principal: Generator, db: DbSession, request: Request) -> JobRead:
    job = service.request_cancel(db, principal, job_id)
    record_audit(
        db,
        "job.cancel",
        principal=principal,
        resource_type="job",
        resource_id=job.id,
        ip_address=client_ip(request),
    )
    db.commit()
    return JobRead.model_validate(job)
