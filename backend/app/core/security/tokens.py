from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"
ACCESS_TOKEN_TYPE = "access"  # noqa: S105
API_KEY_PREFIX = "syn_"


class TokenError(Exception):
    pass


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID
    workspace_id: uuid.UUID
    expires_at: datetime


def create_access_token(
    secret: str,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    workspace_id: uuid.UUID,
    lifetime: timedelta,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "wid": str(workspace_id),
        "typ": ACCESS_TOKEN_TYPE,
        "iat": int(now.timestamp()),
        "exp": int((now + lifetime).timestamp()),
        "iss": "synora",
    }
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def decode_access_token(secret: str, token: str) -> AccessClaims:
    try:
        payload = jwt.decode(token, secret, algorithms=[ALGORITHM], issuer="synora")
    except jwt.PyJWTError as error:
        raise TokenError("invalid access token") from error
    if payload.get("typ") != ACCESS_TOKEN_TYPE:
        raise TokenError("unexpected token type")
    try:
        return AccessClaims(
            user_id=uuid.UUID(payload["sub"]),
            session_id=uuid.UUID(payload["sid"]),
            workspace_id=uuid.UUID(payload["wid"]),
            expires_at=datetime.fromtimestamp(payload["exp"], UTC),
        )
    except (KeyError, ValueError) as error:
        raise TokenError("malformed token claims") from error


def generate_opaque_token(byte_length: int = 32) -> str:
    return secrets.token_urlsafe(byte_length)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_match(token: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_token(token), expected_hash)


def generate_api_key() -> tuple[str, str]:
    """Return the full key shown once and its non-secret lookup prefix."""
    secret_part = secrets.token_urlsafe(32)
    key = f"{API_KEY_PREFIX}{secret_part}"
    return key, key[: len(API_KEY_PREFIX) + 8]
