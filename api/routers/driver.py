"""7.3 Driver mode: combine operators (jobs from the published plan), truck drivers, technicians."""
from __future__ import annotations

import math

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field as F
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import ApiError, next_id, not_found, now_iso, point, require_driver, today
from ..db import get_db
from ..models import Combine, Event, Field, HarvestRequest, JobStatus, Technician, Truck, User
from .. import planner
from ..bridge import settings
from ..planner import published_plan

router = APIRouter(prefix="/api/my", tags=["driver"])


def _vehicle(db: Session, user: User):
    if user.role == "combine_operator":
        return db.scalar(select(Combine).where(Combine.operator_user_id == user.id))
    if user.role == "truck_driver":
        return db.scalar(select(Truck).where(Truck.driver_user_id == user.id))
    return db.scalar(select(Technician).where(Technician.user_id == user.id))


def _combine_stops(db: Session, plan, combine: Combine, day: str | None = None) -> list[dict]:
    fields = {f.id: f for f in db.scalars(select(Field)).all()}
    sched = next((c for c in plan.body["combine_schedule"] if c["combine_id"] == combine.id), {"items": []})
    stops, seq = [], {}
    for it in sched["items"]:
        if day and it["date"] != day:
            continue
        seq[it["date"]] = seq.get(it["date"], 0) + 1
        sid = f"stp_{plan.id}_{combine.id}_{it['date']}_{seq[it['date']]}"
        f = fields.get(it["field_id"])
        js = db.get(JobStatus, sid)
        stops.append({"stop_id": sid, "seq": seq[it["date"]], "type": "harvest", "field_id": it["field_id"],
                      "field_name": f.name if f else None, "location": point(f.lon, f.lat) if f else None,
                      "date": it["date"], "eta": it["start"], "start": it["start"], "end": it["end"],
                      "travel_in_minutes": it["travel_in_minutes"], "ha": it["ha"],
                      "expected_tonnes": it["expected_tonnes"], "status": js.status if js else "pending"})
    return stops


@router.get("/jobs")
def my_jobs(date: str | None = None, user: User = Depends(require_driver), db: Session = Depends(get_db)):
    """Ordered stops for my machine on a day (default: today). Truck and technician stops arrive in steps 8 and 11."""
    day = date or today().isoformat()
    v = _vehicle(db, user)
    plan = published_plan(db)
    if user.role == "combine_operator":
        vehicle = {"type": "combine", "id": v.id, "label": v.label, "capacity_ha_per_day": v.capacity_ha_per_day} if v else None
        stops = _combine_stops(db, plan, v, day) if (v and plan and plan.body) else []
    elif user.role == "truck_driver":
        vehicle = {"type": "truck", "id": v.id, "capacity_t": v.capacity_t} if v else None
        stops = []
    else:
        vehicle = {"type": "technician", "id": v.id} if v else None
        stops = []
    return {"date": day, "plan_id": plan.id if plan else None, "vehicle": vehicle, "stops": stops}


class StopStatusIn(BaseModel):
    status: str = F(pattern="^(started|done|issue)$")
    note: str | None = None
    tonnes: float | None = F(default=None, ge=0)


@router.post("/jobs/{stop_id}/status")
def stop_status(stop_id: str, body: StopStatusIn, user: User = Depends(require_driver), db: Session = Depends(get_db)):
    v = _vehicle(db, user)
    plan = published_plan(db)
    if user.role != "combine_operator" or v is None or plan is None:
        raise not_found("Stop", stop_id)
    stops = _combine_stops(db, plan, v)
    stop = next((s for s in stops if s["stop_id"] == stop_id), None)
    if stop is None:
        raise not_found("Stop", stop_id)
    at = now_iso()
    js = db.get(JobStatus, stop_id) or JobStatus(stop_id=stop_id, status=body.status, at=at)
    js.status, js.note, js.tonnes, js.at = body.status, body.note, body.tonnes, at
    db.merge(js)
    db.flush()
    req = db.scalar(select(HarvestRequest).where(HarvestRequest.field_id == stop["field_id"],
                                                 HarvestRequest.status.in_(("scheduled", "in_progress"))))
    if req is not None:
        all_stops = [s for c in db.scalars(select(Combine)).all() for s in _combine_stops(db, plan, c)
                     if s["field_id"] == stop["field_id"]]
        new = None
        if body.status == "started" and req.status == "scheduled":
            new = "in_progress"
        if body.status == "done" and all(s["status"] == "done" for s in all_stops):
            new = "harvested"
        if new:
            req.status = new
            req.timeline = list(req.timeline or []) + [{"status": new, "at": at}]
    v.status = "harvesting" if body.status == "started" else v.status
    db.commit()
    return {"stop_id": stop_id, "status": body.status, "at": at, "request_status": req.status if req else None}


class BreakdownIn(BaseModel):
    expected_repair_hours: float | None = F(default=None, gt=0)
    note: str | None = None


@router.post("/breakdown")
def breakdown(body: BreakdownIn, user: User = Depends(require_driver), db: Session = Depends(get_db)):
    """My combine is broken: recorded as an event; the next plan run takes it into account
    (automatic re-planning arrives in step 10)."""
    v = _vehicle(db, user)
    if user.role != "combine_operator" or v is None:
        raise ApiError(403, "FORBIDDEN", "Only a combine operator can report a combine breakdown")
    days = max(1, math.ceil((body.expected_repair_hours or 24) / 24))
    e = Event(id=next_id(db, Event, "evt"), type="combine_breakdown", at=now_iso(), created_by=user.id,
              payload={"combine_id": v.id, "date": today().isoformat(), "repair_days": days, "note": body.note})
    db.add(e)
    v.status = "broken"
    db.commit()
    replan = planner.start_replan(db, f"{v.label} broken ({days} day(s))", user.id) if settings(db)["replan_on_events"] else None
    if replan:
        e.replan_id = replan.id
        db.commit()
    return {"event_id": e.id, "replan_id": replan.id if replan else None}


class PositionIn(BaseModel):
    lon: float = F(ge=-180, le=180)
    lat: float = F(ge=-90, le=90)


@router.post("/position")
def position(body: PositionIn, user: User = Depends(require_driver), db: Session = Depends(get_db)):
    v = _vehicle(db, user)
    if v is None:
        raise ApiError(404, "NO_VEHICLE", "No machine is linked to this account")
    v.lon, v.lat = body.lon, body.lat
    db.commit()
    return {"ok": True, "position": point(v.lon, v.lat)}
