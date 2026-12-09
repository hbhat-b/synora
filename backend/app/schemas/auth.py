from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import EmailStr, Field

from app.schemas.common import ApiModel


class RegisterRequest(ApiModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)
    display_name: str = Field(min_length=1, max_length=120)
    workspace_name: str = Field(min_length=1, max_length=120)


class LoginRequest(ApiModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class RefreshRequest(ApiModel):
    refresh_token: str | None = Field(default=None, max_length=256)


class WorkspaceSummary(ApiModel):
    id: uuid.UUID
    name: str
    slug: str
    role: str


class CurrentUser(ApiModel):
    id: uuid.UUID
    email: str
    display_name: str
    workspace: WorkspaceSummary
    permissions: list[str]
    auth_method: str


class SessionResponse(ApiModel):
    user: CurrentUser
    access_expires_at: datetime
    access_token: str | None = None
    refresh_token: str | None = None


class SetupStatus(ApiModel):
    setup_required: bool
    registration_open: bool
