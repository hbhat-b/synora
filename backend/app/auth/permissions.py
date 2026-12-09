from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import StrEnum


class Permission(StrEnum):
    READ = "read"
    WRITE = "write"
    GENERATE = "generate"
    DELETE = "delete"
    MANAGE_MODELS = "manage_models"
    MANAGE_API_KEYS = "manage_api_keys"
    VIEW_AUDIT = "view_audit"
    MANAGE_MEMBERS = "manage_members"
    MANAGE_WORKSPACE = "manage_workspace"


class RoleName(StrEnum):
    OWNER = "owner"
    ADMINISTRATOR = "administrator"
    EDITOR = "editor"
    VIEWER = "viewer"


_VIEWER = frozenset({Permission.READ})
_EDITOR = _VIEWER | {Permission.WRITE, Permission.GENERATE, Permission.DELETE}
_ADMIN = _EDITOR | {
    Permission.MANAGE_MODELS,
    Permission.MANAGE_API_KEYS,
    Permission.VIEW_AUDIT,
    Permission.MANAGE_MEMBERS,
}
_OWNER = _ADMIN | {Permission.MANAGE_WORKSPACE}

ROLE_PERMISSIONS: dict[RoleName, frozenset[Permission]] = {
    RoleName.VIEWER: _VIEWER,
    RoleName.EDITOR: frozenset(_EDITOR),
    RoleName.ADMINISTRATOR: frozenset(_ADMIN),
    RoleName.OWNER: frozenset(_OWNER),
}

ROLE_RANK: dict[RoleName, int] = {
    RoleName.VIEWER: 10,
    RoleName.EDITOR: 20,
    RoleName.ADMINISTRATOR: 30,
    RoleName.OWNER: 40,
}

API_KEY_SCOPES = frozenset({Permission.READ, Permission.WRITE, Permission.GENERATE})


@dataclass(frozen=True)
class Principal:
    workspace_id: uuid.UUID
    role: RoleName
    user_id: uuid.UUID | None
    auth_method: str
    session_id: uuid.UUID | None = None
    api_key_id: uuid.UUID | None = None
    scopes: frozenset[Permission] = field(default_factory=frozenset)

    @property
    def permissions(self) -> frozenset[Permission]:
        granted = ROLE_PERMISSIONS[self.role]
        if self.auth_method == "api_key":
            return granted & self.scopes
        return granted

    def can(self, permission: Permission) -> bool:
        return permission in self.permissions

    @property
    def actor_type(self) -> str:
        return "api_key" if self.auth_method == "api_key" else "user"
