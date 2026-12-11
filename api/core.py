"""Shared pieces: error format, auth (JWT + password hashing), clock, ids, paging, GeoJSON."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import warnings
from datetime import date, datetime, timedelta, timezone

import jwt
from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import User

ALGIERS = timezone(timedelta(hours=1))
ADMIN_ROLES = {"admin", "dispatcher"}
DRIVER_ROLES = {"combine_operator", "truck_driver", "technician"}


# --- errors: {"error": {"code", "message", "details"}} ------------------------------------
class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: dict | None = None):
        self.status, self.code, self.message, self.details = status, code, message, details or {}


def not_found(what: str, id_: str) -> ApiError:
    return ApiError(404, "NOT_FOUND", f"{what} {id_} not found")


def not_yet(step: str) -> ApiError:
    return ApiError(501, "NOT_IMPLEMENTED_YET", f"This endpoint is part of the contract and arrives in {step}.",
                    {"available_in": step})


# --- clock: the platform's "today" (the demo season is June 2026) ---------------------------
def today() -> date:
    return date.fromisoformat(os.environ.get("HASSAD_TODAY", "2026-06-10"))


def now_iso() -> str:
    """Current time on the platform's day (real clock time, demo date)."""
    t = datetime.now(ALGIERS)
    d = today()
    return t.replace(year=d.year, month=d.month, day=d.day, microsecond=0).isoformat()


# --- ids -------------------------------------------------------------------------------------
def next_id(db: Session, model, prefix: str, width: int = 4) -> str:
    ids = db.scalars(select(model.id).where(model.id.like(f"{prefix}_%"))).all()
    nums = [int(i.split("_")[-1]) for i in ids if i.split("_")[-1].isdigit()]
    return f"{prefix}_{(max(nums) + 1 if nums else 1):0{width}d}"


# --- paging ------------------------------------------------------------------------------------
def paginate(items: list, page: int, page_size: int) -> dict:
    page, page_size = max(1, page), max(1, min(page_size, 500))
    start = (page - 1) * page_size
    return {"items": items[start:start + page_size], "total": len(items)}


def point(lon: float, lat: float) -> dict:
    return {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]}


# --- passwords + tokens -----------------------------------------------------------------------
PBKDF2_ROUNDS = 120_000


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def check_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, dk = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(rounds))
        return hmac.compare_digest(got, base64.b64decode(dk))
    except (ValueError, TypeError):
        return False


def _secret() -> str:
    s = os.environ.get("HASSAD_JWT_SECRET")
    if not s:
        warnings.warn("HASSAD_JWT_SECRET is not set: using a development secret (never in production)")
        s = "dev-only-secret-change-me"
    return s


def make_token(user: User) -> str:
    payload = {"sub": user.id, "role": user.role, "exp": datetime.now(timezone.utc) + timedelta(days=7)}
    return jwt.encode(payload, _secret(), algorithm="HS256")


def user_out(u: User) -> dict:
    return {"id": u.id, "name": u.name, "phone": u.phone, "role": u.role, "wilaya_code": u.wilaya_code, "lang": u.lang}


def current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "UNAUTHENTICATED", "Missing 'Authorization: Bearer <token>' header")
    try:
        payload = jwt.decode(authorization.split(" ", 1)[1], _secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise ApiError(401, "INVALID_TOKEN", "Token is invalid or expired")
    user = db.get(User, payload.get("sub"))
    if user is None:
        raise ApiError(401, "INVALID_TOKEN", "User no longer exists")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise ApiError(403, "FORBIDDEN", "Admin or dispatcher only")
    return user


def require_driver(user: User = Depends(current_user)) -> User:
    if user.role not in DRIVER_ROLES:
        raise ApiError(403, "FORBIDDEN", "Combine operators, truck drivers and technicians only")
    return user
