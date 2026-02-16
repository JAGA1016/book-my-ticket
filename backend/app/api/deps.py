from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db.deps import get_db
from app.models.railway_manager import RailwayManager
from app.models.user import User
from app.security.jwt import Role, decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    role: Role
    user: User | None = None
    manager: RailwayManager | None = None


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_principal(
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Principal:
    if credentials is None:
        raise _unauthorized()
    if credentials.scheme.lower() != "bearer":
        raise _unauthorized()

    token = credentials.credentials.strip()
    # Be tolerant if a client mistakenly sends "Bearer <token>" as the credentials
    # (e.g. pasting "Bearer ..." into Swagger's token box).
    if token.lower().startswith("bearer "):
        token = token.split(" ", 1)[1].strip()

    try:
        payload = decode_access_token(token)
    except ValueError:
        raise _unauthorized("Invalid token")

    if payload.role == "user":
        if not payload.sub.startswith("user:"):
            raise _unauthorized("Invalid token subject")
        try:
            user_id = int(payload.sub.split(":", 1)[1])
        except ValueError:
            raise _unauthorized("Invalid token subject")
        user = db.get(User, user_id)
        if user is None:
            raise _unauthorized("User not found")
        return Principal(role="user", user=user)

    if payload.role == "manager":
        if not payload.sub.startswith("manager:"):
            raise _unauthorized("Invalid token subject")
        manager_username = payload.sub.split(":", 1)[1]
        manager = db.get(RailwayManager, manager_username)
        if manager is None:
            raise _unauthorized("Manager not found")
        return Principal(role="manager", manager=manager)

    raise _unauthorized("Invalid token role")


def require_user(principal: Principal = Depends(get_current_principal)) -> Principal:
    if principal.role != "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return principal


def require_manager(principal: Principal = Depends(get_current_principal)) -> Principal:
    if principal.role != "manager":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return principal

