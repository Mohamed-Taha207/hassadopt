"""7.2 Farmer: fields, harvest requests, notifications."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field as F
from sqlalchemy import select
from sqlalchemy.orm import Session

from engine.readiness import validate_field

from ..bridge import ACTIVE_REQUEST, dataset, field_out, nearest_commune, predict, prediction_out, settings
from ..core import ADMIN_ROLES, ApiError, current_user, next_id, not_found, now_iso, paginate, today
from ..db import get_db
from ..models import Centre, Combine, Field, HarvestRequest, Notification, User
from ..planner import field_slot, notify, published_plan

router = APIRouter(prefix="/api", tags=["farmer"])


class FieldIn(BaseModel):
    """Everything is checked by the platform's registration rules (sowing date is mandatory).
    Location: give `geometry` (GeoJSON Polygon), or `centroid` (GeoJSON Point), or `lon` + `lat`."""
    name: str | None = F(default=None, max_length=120)
    crop: str | None = F(default=None, examples=["durum_wheat"])
    variety: str | None = None
    sowing_date: str | None = F(default=None, examples=["2025-12-05"])
    irrigated: bool | None = None
    area_ha: float | None = None
    geometry: dict | None = None
    centroid: dict | None = None
    lon: float | None = None
    lat: float | None = None
    commune: str | None = None


def _location(body: dict) -> tuple[float | None, float | None]:
    c, g = body.get("centroid"), body.get("geometry")
    if c and c.get("type") == "Point":
        return tuple(c["coordinates"][:2])
    if g and g.get("type") == "Polygon" and g.get("coordinates"):
        ring = g["coordinates"][0][:-1] or g["coordinates"][0]
        return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
    return body.get("lon"), body.get("lat")


def _check(candidate: dict) -> None:
    errs = validate_field(candidate, today())
    if errs:
        items = [{"code": e.split(":")[0], "message": e.split(":", 1)[1].strip()} for e in errs]
        raise ApiError(422, items[0]["code"], items[0]["message"], {"errors": items})


def _own_field(db: Session, user: User, field_id: str) -> Field:
    f = db.get(Field, field_id)
    if f is None or (f.owner_id != user.id and user.role not in ADMIN_ROLES):
        raise not_found("Field", field_id)
    return f


def _apply(db: Session, f: Field, data: dict) -> None:
    if any(k in data for k in ("geometry", "centroid", "lon", "lat")):
        f.lon, f.lat = _location(data)
        if "geometry" in data:
            f.geometry = data["geometry"]
    for k in ("name", "crop", "variety", "sowing_date", "irrigated", "area_ha"):
        if k in data:
            setattr(f, k, data[k])
    communes = {c["name"] for c in dataset(db, "communes") or []}
    f.commune = data.get("commune") if data.get("commune") in communes else nearest_commune(db, f.lon, f.lat)


@router.get("/fields")
def list_fields(page: int = 1, page_size: int = 50, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Field).order_by(Field.id)
    if user.role not in ADMIN_ROLES:
        q = q.where(Field.owner_id == user.id)
    return paginate([field_out(f) for f in db.scalars(q).all()], page, page_size)


@router.post("/fields", status_code=201)
def create_field(body: FieldIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Register a field. Rejected (422) without a valid sowing date, crop, area, location in Algeria, irrigated yes/no."""
    data = body.model_dump(exclude_none=True)
    lon, lat = _location(data)
    _check({**data, "lon": lon, "lat": lat})
    f = Field(id=next_id(db, Field, "fld"), owner_id=user.id, name=data.get("name") or "", wilaya_code=user.wilaya_code,
              commune="", lon=lon, lat=lat, area_ha=0, crop="", sowing_date="", irrigated=False,
              registered_at=today().isoformat(), extra={})
    _apply(db, f, {**data, "lon": lon, "lat": lat})
    f.name = f.name or f"{f.commune} parcel"
    db.add(f)
    db.commit()
    return field_out(f)


@router.get("/fields/{field_id}")
def get_field(field_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return field_out(_own_field(db, user, field_id))


@router.patch("/fields/{field_id}")
def patch_field(field_id: str, body: FieldIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    f = _own_field(db, user, field_id)
    data = body.model_dump(exclude_unset=True)
    cur = {"crop": f.crop, "variety": f.variety, "sowing_date": f.sowing_date, "irrigated": f.irrigated,
           "area_ha": f.area_ha, "lon": f.lon, "lat": f.lat}
    lon, lat = _location(data) if any(k in data for k in ("geometry", "centroid", "lon", "lat")) else (f.lon, f.lat)
    _check({**cur, **data, "lon": lon, "lat": lat})
    _apply(db, f, data)
    db.commit()
    return field_out(f)


@router.delete("/fields/{field_id}", status_code=204)
def delete_field(field_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    f = _own_field(db, user, field_id)
    reqs = db.scalars(select(HarvestRequest).where(HarvestRequest.field_id == f.id)).all()
    if any(r.status in ("scheduled", "in_progress") for r in reqs):
        raise ApiError(409, "FIELD_IS_SCHEDULED", "This field is in a published harvest plan; cancel the request first")
    for r in reqs:
        db.delete(r)
    db.delete(f)
    db.commit()
    return Response(status_code=204)


@router.get("/fields/{field_id}/forecast")
def forecast(field_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The guesser's prediction (as of today) + the next 7 days of weather."""
    f = _own_field(db, user, field_id)
    w = dataset(db, "weather")
    start = today().isoformat()
    end = (today() + timedelta(days=6)).isoformat()
    days = [{"date": d, "tmax": w["tmax"][i], "tmin": w["tmin"][i], "precip_mm": w["precip"][i]}
            for i, d in enumerate(w["dates"]) if start <= d <= end]
    return {"field_id": f.id, "as_of": start, "prediction": prediction_out(predict(db, f)), "weather_7d": days}


# --- harvest requests -----------------------------------------------------------------------
class RequestIn(BaseModel):
    field_id: str
    notes: str | None = F(default=None, max_length=500)
    claimed_date: date | None = F(default=None, description="the day the farmer says the field is ready "
                                  "(optional). Much earlier than the guess -> proof required.")


def request_out(db: Session, r: HarvestRequest, plan=None) -> dict:
    f = db.get(Field, r.field_id)
    assignment = None
    if r.status in ("scheduled", "in_progress", "harvested", "delivered") and plan is not None and plan.body:
        assignment = field_slot(plan, r.field_id)
        if assignment:                                  # who to call: the combine operator and the centre
            c = db.get(Combine, assignment["combine_id"])
            op = db.get(User, c.operator_user_id) if c and c.operator_user_id else None
            ctr = db.get(Centre, assignment["centre_id"]) if assignment.get("centre_id") else None
            assignment = {**assignment, "operator_name": op.name if op else None, "operator_phone": op.phone if op else None,
                          "centre_phone": ctr.phone if ctr else None}
    return {"id": r.id, "field_id": r.field_id, "field_name": f.name if f else None, "crop": f.crop if f else None,
            "farmer_id": r.farmer_id, "submitted_at": r.submitted_at, "status": r.status, "notes": r.notes,
            "prediction": prediction_out(predict(db, f)) if f else None, "assignment": assignment,
            "claimed_date": r.claimed_date, "proof_status": r.proof_status, "proof_deadline": r.proof_deadline,
            "ripe_date_used": r.effective_ready or ((predict(db, f) or {}).get("ready_from") if f else None),
            "delivery": None, "timeline": r.timeline or []}


def _own_request(db: Session, user: User, request_id: str) -> HarvestRequest:
    r = db.get(HarvestRequest, request_id)
    if r is None or (r.farmer_id != user.id and user.role not in ADMIN_ROLES):
        raise not_found("Request", request_id)
    return r


@router.post("/requests", status_code=201)
def create_request(body: RequestIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    f = _own_field(db, user, body.field_id)
    active = db.scalar(select(HarvestRequest).where(HarvestRequest.field_id == f.id,
                                                    HarvestRequest.status.in_(ACTIVE_REQUEST)))
    if active:
        raise ApiError(409, "REQUEST_ALREADY_ACTIVE", f"Field {f.id} already has an active request ({active.id})")
    at = now_iso()
    r = HarvestRequest(id=next_id(db, HarvestRequest, "req"), field_id=f.id, farmer_id=f.owner_id, submitted_at=at,
                       status="predicted", notes=body.notes,
                       timeline=[{"status": "submitted", "at": at}, {"status": "predicted", "at": at}])
    if body.claimed_date:
        s = settings(db)
        claimed = body.claimed_date
        if claimed < today():
            raise ApiError(422, "CLAIMED_DATE_IN_PAST", "The claimed date cannot be before today")
        guess = date.fromisoformat(predict(db, f, s)["ready_from"])
        r.claimed_date = claimed.isoformat()
        if (guess - claimed).days > s["proof_threshold_days"]:
            r.proof_status = "required"
            r.proof_deadline = (today() + timedelta(days=s["proof_deadline_days"])).isoformat()
            r.timeline.append({"status": "proof_required", "at": at, "guess": guess.isoformat()})
            notify(db, f.owner_id, "proof_required", "Proof needed for your date",
                   f"{f.name}: you asked for {claimed.isoformat()}, but we expect the field ripe from {guess.isoformat()}. "
                   f"Send a GPS video or photo, a specialist report, or ask for a visit before {r.proof_deadline}.", f"req_{r.id}")
        else:
            r.proof_status, r.effective_ready = "auto_accepted", claimed.isoformat()
    db.add(r)
    db.commit()
    return request_out(db, r)


@router.get("/requests")
def list_requests(status: str | None = None, page: int = 1, page_size: int = 50,
                  user: User = Depends(current_user), db: Session = Depends(get_db)):
    """My requests (admin: all)."""
    q = select(HarvestRequest).order_by(HarvestRequest.id)
    if user.role not in ADMIN_ROLES:
        q = q.where(HarvestRequest.farmer_id == user.id)
    if status:
        q = q.where(HarvestRequest.status == status)
    plan = published_plan(db)
    return paginate([request_out(db, r, plan) for r in db.scalars(q).all()], page, page_size)


@router.get("/requests/{request_id}")
def get_request(request_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return request_out(db, _own_request(db, user, request_id), published_plan(db))


@router.post("/requests/{request_id}/cancel")
def cancel_request(request_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = _own_request(db, user, request_id)
    if r.status not in ("submitted", "predicted", "scheduled"):
        raise ApiError(409, "CANNOT_CANCEL", f"A request with status '{r.status}' cannot be cancelled")
    r.status = "cancelled"
    r.timeline = list(r.timeline or []) + [{"status": "cancelled", "at": now_iso()}]
    db.commit()
    return request_out(db, r)


# --- notifications --------------------------------------------------------------------------
@router.get("/notifications")
def notifications(page: int = 1, page_size: int = 50, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.at.desc(), Notification.id.desc())).all()
    out = paginate([{"id": n.id, "at": n.at, "type": n.type, "title": n.title, "body": n.body, "read": n.read}
                    for n in rows], page, page_size)
    out["unread"] = sum(1 for n in rows if not n.read)
    return out


@router.post("/notifications/read-all")
def read_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read.is_(False))).all():
        n.read = True
    db.commit()
    return {"unread": 0}


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise not_found("Notification", notification_id)
    n.read = True
    db.commit()
    return {"id": n.id, "read": True}
