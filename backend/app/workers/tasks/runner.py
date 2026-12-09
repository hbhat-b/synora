from __future__ import annotations

import logging
import shutil
import uuid

from celery.signals import worker_process_init

from app.core.config.settings import get_settings
from app.core.logging.setup import configure_logging
from app.db.models import Job
from app.db.session import get_session_factory
from app.media.ffmpeg.runner import MediaProcessingError
from app.services.jobs.states import JobStatus
from app.workers import handlers  # noqa: F401
from app.workers.celery_app import celery_app
from app.workers.registry import handler_for
from app.workers.reporter import JobCancelledError, JobReporter

logger = logging.getLogger("synora.worker")


@worker_process_init.connect
def _configure_worker(**_: object) -> None:
    configure_logging(get_settings().log_level)


class RetryableJobError(Exception):
    """Raised by handlers for transient failures (for example an unreachable runtime)."""


def _temporary_dir(job_id: uuid.UUID) -> str:
    return str(get_settings().storage_root / "temporary" / "jobs" / str(job_id))


@celery_app.task(name="synora.run_job", bind=True, max_retries=2, acks_late=True)
def run_job(self: object, job_id: str) -> None:
    session = get_session_factory()()
    try:
        job = session.get(Job, uuid.UUID(job_id))
        if job is None or job.status != JobStatus.QUEUED:
            return
        reporter = JobReporter(session, job)
        if reporter.cancelled():
            reporter.job.status = JobStatus.RUNNING
            reporter.mark_cancelled()
            return
        reporter.start()
        try:
            result = handler_for(job.kind)(reporter, job)
            reporter.raise_if_cancelled()
            reporter.complete(result)
        except JobCancelledError:
            reporter.mark_cancelled()
        except RetryableJobError as error:
            if job.attempts <= 2:
                session.rollback()
                job.status = JobStatus.QUEUED
                job.stage = "retrying"
                session.commit()
                raise self.retry(countdown=15 * job.attempts) from error  # type: ignore[attr-defined]
            reporter.fail(str(error))
        except MediaProcessingError as error:
            detail = f"{error}: {error.stderr_tail[-600:]}" if error.stderr_tail else str(error)
            reporter.fail(detail)
        except Exception as error:
            logger.exception("job failed", extra={"job_id": job_id, "kind": job.kind})
            reporter.fail(f"{type(error).__name__}: {error}")
    finally:
        shutil.rmtree(_temporary_dir(uuid.UUID(job_id)), ignore_errors=True)
        session.close()
