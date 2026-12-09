from __future__ import annotations

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import select

from app.api.v1.dependencies.auth import (
    ACCESS_COOKIE,
    CSRF_COOKIE,
    REFRESH_COOKIE,
    AppSettings,
    CurrentPrincipal,
    DbSession,
    client_ip,
)
from app.auth import service
from app.auth.permissions import Principal, RoleName
from app.core.config.settings import Settings
from app.core.errors import AuthenticationError
from app.core.security.rate_limit import enforce_rate_limit
from app.core.security.tokens import generate_opaque_token
from app.db.models import Session as SessionRecord
from app.db.models import User, Workspace, WorkspaceMembership
from app.schemas.auth import (
    CurrentUser,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    SessionResponse,
    SetupStatus,
    WorkspaceSummary,
)
from app.schemas.common import Message
from app.services.audit import record_audit

router = APIRouter(prefix="/auth", tags=["authentication"])


def _set_session_cookies(
    response: Response, settings: Settings, tokens: service.IssuedTokens
) -> None:
    common = {"secure": settings.cookie_secure, "samesite": "lax"}
    response.set_cookie(
        ACCESS_COOKIE,
        tokens.access_token,
        httponly=True,
        path="/",
        max_age=settings.access_token_minutes * 60,
        **common,  # type: ignore[arg-type]
    )
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        httponly=True,
        path="/api/v1/auth",
        max_age=settings.refresh_token_days * 86400,
        **common,  # type: ignore[arg-type]
    )
    response.set_cookie(
        CSRF_COOKIE,
        generate_opaque_token(24),
        httponly=False,
        path="/",
        max_age=settings.refresh_token_days * 86400,
        **common,  # type: ignore[arg-type]
    )


def _clear_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    response.delete_cookie(CSRF_COOKIE, path="/")


def build_current_user(db: DbSession, principal: Principal) -> CurrentUser:
    user = db.get(User, principal.user_id)
    workspace = db.get(Workspace, principal.workspace_id)
    if user is None or workspace is None:
        raise AuthenticationError("Account no longer exists")
    return CurrentUser(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        workspace=WorkspaceSummary(
            id=workspace.id, name=workspace.name, slug=workspace.slug, role=principal.role.value
        ),
        permissions=sorted(permission.value for permission in principal.permissions),
        auth_method=principal.auth_method,
    )


def _session_response(
    db: DbSession, tokens: service.IssuedTokens, user: User, include_tokens: bool
) -> SessionResponse:
    role = db.scalar(
        select(WorkspaceMembership.role_name).where(
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.workspace_id == service.default_workspace_id(db, user.id),
        )
    )
    principal = Principal(
        workspace_id=service.default_workspace_id(db, user.id),
        role=RoleName(role or RoleName.VIEWER),
        user_id=user.id,
        auth_method="cookie",
        session_id=tokens.session_id,
    )
    return SessionResponse(
        user=build_current_user(db, principal),
        access_expires_at=tokens.access_expires_at,
        access_token=tokens.access_token if include_tokens else None,
        refresh_token=tokens.refresh_token if include_tokens else None,
    )


@router.get("/setup", response_model=SetupStatus)
def setup_status(db: DbSession, settings: AppSettings) -> SetupStatus:
    required = not service.has_any_user(db)
    return SetupStatus(
        setup_required=required,
        registration_open=required or settings.allow_public_registration,
    )


@router.post("/register", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    include_tokens: bool = False,
) -> SessionResponse:
    enforce_rate_limit(f"login:register:{client_ip(request)}", settings.login_attempts_per_minute)
    user, workspace = service.register(
        db,
        settings,
        email=payload.email,
        password=payload.password,
        display_name=payload.display_name,
        workspace_name=payload.workspace_name,
    )
    tokens = service.issue_session(
        db, settings, user, workspace.id, request.headers.get("user-agent"), client_ip(request)
    )
    record_audit(
        db,
        "auth.register",
        workspace_id=workspace.id,
        actor_id=user.id,
        resource_type="user",
        resource_id=user.id,
        ip_address=client_ip(request),
    )
    db.commit()
    _set_session_cookies(response, settings, tokens)
    return _session_response(db, tokens, user, include_tokens)


@router.post("/login", response_model=SessionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    include_tokens: bool = False,
) -> SessionResponse:
    ip = client_ip(request)
    enforce_rate_limit(f"login:ip:{ip}", settings.login_attempts_per_minute)
    enforce_rate_limit(f"login:email:{payload.email.lower()}", settings.login_attempts_per_minute)
    try:
        user = service.authenticate(db, payload.email, payload.password)
    except AuthenticationError:
        record_audit(
            db,
            "auth.login",
            outcome="failure",
            ip_address=ip,
            details={"email_domain": payload.email.split("@")[-1]},
        )
        db.commit()
        raise
    workspace_id = service.default_workspace_id(db, user.id)
    tokens = service.issue_session(
        db, settings, user, workspace_id, request.headers.get("user-agent"), ip
    )
    record_audit(db, "auth.login", workspace_id=workspace_id, actor_id=user.id, ip_address=ip)
    db.commit()
    _set_session_cookies(response, settings, tokens)
    return _session_response(db, tokens, user, include_tokens)


@router.post("/refresh", response_model=SessionResponse)
def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    payload: RefreshRequest | None = None,
    include_tokens: bool = False,
) -> SessionResponse:
    token = (payload.refresh_token if payload else None) or request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise AuthenticationError("Refresh token required")
    enforce_rate_limit(
        f"login:refresh:{client_ip(request)}", settings.login_attempts_per_minute * 6
    )
    tokens = service.rotate_refresh(db, settings, token)
    record = db.get(SessionRecord, tokens.session_id)
    user = db.get(User, record.user_id) if record else None
    if user is None or not user.is_active:
        raise AuthenticationError("Account is unavailable")
    db.commit()
    _set_session_cookies(response, settings, tokens)
    return _session_response(db, tokens, user, include_tokens)


@router.post("/logout", response_model=Message)
def logout(
    principal: CurrentPrincipal, request: Request, response: Response, db: DbSession
) -> Message:
    if principal.session_id:
        service.revoke_session(db, principal.session_id)
    record_audit(db, "auth.logout", principal=principal, ip_address=client_ip(request))
    db.commit()
    _clear_cookies(response)
    return Message(message="Signed out")


@router.get("/me", response_model=CurrentUser)
def me(principal: CurrentPrincipal, db: DbSession) -> CurrentUser:
    return build_current_user(db, principal)
