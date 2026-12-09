from __future__ import annotations

from enum import StrEnum


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobQueue(StrEnum):
    TTS = "tts"
    STT = "stt"
    ALIGNMENT = "alignment"
    AUDIO = "audio"
    VIDEO = "video"
    RENDER = "render"
    SEMANTIC = "semantic"
    MODEL = "model"


TERMINAL_STATES = frozenset({JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED})

ALLOWED_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.QUEUED: frozenset({JobStatus.RUNNING, JobStatus.CANCELLED, JobStatus.FAILED}),
    JobStatus.RUNNING: frozenset(
        {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.QUEUED}
    ),
    JobStatus.COMPLETED: frozenset(),
    JobStatus.FAILED: frozenset({JobStatus.QUEUED}),
    JobStatus.CANCELLED: frozenset(),
}


class InvalidTransitionError(ValueError):
    pass


def ensure_transition(current: str, target: JobStatus) -> JobStatus:
    source = JobStatus(current)
    if target not in ALLOWED_TRANSITIONS[source]:
        raise InvalidTransitionError(f"cannot move job from {source} to {target}")
    return target


def is_terminal(status: str) -> bool:
    return JobStatus(status) in TERMINAL_STATES
