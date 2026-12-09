from __future__ import annotations

import re
import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select

from app.api.v1.dependencies.auth import DbSession, Deleter, Reader, Writer, client_ip
from app.core.errors import SynoraError
from app.db.models import MediaAsset
from app.providers.storage.factory import get_storage
from app.schemas.common import Page, PageParams
from app.schemas.projects import AssetRead, AssetUpdate
from app.services.assets import service
from app.services.audit import record_audit
from app.services.projects.service import ensure_project

router = APIRouter(prefix="/assets", tags=["assets"])
RANGE_PATTERN = re.compile(r"^bytes=(\d*)-(\d*)$")


class RangeNotSatisfiableError(SynoraError):
    status_code = status.HTTP_416_RANGE_NOT_SATISFIABLE
    code = "range_not_satisfiable"


@router.post("/upload", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def upload(
    principal: Writer,
    db: DbSession,
    request: Request,
    file: UploadFile = File(...),
    project_id: uuid.UUID | None = Form(default=None),
) -> AssetRead:
    ensure_project(db, principal, project_id)
    asset = service.upload_asset(
        db, principal, filename=file.filename or "upload", source=file.file, project_id=project_id
    )
    record_audit(
        db,
        "asset.upload",
        principal=principal,
        resource_type="asset",
        resource_id=asset.id,
        ip_address=client_ip(request),
        details={"kind": asset.kind, "bytes": asset.size_bytes},
    )
    db.commit()
    return AssetRead.model_validate(asset)


@router.get("", response_model=Page[AssetRead])
def list_assets(
    principal: Reader,
    db: DbSession,
    page: PageParams = Depends(),
    project_id: uuid.UUID | None = None,
    kind: str | None = Query(default=None, max_length=16),
    category: str | None = Query(default=None, max_length=32),
    search: str | None = Query(default=None, max_length=200),
) -> Page[AssetRead]:
    query = select(MediaAsset).where(
        MediaAsset.workspace_id == principal.workspace_id, MediaAsset.deleted_at.is_(None)
    )
    if project_id:
        query = query.where(MediaAsset.project_id == project_id)
    if kind:
        query = query.where(MediaAsset.kind == kind)
    if category:
        query = query.where(MediaAsset.category == category)
    if search:
        query = query.where(MediaAsset.original_filename.ilike(f"%{search}%"))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(MediaAsset.created_at.desc()).limit(page.limit).offset(page.offset)
    )
    items = [AssetRead.model_validate(row) for row in rows]
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: uuid.UUID, principal: Reader, db: DbSession) -> AssetRead:
    return AssetRead.model_validate(service.get_asset(db, principal.workspace_id, asset_id))


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(
    asset_id: uuid.UUID, payload: AssetUpdate, principal: Writer, db: DbSession
) -> AssetRead:
    asset = service.get_asset(db, principal.workspace_id, asset_id)
    if "project_id" in payload.model_fields_set:
        ensure_project(db, principal, payload.project_id)
        asset.project_id = payload.project_id
    if payload.original_filename:
        asset.original_filename = payload.original_filename
    db.commit()
    return AssetRead.model_validate(asset)


def _parse_range(header: str, size: int) -> tuple[int, int]:
    match = RANGE_PATTERN.match(header.strip())
    if not match or (not match.group(1) and not match.group(2)):
        raise RangeNotSatisfiableError("Malformed range")
    if match.group(1):
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else size - 1
    else:
        start = max(0, size - int(match.group(2)))
        end = size - 1
    end = min(end, size - 1)
    if start > end or start >= size:
        raise RangeNotSatisfiableError("Range outside file")
    return start, end


@router.get("/{asset_id}/content")
def stream_content(
    asset_id: uuid.UUID,
    principal: Reader,
    db: DbSession,
    range_header: str | None = Header(default=None, alias="range"),
    download: bool = False,
) -> StreamingResponse:
    asset = service.get_asset(db, principal.workspace_id, asset_id)
    storage = get_storage()
    size = storage.metadata(asset.storage_key).size_bytes
    disposition = "attachment" if download else "inline"
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(asset.original_filename)}",
        "Cache-Control": "private, max-age=300",
    }
    if range_header:
        start, end = _parse_range(range_header, size)
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        headers["Content-Length"] = str(end - start + 1)
        return StreamingResponse(
            storage.iter_range(asset.storage_key, start, end),
            status_code=206,
            media_type=asset.content_type,
            headers=headers,
        )
    headers["Content-Length"] = str(size)
    return StreamingResponse(
        storage.iter_range(asset.storage_key, 0, size - 1),
        media_type=asset.content_type,
        headers=headers,
    )


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: uuid.UUID, principal: Deleter, db: DbSession, request: Request) -> None:
    asset = service.soft_delete_asset(db, principal, asset_id)
    record_audit(
        db,
        "asset.delete",
        principal=principal,
        resource_type="asset",
        resource_id=asset.id,
        ip_address=client_ip(request),
    )
    db.commit()
