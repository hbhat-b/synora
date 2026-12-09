from __future__ import annotations

import hmac
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.permissions import Permission, Principal, RoleName
from app.core.config.settings import Settings, get_settings
from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.security.rate_limit import enforce_rate_limit
from app.core.security.tokens import API_KEY_PREFIX, TokenError, decode_access_token, hash_token
from app.db.models import ApiKey, WorkspaceMembership
from app.db.models import Session as SessionRecord
from app.db.session import get_db

ACCESS_COOKIE = "synora_access"
REFRESH_COOKIE = "synora_refresh"
CSRF_COOKIE = "synora_csrf"
CSRF_HEADER = "x-synora-csrf"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() == "bearer" and value:
        return value.strip()
    return None


def _membership_role(db: Session, workspace_id: object, user_id: object) -> RoleName:
    role = db.scalar(
        select(WorkspaceMembership.role_name).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == user_id,
        )
    )
    if role is None:
        raise PermissionDeniedError("No access to this workspace")
    return RoleName(role)


def _principal_from_api_key(db: Session, key: str) -> Principal:
    prefix = key[: len(API_KEY_PREFIX) + 8]
    record = db.scalar(select(ApiKey).where(ApiKey.prefix == prefix))
    now = datetime.now(UTC)
    if record is None or not hmac.compare_digest(record.key_hash, hash_token(key)):
        raise AuthenticationError("Invalid API key")
    if record.revoked_at is not None:
        raise AuthenticationError("API key has been revoked")
    if record.expires_at is not None and record.expires_at <= now:
        raise AuthenticationError("API key has expired")
    role = _membership_role(db, record.workspace_id, record.created_by_id)
    record.last_used_at = now
    db.commit()
    return Principal(
        workspace_id=record.workspace_id,
        role=role,
        user_id=record.created_by_id,
        auth_method="api_key",
        api_key_id=record.id,
        scopes=frozenset(Permission(scope) for scope in record.scopes),
    )


def _principal_from_access_token(
    db: Session, settings: Settings, token: str, method: str
) -> Principal:
    try:
        claims = decode_access_token(settings.require_secret_key(), token)
    except TokenError as error:
        raise AuthenticationError("Session expired or invalid") from error
    session = db.get(SessionRecord, claims.session_id)
    if session is None or session.revoked_at is not None:
        raise AuthenticationError("Session has been revoked")
    role = _membership_role(db, claims.workspace_id, claims.user_id)
    return Principal(
        workspace_id=claims.workspace_id,
        role=role,
        user_id=claims.user_id,
        auth_method=method,
        session_id=claims.session_id,
    )


def _verify_csrf(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    cookie = request.cookies.get(CSRF_COOKIE, "")
    header = request.headers.get(CSRF_HEADER, "")
    if not cookie or not hmac.compare_digest(cookie, header):
        raise PermissionDeniedError("CSRF validation failed")


def get_principal(request: Request, db: DbSession, settings: AppSettings) -> Principal:
    bearer = _bearer_token(request) or request.headers.get("x-api-key")
    if bearer and bearer.startswith(API_KEY_PREFIX):
        enforce_rate_limit(f"apikey:{bearer[:12]}", settings.api_requests_per_minute)
        principal = _principal_from_api_key(db, bearer)
    elif bearer:
        principal = _principal_from_access_token(db, settings, bearer, "bearer")
    else:
        cookie = request.cookies.get(ACCESS_COOKIE)
        if not cookie:
            raise AuthenticationError("Authentication required")
        _verify_csrf(request)
        principal = _principal_from_access_token(db, settings, cookie, "cookie")
    request.state.principal = principal
    return principal


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


def require(permission: Permission) -> Callable[[Principal], Principal]:
    def checker(principal: CurrentPrincipal) -> Principal:
        if not principal.can(permission):
            raise PermissionDeniedError(f"Missing permission: {permission.value}")
        return principal

    return checker


Reader = Annotated[Principal, Depends(require(Permission.READ))]
Writer = Annotated[Principal, Depends(require(Permission.WRITE))]
Generator = Annotated[Principal, Depends(require(Permission.GENERATE))]
Deleter = Annotated[Principal, Depends(require(Permission.DELETE))]
ModelAdmin = Annotated[Principal, Depends(require(Permission.MANAGE_MODELS))]
KeyAdmin = Annotated[Principal, Depends(require(Permission.MANAGE_API_KEYS))]
Auditor = Annotated[Principal, Depends(require(Permission.VIEW_AUDIT))]
