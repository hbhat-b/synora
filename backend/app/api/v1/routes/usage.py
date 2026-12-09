from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.v1.dependencies.auth import DbSession, Reader
from app.core.config.settings import get_settings
from app.db.models import Job, MediaAsset, Project, UsageRecord, Workspace
from app.schemas.common import ApiModel

router = APIRouter(prefix="/usage", tags=["usage"])


class KindTotal(ApiModel):
    kind: str
    count: int
    bytes: int


class UsageSummary(ApiModel):
    storage_bytes: int
    quota_bytes: int
    assets_by_kind: list[KindTotal]
    projects_active: int
    projects_archived: int
    jobs_by_status: dict[str, int]
    last_30_days: dict[str, float]


@router.get("", response_model=UsageSummary)
def usage_summary(principal: Reader, db: DbSession) -> UsageSummary:
    workspace_id = principal.workspace_id
    asset_rows = db.execute(
        select(MediaAsset.kind, func.count(), func.coalesce(func.sum(MediaAsset.size_bytes), 0))
        .where(MediaAsset.workspace_id == workspace_id, MediaAsset.deleted_at.is_(None))
        .group_by(MediaAsset.kind)
    ).all()
    assets = [
        KindTotal(kind=kind, count=count, bytes=int(size)) for kind, count, size in asset_rows
    ]
    archived = db.scalar(
        select(func.count()).where(
            Project.workspace_id == workspace_id, Project.archived_at.is_not(None)
        )
    )
    total_projects = db.scalar(select(func.count()).where(Project.workspace_id == workspace_id))
    job_rows = db.execute(
        select(Job.status, func.count())
        .where(Job.workspace_id == workspace_id)
        .group_by(Job.status)
    ).all()
    since = datetime.now(UTC) - timedelta(days=30)
    usage = db.execute(
        select(
            func.coalesce(func.sum(UsageRecord.characters), 0),
            func.coalesce(func.sum(UsageRecord.media_seconds), 0.0),
            func.coalesce(func.sum(UsageRecord.processing_seconds), 0.0),
        ).where(UsageRecord.workspace_id == workspace_id, UsageRecord.created_at >= since)
    ).one()
    workspace = db.get(Workspace, workspace_id)
    quota = (workspace.quota_bytes if workspace else None) or get_settings().workspace_quota_bytes
    return UsageSummary(
        storage_bytes=sum(item.bytes for item in assets),
        quota_bytes=quota,
        assets_by_kind=assets,
        projects_active=int(total_projects or 0) - int(archived or 0),
        projects_archived=int(archived or 0),
        jobs_by_status={status: count for status, count in job_rows},
        last_30_days={
            "characters_synthesized": float(usage[0]),
            "media_seconds_processed": float(usage[1]),
            "processing_seconds": float(usage[2]),
        },
    )
