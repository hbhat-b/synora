from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.db.models import Job, NarrationMapping, Timeline, VideoScene
from app.schemas.sync import MappingRead, MappingUpdate, SceneRead, SyncPlanRead
from app.schemas.timeline import TimelineDocument
from app.services.assets.service import get_asset
from app.services.sync.timing import Span, plan_timing
from app.services.timeline.service import _record_version, initial_document


def get_plan_job(db: Session, principal: Principal, plan_id: uuid.UUID) -> Job:
    job = db.scalar(
        select(Job).where(
            Job.id == plan_id, Job.workspace_id == principal.workspace_id, Job.kind == "sync.map"
        )
    )
    if job is None:
        raise NotFoundError("Sync plan not found")
    return job


def mappings_of(db: Session, plan_id: uuid.UUID) -> list[NarrationMapping]:
    return list(
        db.scalars(
            select(NarrationMapping)
            .where(NarrationMapping.sync_plan_id == plan_id)
            .order_by(NarrationMapping.position)
        )
    )


def to_read(db: Session, job: Job) -> SyncPlanRead:
    mappings = mappings_of(db, job.id)
    scenes = (
        list(
            db.scalars(
                select(VideoScene)
                .where(VideoScene.id.in_([m.scene_id for m in mappings]))
                .order_by(VideoScene.position)
            )
        )
        if mappings
        else []
    )
    result: dict[str, Any] = job.result or {}
    return SyncPlanRead(
        id=job.id,
        status=job.status,
        project_id=job.project_id,
        video_asset_id=str(job.parameters["video_asset_id"]),
        replacement_asset_id=str(job.parameters["replacement_asset_id"]),
        semantic=bool(result.get("semantic")),
        notes=list(result.get("notes", [])),
        mappings=[MappingRead.model_validate(m) for m in mappings],
        scenes=[SceneRead.model_validate(s) for s in scenes],
        approved=bool(mappings) and all(m.approved_at for m in mappings),
        timeline_id=result.get("timeline_id"),
    )


def _replan(mappings: list[NarrationMapping]) -> None:
    scenes = [Span(m.original_start, m.original_end) for m in mappings]
    narration: list[Span | None] = [
        Span(m.narration_start, m.narration_end) if m.narration_end > m.narration_start else None
        for m in mappings
    ]
    for mapping, plan in zip(mappings, plan_timing(scenes, narration), strict=True):
        mapping.proposed_start, mapping.proposed_end = plan.proposed.start, plan.proposed.end
        mapping.adjustment = {
            "hold_seconds": plan.hold_seconds,
            "method": "freeze_last_frame" if plan.hold_seconds else "none",
        }


def update_mapping(
    db: Session, principal: Principal, mapping_id: uuid.UUID, payload: MappingUpdate
) -> Job:
    mapping = db.scalar(
        select(NarrationMapping).where(
            NarrationMapping.id == mapping_id,
            NarrationMapping.workspace_id == principal.workspace_id,
        )
    )
    if mapping is None:
        raise NotFoundError("Mapping not found")
    if mapping.approved_at:
        raise ConflictError("Plan already approved")
    if mapping.locked and payload.locked is not False:
        raise ConflictError("Unlock the scene before changing it")
    start = (
        payload.narration_start if payload.narration_start is not None else mapping.narration_start
    )
    end = payload.narration_end if payload.narration_end is not None else mapping.narration_end
    if end < start:
        raise ValidationFailedError("Narration end must be after its start")
    if payload.narration_start is not None or payload.narration_end is not None:
        mapping.narration_start, mapping.narration_end = start, end
        mapping.confidence_detail = {**mapping.confidence_detail, "manual_override": True}
        mapping.ambiguous = False
    if payload.locked is not None:
        mapping.locked = payload.locked
    _replan(mappings_of(db, mapping.sync_plan_id))
    db.flush()
    return get_plan_job(db, principal, mapping.sync_plan_id)


def approve(db: Session, principal: Principal, job: Job) -> Timeline:
    """Create a timeline from the approved plan: scene clips with holds and aligned narration."""
    if job.status != "completed":
        raise ValidationFailedError("The mapping job has not completed")
    mappings = mappings_of(db, job.id)
    if not mappings:
        raise ValidationFailedError("Plan has no mappings")
    video = get_asset(db, principal.workspace_id, uuid.UUID(job.parameters["video_asset_id"]))
    replacement = uuid.UUID(job.parameters["replacement_asset_id"])
    document = initial_document(video).model_dump(mode="json")
    tracks = {track["kind"]: track for track in document["tracks"]}
    tracks["original_audio"]["muted"] = True
    tracks["video"]["clips"], tracks["original_audio"]["clips"] = [], []
    for m in mappings:
        hold = float(m.adjustment.get("hold_seconds", 0))
        clip = {
            "type": "media",
            "asset_id": str(video.id),
            "source_start": m.original_start,
            "source_end": m.original_end,
            "timeline_start": m.proposed_start,
        }
        tracks["video"]["clips"].append({**clip, "id": f"scene-{m.position}", "hold_seconds": hold})
        if video.media_info.get("has_audio"):
            tracks["original_audio"]["clips"].append({**clip, "id": f"orig-{m.position}"})
        if m.narration_end > m.narration_start:
            tracks["narration"]["clips"].append(
                {
                    "type": "media",
                    "id": f"narr-{m.position}",
                    "asset_id": str(replacement),
                    "source_start": m.narration_start,
                    "source_end": m.narration_end,
                    "timeline_start": m.proposed_start,
                }
            )
        tracks["markers"]["clips"].append(
            {
                "type": "marker",
                "id": f"mark-{m.position}",
                "time": m.proposed_start,
                "label": f"Scene {m.position + 1}",
            }
        )
    validated = TimelineDocument.model_validate(document)
    timeline = Timeline(
        workspace_id=principal.workspace_id,
        project_id=job.project_id or uuid.UUID(job.parameters["project_id"]),
        name="Synchronized narration",
        document=validated.model_dump(mode="json"),
    )
    db.add(timeline)
    db.flush()
    _record_version(db, timeline, principal.user_id, "Created from approved sync plan")
    now = datetime.now(UTC)
    for m in mappings:
        m.approved_at = now
    job.result = {**(job.result or {}), "timeline_id": str(timeline.id)}
    return timeline
