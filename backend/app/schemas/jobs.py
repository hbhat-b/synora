from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from app.schemas.common import ApiModel


class JobRead(ApiModel):
    id: uuid.UUID
    project_id: uuid.UUID | None
    kind: str
    queue: str
    status: str
    stage: str
    progress: float
    parameters: dict[str, Any]
    result: dict[str, Any]
    error: str | None
    cancel_requested: bool
    attempts: int
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class JobEventRead(ApiModel):
    id: uuid.UUID
    created_at: datetime
    status: str
    stage: str
    progress: float
    message: str


class JobAccepted(ApiModel):
    job: JobRead
