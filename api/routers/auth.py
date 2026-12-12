"""7.1 Auth & profile."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field as F
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import ApiError, check_password, current_user, hash_password, make_token, next_id, user_out
from ..db import get_db
from ..models import User

router = APIRouter(prefix="/api", tags=["auth"])


class RegisterIn(BaseModel):
    name: str = F(min_length=2, max_length=120)
    phone: str = F(min_length=6, max_length=30, examples=["+213555123456"])
    password: str = F(min_length=6, max_length=128)
    wilaya_code: int = 19
    lang: str = F(default="ar", pattern="^(ar|fr|en)$")


class LoginIn(BaseModel):
    phone: str
    password: str


class MePatch(BaseModel):
    name: str | None = F(default=None, min_length=2, max_length=120)
    lang: str | None = F(default=None, pattern="^(ar|fr|en)$")


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    """Farmers create their own account (role = farmer)."""
    if db.scalar(select(User).where(User.phone == body.phone)):
        raise ApiError(409, "PHONE_TAKEN", "An account already uses this phone number")
    u = User(id=next_id(db, User, "usr"), name=body.name, phone=body.phone, password_hash=hash_password(body.password),
             role="farmer", wilaya_code=body.wilaya_code, lang=body.lang)
    db.add(u)
    db.commit()
    return {"token": make_token(u), "user": user_out(u)}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.phone == body.phone))
    if u is None or not check_password(body.password, u.password_hash):
        raise ApiError(401, "INVALID_CREDENTIALS", "Wrong phone number or password")
    return {"token": make_token(u), "user": user_out(u)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.patch("/me")
def patch_me(body: MePatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    u = db.get(User, user.id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(u, k, v)
    db.commit()
    return user_out(u)


@router.get("/demo-accounts", tags=["auth"])
def demo_accounts(db: Session = Depends(get_db)):
    """Phones of the demo accounts of the loaded dataset (password: HASSAD_DEMO_PASSWORD, default demo1234).
    Set HASSAD_DEMO_ACCOUNTS=0 to hide them in a real deployment."""
    import os
    if os.environ.get("HASSAD_DEMO_ACCOUNTS", "1") != "1":
        return {}
    first = lambda roles: db.scalar(select(User.phone).where(User.role.in_(roles)).order_by(User.id).limit(1))
    return {"admin": first(["admin", "dispatcher"]), "farmer": first(["farmer"]), "driver": first(["combine_operator"])}
