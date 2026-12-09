from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Job
from app.services.jobs import events
from app.services.jobs.service import add_event
from app.services.jobs.states import JobStatus, ensure_transition

logger = logging.getLogger("synora.jobs")


class JobCancelledError(Exception):
    pass


class JobReporter:
    """Persists measurable progress for a running job and observes cancellation requests."""

    def __init__(self, db: Session, job: Job, min_interval: float = 0.5) -> None:
        self.db = db
        self.job = job
        self.min_interval = min_interval
        self._last_flush = 0.0
        self._stage_span: tuple[float, float] = (0.0, 1.0)

    @property
    def job_id(self) -> uuid.UUID:
        return self.job.id

    @property
    def workspace_id(self) -> uuid.UUID:
        return self.job.workspace_id

    def start(self) -> None:
        ensure_transition(self.job.status, JobStatus.RUNNING)
        self.job.status = JobStatus.RUNNING
        self.job.started_at = datetime.now(UTC)
        self.job.attempts += 1
        self.job.stage = "starting"
        self._commit("started", force=True)

    def stage(self, name: str, start: float, end: float) -> None:
        """Enter a named stage that owns the [start, end] slice of overall progress."""
        self.raise_if_cancelled()
        self._stage_span = (start, end)
        self.job.stage = name
        self.job.progress = max(self.job.progress, start)
        self._commit(name, force=True)

    def advance(self, fraction: float) -> None:
        start, end = self._stage_span
        value = start + (end - start) * min(max(fraction, 0.0), 1.0)
        self.job.progress = max(self.job.progress, round(value, 4))
        self._commit("", force=False)

    def progress_callback(self) -> Callable[[float], None]:
        return self.advance

    def cancelled(self) -> bool:
        if events.cancel_signalled(self.job.id):
            return True
        self.db.refresh(self.job, attribute_names=["cancel_requested"])
        return self.job.cancel_requested

    def raise_if_cancelled(self) -> None:
        if self.cancelled():
            raise JobCancelledError()

    def complete(self, result: dict[str, Any]) -> None:
        self.job.status = ensure_transition(self.job.status, JobStatus.COMPLETED)
        self.job.progress = 1.0
        self.job.stage = "completed"
        self.job.result = result
        self.job.finished_at = datetime.now(UTC)
        self._commit("completed", force=True)

    def fail(self, message: str) -> None:
        self.db.rollback()
        self.job.status = ensure_transition(self.job.status, JobStatus.FAILED)
        self.job.stage = "failed"
        self.job.error = message[:4000]
        self.job.finished_at = datetime.now(UTC)
        self._commit(message, force=True)

    def mark_cancelled(self) -> None:
        self.db.rollback()
        self.job.status = ensure_transition(self.job.status, JobStatus.CANCELLED)
        self.job.stage = "cancelled"
        self.job.finished_at = datetime.now(UTC)
        self._commit("cancelled", force=True)

    def _commit(self, message: str, force: bool) -> None:
        now = time.monotonic()
        if not force and now - self._last_flush < self.min_interval:
            return
        self._last_flush = now
        if force:
            add_event(self.db, self.job, message)
        self.db.commit()
        events.publish(self.job)
