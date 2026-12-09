from __future__ import annotations

import uuid

from fastapi import APIRouter, Request, status
from sqlalchemy import select

from app.api.v1.dependencies.auth import DbSession, Generator, Reader, Writer, client_ip
from app.core.errors import ValidationFailedError
from app.db.models import VideoScene
from app.schemas.jobs import JobRead
from app.schemas.sync import (
    AnalyzeVideoRequest,
    ApproveResult,
    MapNarrationRequest,
    MappingUpdate,
    SceneRead,
    SyncPlanRead,
)
from app.services.assets.service import get_asset
from app.services.audit import record_audit
from app.services.jobs import service as jobs
from app.services.jobs.states import JobQueue
from app.services.projects.service import get_project
from app.services.sync import service

router = APIRouter(tags=["sync"])


@router.post("/video/analyze", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
def analyze(payload: AnalyzeVideoRequest, principal: Generator, db: DbSession) -> JobRead:
    asset = get_asset(db, principal.workspace_id, payload.asset_id)
    if asset.kind != "video":
        raise ValidationFailedError("Scene detection requires a video asset")
    job = jobs.create_job(
        db,
        principal,
        kind="video.analyze",
        queue=JobQueue.VIDEO,
        parameters=payload.model_dump(mode="json"),
        project_id=asset.project_id,
    )
    jobs.dispatch(db, job)
    return JobRead.model_validate(job)


@router.get("/video/{asset_id}/scenes", response_model=list[SceneRead])
def scenes(asset_id: uuid.UUID, principal: Reader, db: DbSession) -> list[SceneRead]:
    asset = get_asset(db, principal.workspace_id, asset_id)
    rows = db.scalars(
        select(VideoScene).where(VideoScene.asset_id == asset.id).order_by(VideoScene.position)
    )
    return [SceneRead.model_validate(row) for row in rows]


@router.get("/video/scenes/{scene_id}/thumbnail")
def thumbnail(scene_id: uuid.UUID, principal: Reader, db: DbSession) -> object:
    from fastapi.responses import Response

    from app.core.errors import NotFoundError
    from app.providers.storage.factory import get_storage

    scene = db.scalar(
        select(VideoScene).where(
            VideoScene.id == scene_id, VideoScene.workspace_id == principal.workspace_id
        )
    )
    if scene is None or not scene.thumbnail_key:
        raise NotFoundError("Thumbnail not found")
    with get_storage().open(scene.thumbnail_key) as handle:
        return Response(
            handle.read(),
            media_type="image/jpeg",
            headers={"Cache-Control": "private, max-age=3600"},
        )


@router.post("/video/map-narration", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
def map_narration(payload: MapNarrationRequest, principal: Generator, db: DbSession) -> JobRead:
    get_project(db, principal, payload.project_id)
    video = get_asset(db, principal.workspace_id, payload.video_asset_id)
    narration = get_asset(db, principal.workspace_id, payload.replacement_asset_id)
    if video.kind != "video" or not narration.media_info.get("has_audio"):
        raise ValidationFailedError("Provide a video and a replacement narration with audio")
    job = jobs.create_job(
        db,
        principal,
        kind="sync.map",
        queue=JobQueue.SEMANTIC,
        parameters=payload.model_dump(mode="json"),
        project_id=payload.project_id,
    )
    jobs.dispatch(db, job)
    return JobRead.model_validate(job)


@router.get("/sync/plans/{plan_id}", response_model=SyncPlanRead)
def get_plan(plan_id: uuid.UUID, principal: Reader, db: DbSession) -> SyncPlanRead:
    return service.to_read(db, service.get_plan_job(db, principal, plan_id))


@router.patch("/sync/mappings/{mapping_id}", response_model=SyncPlanRead)
def update_mapping(
    mapping_id: uuid.UUID, payload: MappingUpdate, principal: Writer, db: DbSession
) -> SyncPlanRead:
    job = service.update_mapping(db, principal, mapping_id, payload)
    db.commit()
    return service.to_read(db, job)


@router.post("/sync/plans/{plan_id}/approve", response_model=ApproveResult)
def approve(
    plan_id: uuid.UUID, principal: Writer, db: DbSession, request: Request
) -> ApproveResult:
    job = service.get_plan_job(db, principal, plan_id)
    timeline = service.approve(db, principal, job)
    record_audit(
        db,
        "sync.plan.approved",
        principal=principal,
        resource_type="sync_plan",
        resource_id=job.id,
        ip_address=client_ip(request),
        details={"timeline_id": str(timeline.id)},
    )
    db.commit()
    return ApproveResult(timeline_id=timeline.id, plan=service.to_read(db, job))
