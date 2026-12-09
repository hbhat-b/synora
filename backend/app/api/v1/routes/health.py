from __future__ import annotations

import shutil

from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.api.v1.dependencies.auth import AppSettings, DbSession
from app.core.security.rate_limit import get_redis
from app.schemas.common import ApiModel

router = APIRouter(tags=["health"])


class ComponentStatus(ApiModel):
    name: str
    healthy: bool
    detail: str = ""


class ReadinessReport(ApiModel):
    ready: bool
    components: list[ComponentStatus]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "synora-backend"}


@router.get("/ready", response_model=ReadinessReport)
def ready(db: DbSession, settings: AppSettings, response: Response) -> ReadinessReport:
    components: list[ComponentStatus] = []
    try:
        db.execute(text("SELECT 1"))
        components.append(ComponentStatus(name="postgres", healthy=True))
    except Exception as error:
        components.append(
            ComponentStatus(name="postgres", healthy=False, detail=type(error).__name__)
        )
    try:
        get_redis().ping()
        components.append(ComponentStatus(name="redis", healthy=True))
    except Exception as error:
        components.append(ComponentStatus(name="redis", healthy=False, detail=type(error).__name__))
    for binary in (settings.ffmpeg_binary, settings.ffprobe_binary):
        found = shutil.which(binary) is not None
        components.append(
            ComponentStatus(name=binary, healthy=found, detail="" if found else "not on PATH")
        )
    root = settings.storage_root
    writable = root.exists() and root.is_dir()
    components.append(
        ComponentStatus(name="storage", healthy=writable, detail="" if writable else "missing root")
    )
    is_ready = all(component.healthy for component in components)
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessReport(ready=is_ready, components=components)
