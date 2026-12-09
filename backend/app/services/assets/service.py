from __future__ import annotations

import shutil
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.config.settings import get_settings
from app.core.errors import NotFoundError, PayloadTooLargeError, ValidationFailedError
from app.db.models import MediaAsset, Workspace
from app.media.ffmpeg.probe import probe
from app.media.ffmpeg.runner import MediaProcessingError
from app.media.validation import (
    FORMATS,
    MediaKind,
    UploadRejectedError,
    extension_of,
    safe_display_name,
    verify_signature,
)
from app.providers.storage.base import StorageCategory, build_key
from app.providers.storage.factory import get_storage

HEADER_BYTES = 64
COPY_CHUNK = 1024 * 1024


def get_asset(db: Session, workspace_id: uuid.UUID, asset_id: uuid.UUID) -> MediaAsset:
    asset = db.scalar(
        select(MediaAsset).where(
            MediaAsset.id == asset_id,
            MediaAsset.workspace_id == workspace_id,
            MediaAsset.deleted_at.is_(None),
        )
    )
    if asset is None:
        raise NotFoundError("Asset not found")
    return asset


def workspace_usage_bytes(db: Session, workspace_id: uuid.UUID) -> int:
    total = db.scalar(
        select(func.coalesce(func.sum(MediaAsset.size_bytes), 0)).where(
            MediaAsset.workspace_id == workspace_id, MediaAsset.deleted_at.is_(None)
        )
    )
    return int(total or 0)


def _enforce_quota(db: Session, workspace_id: uuid.UUID, incoming: int) -> None:
    workspace = db.get(Workspace, workspace_id)
    quota = (workspace.quota_bytes if workspace else None) or get_settings().workspace_quota_bytes
    if workspace_usage_bytes(db, workspace_id) + incoming > quota:
        raise PayloadTooLargeError("Workspace storage quota exceeded")


def _spool(source: BinaryIO, limit: int, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=directory, delete=False, suffix=".upload")  # noqa: SIM115
    written = 0
    with handle:
        while chunk := source.read(COPY_CHUNK):
            written += len(chunk)
            if written > limit:
                handle.close()
                Path(handle.name).unlink(missing_ok=True)
                raise PayloadTooLargeError(f"File exceeds the {limit // (1024 * 1024)} MB limit")
            handle.write(chunk)
    return Path(handle.name)


def _inspect(path: Path, kind: MediaKind) -> tuple[float | None, dict[str, object]]:
    if kind not in (MediaKind.AUDIO, MediaKind.VIDEO):
        return None, {}
    try:
        info = probe(path)
    except MediaProcessingError as error:
        raise UploadRejectedError("File could not be decoded as valid media") from error
    if kind == MediaKind.VIDEO and info.video is None:
        raise UploadRejectedError("Video file contains no video stream")
    if kind == MediaKind.AUDIO and not info.audio_streams:
        raise UploadRejectedError("Audio file contains no audio stream")
    if info.duration_seconds > get_settings().max_media_seconds:
        raise UploadRejectedError("Media duration exceeds the configured limit")
    return info.duration_seconds, info.to_dict()


def upload_asset(
    db: Session,
    principal: Principal,
    *,
    filename: str,
    source: BinaryIO,
    project_id: uuid.UUID | None,
) -> MediaAsset:
    settings = get_settings()
    display_name = safe_display_name(filename)
    try:
        extension = extension_of(display_name)
    except UploadRejectedError as error:
        raise ValidationFailedError(str(error)) from error
    temporary = _spool(
        source, settings.max_upload_bytes, settings.storage_root / "temporary" / "uploads"
    )
    try:
        with temporary.open("rb") as handle:
            rule = verify_signature(extension, handle.read(HEADER_BYTES))
        duration, info = _inspect(temporary, rule.kind)
        _enforce_quota(db, principal.workspace_id, temporary.stat().st_size)
        return register_file(
            db,
            principal.workspace_id,
            temporary,
            extension=extension,
            category=StorageCategory.UPLOADS,
            display_name=display_name,
            project_id=project_id,
            uploaded_by=principal.user_id,
            duration=duration,
            media_info=info,
        )
    except UploadRejectedError as error:
        raise ValidationFailedError(str(error)) from error
    finally:
        temporary.unlink(missing_ok=True)


def register_file(
    db: Session,
    workspace_id: uuid.UUID,
    path: Path,
    *,
    extension: str,
    category: StorageCategory,
    display_name: str,
    project_id: uuid.UUID | None = None,
    uploaded_by: uuid.UUID | None = None,
    duration: float | None = None,
    media_info: dict[str, object] | None = None,
    source_asset_id: uuid.UUID | None = None,
) -> MediaAsset:
    """Store a local file through the storage provider and record its metadata."""
    rule = FORMATS.get(extension)
    kind = rule.kind.value if rule else "data"
    content_type = rule.content_type if rule else _content_type(extension)
    if media_info is None and kind in ("audio", "video"):
        info = probe(path)
        duration, media_info = info.duration_seconds, info.to_dict()
    key = build_key(category, workspace_id, extension)
    stored = get_storage().save_file(key, path)
    asset = MediaAsset(
        workspace_id=workspace_id,
        project_id=project_id,
        uploaded_by_id=uploaded_by,
        kind=kind,
        category=category.value,
        original_filename=display_name,
        storage_key=stored.key,
        content_type=content_type,
        size_bytes=stored.size_bytes,
        checksum_sha256=stored.checksum_sha256,
        duration_seconds=duration,
        media_info=media_info or {},
        source_asset_id=source_asset_id,
    )
    db.add(asset)
    db.flush()
    return asset


def _content_type(extension: str) -> str:
    return {
        ".ass": "text/x-ssa",
        ".json": "application/json",
        ".txt": "text/plain; charset=utf-8",
        ".csv": "text/csv; charset=utf-8",
        ".zip": "application/zip",
    }.get(extension, "application/octet-stream")


def materialize(asset: MediaAsset, destination_dir: Path) -> Path:
    """Copy an asset to a job-private working directory so originals are never modified."""
    destination_dir.mkdir(parents=True, exist_ok=True)
    target = destination_dir / f"{asset.id}{Path(asset.storage_key).suffix}"
    if not target.exists():
        shutil.copyfile(get_storage().local_path(asset.storage_key), target)
    return target


def soft_delete_asset(db: Session, principal: Principal, asset_id: uuid.UUID) -> MediaAsset:
    asset = get_asset(db, principal.workspace_id, asset_id)
    asset.deleted_at = datetime.now(UTC)
    get_storage().delete(asset.storage_key)
    db.flush()
    return asset
