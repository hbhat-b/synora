from __future__ import annotations

from fastapi import APIRouter, status

from app.api.v1.dependencies.auth import DbSession, Generator, Reader
from app.core.errors import ValidationFailedError
from app.schemas.audio import AnalyzeRequest, PresetRead, RenderAccepted, RenderRequest
from app.schemas.jobs import JobRead
from app.services.assets.service import get_asset
from app.services.audio.presets import PRESETS, PRESETS_BY_ID, preset_operations
from app.services.jobs import service as jobs
from app.services.jobs.states import JobQueue
from app.services.projects.service import ensure_project

router = APIRouter(prefix="/audio", tags=["audio"])


@router.get("/presets", response_model=list[PresetRead])
def presets(_: Reader) -> list[PresetRead]:
    return [
        PresetRead(
            id=item.id,
            name=item.name,
            description=item.description,
            operations=preset_operations(item.id),
        )
        for item in PRESETS
    ]


def _queue_render(payload: RenderRequest, principal: Generator, db: DbSession) -> RenderAccepted:
    ensure_project(db, principal, payload.project_id)
    source = get_asset(db, principal.workspace_id, payload.asset_id)
    if source.kind not in ("audio", "video") or not source.media_info.get("has_audio"):
        raise ValidationFailedError("Choose an audio asset (or a video with an audio track)")
    operations = list(payload.operations)
    if payload.preset:
        if payload.preset not in PRESETS_BY_ID:
            raise ValidationFailedError(f"Unknown preset {payload.preset!r}")
        operations = [*preset_operations(payload.preset), *operations]
    if not operations and payload.format == "wav":
        raise ValidationFailedError("Add at least one operation or choose a preset")
    for op in operations:
        reference = getattr(op, "asset_id", None)
        if reference is not None:
            other = get_asset(db, principal.workspace_id, reference)
            if other.kind != "audio":
                raise ValidationFailedError("Background music and appended clips must be audio")
    job = jobs.create_job(
        db,
        principal,
        kind="audio.render",
        queue=JobQueue.AUDIO,
        parameters={
            **payload.model_dump(mode="json"),
            "operations": [op.model_dump(mode="json") for op in operations],
        },
        project_id=payload.project_id or source.project_id,
        priority=8 if payload.preview else 5,
    )
    jobs.dispatch(db, job)
    return RenderAccepted(job=JobRead.model_validate(job))


@router.post("/render", response_model=RenderAccepted, status_code=status.HTTP_202_ACCEPTED)
def render(payload: RenderRequest, principal: Generator, db: DbSession) -> RenderAccepted:
    """Non-destructive render: the source asset is never modified."""
    return _queue_render(payload, principal, db)


@router.post("/enhance", response_model=RenderAccepted, status_code=status.HTTP_202_ACCEPTED)
def enhance(payload: RenderRequest, principal: Generator, db: DbSession) -> RenderAccepted:
    if not payload.preset:
        raise ValidationFailedError("Enhancement requires a preset")
    return _queue_render(payload, principal, db)


@router.post("/analyze", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
def analyze(payload: AnalyzeRequest, principal: Reader, db: DbSession) -> JobRead:
    asset = get_asset(db, principal.workspace_id, payload.asset_id)
    if not asset.media_info.get("has_audio"):
        raise ValidationFailedError("Asset has no audio")
    job = jobs.create_job(
        db,
        principal,
        kind="audio.analyze",
        queue=JobQueue.AUDIO,
        parameters=payload.model_dump(mode="json"),
        priority=7,
    )
    jobs.dispatch(db, job)
    return JobRead.model_validate(job)
