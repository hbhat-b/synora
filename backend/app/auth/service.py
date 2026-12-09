from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.permissions import RoleName
from app.core.config.settings import Settings
from app.core.errors import (
    AuthenticationError,
    ConflictError,
    PermissionDeniedError,
    ValidationFailedError,
)
from app.core.security.passwords import (
    hash_password,
    needs_rehash,
    password_problems,
    verify_password,
)
from app.core.security.tokens import create_access_token, generate_opaque_token, hash_token
from app.db.models import Session as SessionRecord
from app.db.models import User, Workspace, WorkspaceMembership

_DUMMY_HASH = hash_password("synora-timing-equaliser-Password1")


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    session_id: uuid.UUID
    access_expires_at: datetime
    refresh_expires_at: datetime


def has_any_user(db: Session) -> bool:
    return bool(db.scalar(select(func.count()).select_from(User)))


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:60] or "workspace"


def unique_slug(db: Session, name: str) -> str:
    base = slugify(name)
    candidate = base
    while db.scalar(select(Workspace.id).where(Workspace.slug == candidate)):
        candidate = f"{base}-{uuid.uuid4().hex[:6]}"
    return candidate


def create_user_with_workspace(
    db: Session,
    *,
    email: str,
    password: str,
    display_name: str,
    workspace_name: str,
    role: RoleName,
) -> tuple[User, Workspace]:
    problems = password_problems(password)
    if problems:
        raise ValidationFailedError("Password is too weak", details={"password": problems})
    normalized_email = email.strip().lower()
    if db.scalar(select(User.id).where(User.email == normalized_email)):
        raise ConflictError("An account with this email already exists")
    user = User(
        email=normalized_email,
        display_name=display_name.strip(),
        password_hash=hash_password(password),
    )
    workspace = Workspace(name=workspace_name.strip(), slug=unique_slug(db, workspace_name))
    db.add_all([user, workspace])
    db.flush()
    db.add(WorkspaceMembership(workspace_id=workspace.id, user_id=user.id, role_name=role.value))
    db.flush()
    return user, workspace


def register(
    db: Session,
    settings: Settings,
    *,
    email: str,
    password: str,
    display_name: str,
    workspace_name: str,
) -> tuple[User, Workspace]:
    first_user = not has_any_user(db)
    if not first_user and not settings.allow_public_registration:
        raise PermissionDeniedError("Public registration is disabled")
    role = RoleName.OWNER
    return create_user_with_workspace(
        db,
        email=email,
        password=password,
        display_name=display_name,
        workspace_name=workspace_name,
        role=role,
    )


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        verify_password(_DUMMY_HASH, password)
        raise AuthenticationError("Invalid email or password")
    if not verify_password(user.password_hash, password) or not user.is_active:
        raise AuthenticationError("Invalid email or password")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = datetime.now(UTC)
    return user


def default_workspace_id(db: Session, user_id: uuid.UUID) -> uuid.UUID:
    workspace_id = db.scalar(
        select(WorkspaceMembership.workspace_id)
        .where(WorkspaceMembership.user_id == user_id)
        .order_by(WorkspaceMembership.created_at)
    )
    if workspace_id is None:
        raise PermissionDeniedError("Account has no workspace membership")
    return workspace_id


def issue_session(
    db: Session,
    settings: Settings,
    user: User,
    workspace_id: uuid.UUID,
    user_agent: str | None,
    ip_address: str | None,
) -> IssuedTokens:
    refresh_token = generate_opaque_token()
    refresh_expires = datetime.now(UTC) + timedelta(days=settings.refresh_token_days)
    record = SessionRecord(
        user_id=user.id,
        workspace_id=workspace_id,
        refresh_token_hash=hash_token(refresh_token),
        expires_at=refresh_expires,
        user_agent=(user_agent or "")[:255],
        ip_address=ip_address,
    )
    db.add(record)
    db.flush()
    return _tokens_for(settings, record, refresh_token)


def _tokens_for(settings: Settings, record: SessionRecord, refresh_token: str) -> IssuedTokens:
    lifetime = timedelta(minutes=settings.access_token_minutes)
    access = create_access_token(
        settings.require_secret_key(), record.user_id, record.id, record.workspace_id, lifetime
    )
    return IssuedTokens(
        access_token=access,
        refresh_token=refresh_token,
        session_id=record.id,
        access_expires_at=datetime.now(UTC) + lifetime,
        refresh_expires_at=record.expires_at,
    )


def rotate_refresh(db: Session, settings: Settings, refresh_token: str) -> IssuedTokens:
    token_hash = hash_token(refresh_token)
    record = db.scalar(select(SessionRecord).where(SessionRecord.refresh_token_hash == token_hash))
    if record is None:
        reused = db.scalar(
            select(SessionRecord).where(SessionRecord.previous_refresh_hash == token_hash)
        )
        if reused is not None and reused.revoked_at is None:
            reused.revoked_at = datetime.now(UTC)
            db.commit()
        raise AuthenticationError("Invalid refresh token")
    if record.revoked_at is not None or record.expires_at <= datetime.now(UTC):
        raise AuthenticationError("Session has ended")
    new_token = generate_opaque_token()
    record.previous_refresh_hash = record.refresh_token_hash
    record.refresh_token_hash = hash_token(new_token)
    db.flush()
    return _tokens_for(settings, record, new_token)


def revoke_session(db: Session, session_id: uuid.UUID) -> None:
    record = db.get(SessionRecord, session_id)
    if record is not None and record.revoked_at is None:
        record.revoked_at = datetime.now(UTC)
