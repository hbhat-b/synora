from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.common import ApiModel


class ProjectCreate(ApiModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4000)
    folder_id: uuid.UUID | None = None


class ProjectUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    folder_id: uuid.UUID | None = None
    archived: bool | None = None
    editor_state: dict[str, Any] | None = None


class ProjectRead(ApiModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    owner_id: uuid.UUID
    folder_id: uuid.UUID | None
    name: str
    description: str
    archived_at: datetime | None
    editor_state: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class FolderCreate(ApiModel):
    name: str = Field(min_length=1, max_length=120)
    parent_id: uuid.UUID | None = None


class FolderRead(ApiModel):
    id: uuid.UUID
    name: str
    parent_id: uuid.UUID | None
    created_at: datetime


class AssetRead(ApiModel):
    id: uuid.UUID
    project_id: uuid.UUID | None
    kind: str
    category: str
    original_filename: str
    content_type: str
    size_bytes: int
    checksum_sha256: str
    duration_seconds: float | None
    media_info: dict[str, Any]
    source_asset_id: uuid.UUID | None
    created_at: datetime


class AssetUpdate(ApiModel):
    project_id: uuid.UUID | None = None
    original_filename: str | None = Field(default=None, min_length=1, max_length=200)
