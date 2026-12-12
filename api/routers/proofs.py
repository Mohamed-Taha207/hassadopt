"""The real queue: proof for a claimed harvest date (GPS video or photo, specialist report, or visit).

A farmer can claim the date his field is ready. When the claim is more than `proof_threshold_days`
earlier than the guess, the request waits for proof. Videos and photos are checked automatically
(GPS points on the field, taken recently), then a reviewer accepts or rejects. An accepted claim
replaces the guessed ripe date in the next plans.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field as F
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..bridge import settings
from ..core import (ADMIN_ROLES, ApiError, current_user, next_id, not_found, now_iso, paginate, require_admin,
                    today)
from ..db import ROOT, get_db
from ..models import Field, HarvestRequest, Proof, User
from ..planner import notify

router = APIRouter(tags=["proofs"])
UPLOAD_DIR = Path(os.environ.get("HASSAD_UPLOAD_DIR", ROOT / "data" / "uploads" / "proofs"))
KIND_TYPES = {"video": ("video/",), "photo": ("image/",), "report": ("application/pdf", "image/")}


def expire_overdue(db: Session) -> int:
    """Requests whose proof did not arrive in time keep the guessed date."""
    n = 0
    for r in db.scalars(select(HarvestRequest).where(HarvestRequest.proof_status == "required")).all():
        if r.proof_deadline and r.proof_deadline < today().isoformat():
            r.proof_status = "expired"
            r.timeline = list(r.timeline or []) + [{"status": "proof_expired", "at": now_iso()}]
            notify(db, r.farmer_id, "proof_expired", "Proof not received",
                   f"No proof arrived for request {r.id} by {r.proof_deadline}: the guessed ripe date is kept.", f"exp_{r.id}")
            n += 1
    if n:
        db.commit()
    return n


def _distance_m(lon1, lat1, lon2, lat2) -> float:
    kx = 111_320 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot((lon1 - lon2) * kx, (lat1 - lat2) * 110_540)


def gps_checks(field: Field, track: list[dict], captured_at: str | None, s: dict) -> dict:
    """Automatic checks: enough GPS points, most of them on the field, taken recently."""
    radius = math.sqrt(field.area_ha * 10_000 / math.pi) + 150          # field as a disc + 150 m margin
    inside = [p for p in track if _distance_m(p["lon"], p["lat"], field.lon, field.lat) <= radius]
    share = len(inside) / len(track) if track else 0.0
    age_h = None
    if captured_at:
        try:
            t = datetime.fromisoformat(captured_at.replace("Z", "+00:00"))
            age_h = (datetime.now(timezone.utc) - (t if t.tzinfo else t.replace(tzinfo=timezone.utc))).total_seconds() / 3600
        except ValueError:
            age_h = None
    out = {"gps_points": len(track), "inside_share": round(share, 2), "field_radius_m": round(radius),
           "age_hours": round(age_h, 1) if age_h is not None else None}
    out["gps_ok"] = len(track) >= s["proof_min_gps_points"] and share >= s["proof_gps_inside_share"]
    out["recent_ok"] = age_h is not None and -1 <= age_h <= s["proof_max_age_hours"]
    return out


def proof_out(p: Proof, db: Session | None = None) -> dict:
    out = {"id": p.id, "request_id": p.request_id, "field_id": p.field_id, "farmer_id": p.farmer_id, "kind": p.kind,
           "reason": p.reason, "file_name": p.file_name, "content_type": p.content_type, "size_bytes": p.size_bytes,
           "has_file": bool(p.file_path), "captured_at": p.captured_at, "submitted_at": p.submitted_at,
           "gps_points": len(p.gps_track or []), "checks": p.checks, "status": p.status, "reviewer_id": p.reviewer_id,
           "decided_at": p.decided_at, "note": p.note, "ripe_date": p.ripe_date}
    if db is not None:
        r, f = db.get(HarvestRequest, p.request_id), db.get(Field, p.field_id)
        u = db.get(User, p.farmer_id)
        out.update({"claimed_date": r.claimed_date if r else None, "field_name": f.name if f else None,
                    "field_location": {"type": "Point", "coordinates": [f.lon, f.lat]} if f else None,
                    "farmer_name": u.name if u else None, "farmer_phone": u.phone if u else None,
                    "farmer_rejections": u.proof_rejections if u else None})
    return out


def _own_request(db: Session, user: User, request_id: str) -> HarvestRequest:
    r = db.get(HarvestRequest, request_id)
    if r is None or (r.farmer_id != user.id and user.role not in ADMIN_ROLES):
        raise not_found("Request", request_id)
    return r


def _admins(db: Session) -> list[User]:
    return db.scalars(select(User).where(User.role.in_(ADMIN_ROLES))).all()


@router.post("/api/requests/{request_id}/proofs", status_code=201)
def upload_proof(request_id: str, kind: str = Form(..., description="video | photo | report"),
                 file: UploadFile = File(...), gps_track: str = Form("[]", description='[{"lat":..,"lon":..,"t":"ISO"}]'),
                 captured_at: str | None = Form(None), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Send proof for a claimed date. Videos/photos must be taken in the app with GPS on the field, recently."""
    s = settings(db)
    r = _own_request(db, user, request_id)
    if r.proof_status not in ("required", "rejected"):
        raise ApiError(409, "NO_PROOF_NEEDED", f"Request {r.id} does not wait for a proof (status: {r.proof_status})")
    farmer = db.get(User, r.farmer_id)
    if farmer.proof_rejections >= s["visit_after_rejections"]:
        raise ApiError(409, "VISIT_REQUIRED", "After rejected proofs, only a visit is accepted: ask for a visit")
    if kind not in KIND_TYPES:
        raise ApiError(422, "PROOF_KIND_INVALID", "kind must be video, photo or report")
    ctype = file.content_type or ""
    if not ctype.startswith(KIND_TYPES[kind]):
        raise ApiError(422, "FILE_TYPE_INVALID", f"A {kind} proof cannot be a '{ctype}' file")
    try:
        track = json.loads(gps_track or "[]")
        track = [{"lat": float(p["lat"]), "lon": float(p["lon"]), "t": p.get("t")} for p in track]
    except (ValueError, KeyError, TypeError):
        raise ApiError(422, "GPS_TRACK_INVALID", "gps_track must be a JSON list of {lat, lon, t}")
    f = db.get(Field, r.field_id)
    checks = {}
    if kind in ("video", "photo"):
        checks = gps_checks(f, track, captured_at, s)
        failed = [k for k in ("gps_ok", "recent_ok") if not checks[k]]
        if failed:
            why = {"gps_ok": "the GPS points are not on the registered field",
                   "recent_ok": f"it was not taken in the last {s['proof_max_age_hours']} hours"}
            raise ApiError(422, "PROOF_CHECK_FAILED", "Proof refused: " + "; ".join(why[k] for k in failed), {"checks": checks})
    pid = next_id(db, Proof, "prf")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "").suffix.lower()[:8] or {"video": ".mp4", "photo": ".jpg", "report": ".pdf"}[kind]
    path, size, limit = UPLOAD_DIR / f"{pid}{ext}", 0, s["proof_max_mb"] * 1024 * 1024
    with path.open("wb") as out:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                out.close()
                path.unlink(missing_ok=True)
                raise ApiError(413, "FILE_TOO_LARGE", f"Proof files are limited to {s['proof_max_mb']} MB")
            out.write(chunk)
    checks["size_mb"] = round(size / 1024 / 1024, 2)
    p = Proof(id=pid, request_id=r.id, field_id=r.field_id, farmer_id=r.farmer_id, kind=kind, file_path=str(path),
              file_name=file.filename, content_type=ctype, size_bytes=size, gps_track=track, captured_at=captured_at,
              submitted_at=now_iso(), checks=checks, status="pending", reason="claim")
    db.add(p)
    r.proof_status = "submitted"
    r.timeline = list(r.timeline or []) + [{"status": "proof_submitted", "at": now_iso(), "proof_id": pid}]
    for a in _admins(db):
        notify(db, a.id, "proof_to_review", "Proof to review", f"{f.name}: {kind} for a claimed date of {r.claimed_date}.", f"{pid}_{a.id}")
    db.commit()
    return proof_out(p)


@router.post("/api/requests/{request_id}/visit", status_code=201)
def ask_visit(request_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Ask a technician to come and confirm the field is ready."""
    r = _own_request(db, user, request_id)
    if r.proof_status not in ("required", "rejected", "expired"):
        raise ApiError(409, "NO_PROOF_NEEDED", f"Request {r.id} does not wait for a proof (status: {r.proof_status})")
    pid = next_id(db, Proof, "prf")
    p = Proof(id=pid, request_id=r.id, field_id=r.field_id, farmer_id=r.farmer_id, kind="visit", submitted_at=now_iso(),
              checks={}, status="pending", reason="claim")
    db.add(p)
    r.proof_status = "submitted"
    r.timeline = list(r.timeline or []) + [{"status": "visit_requested", "at": now_iso(), "proof_id": pid}]
    for a in _admins(db):
        notify(db, a.id, "visit_to_plan", "Visit requested", f"Request {r.id} ({r.claimed_date}): the farmer asks for a visit.", f"{pid}_{a.id}")
    db.commit()
    return proof_out(p)


@router.get("/api/requests/{request_id}/proofs")
def request_proofs(request_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = _own_request(db, user, request_id)
    return {"items": [proof_out(p) for p in db.scalars(select(Proof).where(Proof.request_id == r.id).order_by(Proof.id))]}


# --- review (dispatcher) ------------------------------------------------------------------------
@router.get("/api/admin/proofs", dependencies=[Depends(require_admin)])
def list_proofs(status: str | None = "pending", page: int = 1, page_size: int = 50, db: Session = Depends(get_db)):
    expire_overdue(db)
    q = select(Proof).order_by(Proof.submitted_at.desc(), Proof.id.desc())
    if status:
        q = q.where(Proof.status == status)
    return paginate([proof_out(p, db) for p in db.scalars(q).all()], page, page_size)


@router.get("/api/admin/proofs/{proof_id}/file", dependencies=[Depends(require_admin)])
def proof_file(proof_id: str, db: Session = Depends(get_db)):
    p = db.get(Proof, proof_id)
    if p is None or not p.file_path or not Path(p.file_path).exists():
        raise not_found("Proof file", proof_id)
    return FileResponse(p.file_path, media_type=p.content_type, filename=p.file_name)


class DecisionIn(BaseModel):
    decision: str = F(pattern="^(accept|reject)$")
    ripe_date: str | None = F(default=None, description="the date the field counts as ripe (default: the claimed date)")
    note: str | None = None


@router.post("/api/admin/proofs/{proof_id}/decision")
def decide(proof_id: str, body: DecisionIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Accept: the claimed (or given) date replaces the guess in the next plans. Reject: the guess is kept."""
    s = settings(db)
    p = db.get(Proof, proof_id)
    if p is None:
        raise not_found("Proof", proof_id)
    if p.status != "pending":
        raise ApiError(409, "ALREADY_DECIDED", f"Proof {p.id} is already {p.status}")
    r, farmer = db.get(HarvestRequest, p.request_id), db.get(User, p.farmer_id)
    f = db.get(Field, p.field_id)
    at = now_iso()
    p.status, p.reviewer_id, p.decided_at, p.note = ("accepted" if body.decision == "accept" else "rejected"), user.id, at, body.note
    if body.decision == "accept":
        ripe = body.ripe_date or r.claimed_date
        p.ripe_date = ripe
        if p.reason != "spot_check":
            r.proof_status, r.effective_ready = "verified", ripe
            r.timeline = list(r.timeline or []) + [{"status": "proof_verified", "at": at, "ripe_date": ripe}]
            notify(db, r.farmer_id, "proof_accepted", "Proof accepted",
                   f"{f.name}: your field counts as ripe from {ripe}. The next plan will use this date.", f"acc_{p.id}")
            # random spot check: some accepted videos/photos are also checked by a visit
            pick = int(hashlib.sha256(p.id.encode()).hexdigest(), 16) % 1000 / 1000
            if p.kind in ("video", "photo") and pick < s["proof_spot_check_share"]:
                db.add(Proof(id=next_id(db, Proof, "prf"), request_id=r.id, field_id=r.field_id, farmer_id=r.farmer_id,
                             kind="visit", submitted_at=at, checks={}, status="pending", reason="spot_check"))
    else:
        if p.reason == "spot_check" or r.proof_status in ("submitted", "verified"):
            r.proof_status, r.effective_ready = "rejected", None
            r.timeline = list(r.timeline or []) + [{"status": "proof_rejected", "at": at}]
        farmer.proof_rejections += 1
        extra = (" From now on, only a visit is accepted." if farmer.proof_rejections >= s["visit_after_rejections"] else "")
        notify(db, r.farmer_id, "proof_rejected", "Proof rejected",
               f"{f.name}: the proof was not accepted{(': ' + body.note) if body.note else ''}. "
               f"The guessed ripe date is kept.{extra}", f"rej_{p.id}")
    db.commit()
    return proof_out(p, db)
