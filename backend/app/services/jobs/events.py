from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Iterator
from typing import Any

import redis

from app.core.security.rate_limit import get_redis
from app.db.models import Job

logger = logging.getLogger("synora.jobs.events")


def channel_for(workspace_id: uuid.UUID) -> str:
    return f"synora:jobs:{workspace_id}"


def cancel_key(job_id: uuid.UUID) -> str:
    return f"synora:jobs:cancel:{job_id}"


def job_payload(job: Job) -> dict[str, Any]:
    return {
        "id": str(job.id),
        "kind": job.kind,
        "status": job.status,
        "stage": job.stage,
        "progress": round(job.progress, 4),
        "error": job.error,
        "result": job.result,
        "project_id": str(job.project_id) if job.project_id else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
    }


def publish(job: Job) -> None:
    try:
        get_redis().publish(
            channel_for(job.workspace_id), json.dumps(job_payload(job), default=str)
        )
    except redis.RedisError:
        logger.warning("could not publish job event", extra={"job_id": str(job.id)})


def request_cancel_signal(job_id: uuid.UUID) -> None:
    try:
        get_redis().set(cancel_key(job_id), "1", ex=86400)
    except redis.RedisError:
        logger.warning("could not set cancel flag", extra={"job_id": str(job_id)})


def cancel_signalled(job_id: uuid.UUID) -> bool:
    try:
        return bool(get_redis().exists(cancel_key(job_id)))
    except redis.RedisError:
        return False


def subscribe(workspace_id: uuid.UUID, timeout: float = 15.0) -> Iterator[dict[str, Any] | None]:
    """Yield job events for a workspace; yields None on idle timeouts for keep-alives."""
    pubsub = get_redis().pubsub(ignore_subscribe_messages=True)
    pubsub.subscribe(channel_for(workspace_id))
    try:
        while True:
            message = pubsub.get_message(timeout=timeout)
            if message is None:
                yield None
                continue
            try:
                yield json.loads(message["data"])
            except (TypeError, json.JSONDecodeError):
                continue
    finally:
        pubsub.close()
