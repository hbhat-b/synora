from __future__ import annotations

import uuid
from datetime import timedelta

import pytest

from app.auth.permissions import Permission, Principal, RoleName
from app.core.security.passwords import hash_password, password_problems, verify_password
from app.core.security.tokens import (
    TokenError,
    create_access_token,
    decode_access_token,
    generate_api_key,
    hash_token,
    tokens_match,
)

SECRET = "unit-test-secret-key-that-is-long-enough-123"


def test_password_hash_round_trip() -> None:
    hashed = hash_password("Correct-Horse-9")
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "Correct-Horse-9")
    assert not verify_password(hashed, "correct-horse-9")


def test_password_policy_flags_weak_passwords() -> None:
    assert password_problems("short") != []
    assert password_problems("alllowercase123") != []
    assert password_problems("Strong-Enough-42") == []


def test_access_token_round_trip() -> None:
    user, session, workspace = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    token = create_access_token(SECRET, user, session, workspace, timedelta(minutes=5))
    claims = decode_access_token(SECRET, token)
    assert (claims.user_id, claims.session_id, claims.workspace_id) == (user, session, workspace)


def test_access_token_rejects_wrong_secret_and_expiry() -> None:
    ids = (uuid.uuid4(), uuid.uuid4(), uuid.uuid4())
    token = create_access_token(SECRET, *ids, timedelta(minutes=5))
    with pytest.raises(TokenError):
        decode_access_token("another-secret-value-that-is-long-enough", token)
    expired = create_access_token(SECRET, *ids, timedelta(seconds=-10))
    with pytest.raises(TokenError):
        decode_access_token(SECRET, expired)


def test_api_key_hashing() -> None:
    key, prefix = generate_api_key()
    assert key.startswith(prefix) and prefix.startswith("syn_")
    assert tokens_match(key, hash_token(key))
    assert not tokens_match(key + "x", hash_token(key))


def _principal(
    role: RoleName, method: str = "cookie", scopes: frozenset[Permission] = frozenset()
) -> Principal:
    return Principal(
        workspace_id=uuid.uuid4(),
        role=role,
        user_id=uuid.uuid4(),
        auth_method=method,
        scopes=scopes,
    )


def test_role_permissions_are_hierarchical() -> None:
    viewer = _principal(RoleName.VIEWER)
    editor = _principal(RoleName.EDITOR)
    admin = _principal(RoleName.ADMINISTRATOR)
    assert viewer.can(Permission.READ) and not viewer.can(Permission.WRITE)
    assert editor.can(Permission.GENERATE) and not editor.can(Permission.VIEW_AUDIT)
    assert admin.can(Permission.MANAGE_API_KEYS) and not admin.can(Permission.MANAGE_WORKSPACE)


def test_api_key_scopes_cannot_exceed_role() -> None:
    viewer_key = _principal(
        RoleName.VIEWER, "api_key", frozenset({Permission.READ, Permission.GENERATE})
    )
    assert viewer_key.can(Permission.READ)
    assert not viewer_key.can(Permission.GENERATE)
    owner_key = _principal(RoleName.OWNER, "api_key", frozenset({Permission.READ}))
    assert not owner_key.can(Permission.WRITE)
