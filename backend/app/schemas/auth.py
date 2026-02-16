from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


Role = Literal["user", "manager"]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role


class AuthLoginRequest(BaseModel):
    identifier: str = Field(
        ...,
        description="User email (for user accounts) or manager username (for manager accounts).",
        min_length=1,
    )
    password: str = Field(..., min_length=1)


class AuthRegisterRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=200)
    age: int = Field(..., gt=0)
    mobile_no: str = Field(..., min_length=3, max_length=20)


class UserPublic(BaseModel):
    user_id: int
    username: str
    email_id: str
    age: int
    mobile_no: str
    role: Role = "user"


class ManagerPublic(BaseModel):
    manager_username: str
    role: Role = "manager"


class MeResponse(BaseModel):
    role: Role
    user: UserPublic | None = None
    manager: ManagerPublic | None = None

