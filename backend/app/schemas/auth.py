"""Auth and user schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field

RoleType = Literal["admin", "manager", "sales_rep", "viewer"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: str
    role: RoleType
    manager_id: int | None = None
    is_active: bool
    is_demo: bool
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=200)
    role: RoleType = "sales_rep"
    manager_id: int | None = None


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    role: RoleType | None = None
    is_active: bool | None = None
    manager_id: int | None = None
