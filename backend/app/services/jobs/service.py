from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.config.settings import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.db.models import Job, JobEvent
from app.services.jobs import events
from app.services.jobs.states import JobQueue, JobStatus, ensure_transition, is_terminal


def get_job(db: Session, principal: Principal, job_id: uuid.UUID) -> Job:
    job = db.scalar(select(Job).where(Job.id == job_id, Job.workspace_id == principal.workspace_id))
    if job is None:
        raise NotFoundError("Job not found")
    return job


def list_jobs(
    db: Session,
    principal: Principal,
    *,
    status: str | None,
    kind: str | None,
    project_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> tuple[list[Job], int]:
    query = select(Job).where(Job.workspace_id == principal.workspace_id)
    if status:
        query = query.where(Job.status == status)
    if kind:
        query = query.where(Job.kind == kind)
    if project_id:
        query = query.where(Job.project_id == project_id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(Job.created_at.desc()).limit(limit).offset(offset)).all()
    return list(rows), total


def add_event(db: Session, job: Job, message: str = "") -> None:
    db.add(
        JobEvent(
            job_id=job.id,
            status=job.status,
            stage=job.stage,
            progress=job.progress,
            message=message[:2000],
        )
    )


def create_job(
    db: Session,
    principal: Principal,
    *,
    kind: str,
    queue: JobQueue,
    parameters: dict[str, Any],
    project_id: uuid.UUID | None = None,
    idempotency_key: str | None = None,
    priority: int = 5,
) -> Job:
    if idempotency_key:
        existing = db.scalar(
            select(Job).where(
                Job.workspace_id == principal.workspace_id,
                Job.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            if existing.kind != kind:
                raise ConflictError("Idempotency key already used for a different operation")
            return existing
    job = Job(
        workspace_id=principal.workspace_id,
        project_id=project_id,
        created_by_id=principal.user_id,
        kind=kind,
        queue=queue.value,
        priority=priority,
        parameters=parameters,
        idempotency_key=idempotency_key,
    )
    db.add(job)
    db.flush()
    add_event(db, job, "queued")
    return job


def dispatch(db: Session, job: Job) -> Job:
    """Commit the job and hand it to its worker queue."""
    from app.workers.celery_app import celery_app

    db.commit()
    if job.task_id:
        return job
    if get_settings().celery_task_always_eager:
        from app.workers.tasks.runner import run_job

        run_job.apply(args=[str(job.id)])
        db.refresh(job)
        return job
    result = celery_app.send_task(
        "synora.run_job", args=[str(job.id)], queue=job.queue, priority=job.priority
    )
    job.task_id = result.id
    db.commit()
    return job


def request_cancel(db: Session, principal: Principal, job_id: uuid.UUID) -> Job:
    from app.workers.celery_app import celery_app

    job = get_job(db, principal, job_id)
    if is_terminal(job.status):
        raise ConflictError(f"Job is already {job.status}")
    job.cancel_requested = True
    events.request_cancel_signal(job.id)
    if job.status == JobStatus.QUEUED:
        ensure_transition(job.status, JobStatus.CANCELLED)
        job.status = JobStatus.CANCELLED
        job.stage = "cancelled"
        job.finished_at = datetime.now(UTC)
        if job.task_id:
            celery_app.control.revoke(job.task_id)
        add_event(db, job, "cancelled before start")
    else:
        add_event(db, job, "cancellation requested")
    db.commit()
    events.publish(job)
    return job


def job_events(db: Session, job: Job) -> list[JobEvent]:
    return list(
        db.scalars(select(JobEvent).where(JobEvent.job_id == job.id).order_by(JobEvent.created_at))
    )
