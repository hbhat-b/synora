from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.db.models import Job
from app.workers.reporter import JobReporter

JobHandler = Callable[[JobReporter, Job], dict[str, Any]]

_HANDLERS: dict[str, JobHandler] = {}


def job_handler(kind: str) -> Callable[[JobHandler], JobHandler]:
    def register(function: JobHandler) -> JobHandler:
        if kind in _HANDLERS:
            raise RuntimeError(f"duplicate job handler for {kind}")
        _HANDLERS[kind] = function
        return function

    return register


def handler_for(kind: str) -> JobHandler:
    try:
        return _HANDLERS[kind]
    except KeyError as error:
        raise LookupError(f"no handler registered for job kind {kind!r}") from error


def registered_kinds() -> list[str]:
    return sorted(_HANDLERS)
