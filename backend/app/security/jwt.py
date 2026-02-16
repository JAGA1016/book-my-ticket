from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from jose import JWTError, jwt
from pydantic import BaseModel

from app.core.config import settings


Role = Literal["user", "manager"]


class TokenPayload(BaseModel):
    sub: str
    role: Role
    exp: int
    iat: int | None = None


def _require_secret_key() -> str:
    if not settings.jwt_secret_key:
        raise RuntimeError(
            "JWT_SECRET_KEY is not set. Provide it via environment or a .env file."
        )
    return settings.jwt_secret_key


def create_access_token(
    *,
    subject: str,
    role: Role,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    secret_key = _require_secret_key()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )

    to_encode: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra_claims:
        to_encode.update(extra_claims)

    return jwt.encode(to_encode, secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> TokenPayload:
    secret_key = _require_secret_key()
    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"verify_aud": False},
        )
    except JWTError as e:
        raise ValueError("Invalid token") from e

    try:
        return TokenPayload.model_validate(payload)
    except Exception as e:
        raise ValueError("Invalid token payload") from e

