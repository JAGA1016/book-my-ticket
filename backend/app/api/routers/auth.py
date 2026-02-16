from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_current_principal
from app.db.deps import get_db
from app.models.railway_manager import RailwayManager
from app.models.user import User
from app.schemas.auth import (
    AuthLoginRequest,
    AuthRegisterRequest,
    ManagerPublic,
    MeResponse,
    TokenResponse,
    UserPublic,
)
from app.security.jwt import create_access_token
from app.security.password import hash_password, should_upgrade_hash, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: AuthRegisterRequest,
    db: Session = Depends(get_db),
) -> UserPublic:
    existing = db.execute(select(User).where(User.email_id == str(payload.email))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user = User(
        username=payload.username,
        email_id=str(payload.email),
        password=hash_password(payload.password),
        age=payload.age,
        mobile_no=payload.mobile_no,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return UserPublic(
        user_id=user.user_id,
        username=user.username,
        email_id=user.email_id,
        age=user.age,
        mobile_no=user.mobile_no,
        role="user",
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: AuthLoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    identifier = payload.identifier.strip()

    user: User | None = db.execute(select(User).where(User.email_id == identifier)).scalar_one_or_none()
    if user is not None:
        if not verify_password(payload.password, user.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if should_upgrade_hash(user.password):
            user.password = hash_password(payload.password)
            db.add(user)
            db.commit()

        token = create_access_token(subject=f"user:{user.user_id}", role="user")
        return TokenResponse(access_token=token, role="user")

    manager: RailwayManager | None = db.get(RailwayManager, identifier)
    if manager is not None:
        if not verify_password(payload.password, manager.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if should_upgrade_hash(manager.password):
            manager.password = hash_password(payload.password)
            db.add(manager)
            db.commit()

        token = create_access_token(subject=f"manager:{manager.manager_username}", role="manager")
        return TokenResponse(access_token=token, role="manager")

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.get("/me", response_model=MeResponse)
def me(principal: Principal = Depends(get_current_principal)) -> MeResponse:
    if principal.role == "user" and principal.user is not None:
        u = principal.user
        return MeResponse(
            role="user",
            user=UserPublic(
                user_id=u.user_id,
                username=u.username,
                email_id=u.email_id,
                age=u.age,
                mobile_no=u.mobile_no,
                role="user",
            ),
            manager=None,
        )

    if principal.role == "manager" and principal.manager is not None:
        m = principal.manager
        return MeResponse(
            role="manager",
            user=None,
            manager=ManagerPublic(manager_username=m.manager_username, role="manager"),
        )

    raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Invalid principal")

