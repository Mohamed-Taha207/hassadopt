"""7.4-7.7 Admin: fleet & reference data, requests, settings, plans, events, live map.
Endpoints whose engine module is not built yet answer 501 NOT_IMPLEMENTED_YET (with the step)."""

import csv
import io
import json
from datetime import date

from fastapi import APIRouter, Body, Depends, File, Response, UploadFile
from pydantic import BaseModel, Field as F, create_model
from sqlalchemy import select
from sqlalchemy.orm import Session

from engine.config import DEFAULT_SETTINGS
from engine.crops import CROP_CODES
from engine.readiness import SCENARIO_DIR, validate_field

from .. import planner, simulations
from ..bridge import combine_out, nearest_commune, settings
from ..core import (ApiError, hash_password, next_id, not_found, not_yet, now_iso, paginate, point,
                    require_admin, today, user_out)
from ..db import get_db
from ..models import Centre, Combine, Dataset, Event, Field, HarvestRequest, Plan, Setting, Simulation, Technician, Truck, User
from .farmer import request_out

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

Point = dict   # GeoJSON {"type": "Point", "coordinates": [lon, lat]}


# --- fleet & reference data: one generic CRUD per resource ---------------------------------------
class CombineIn(BaseModel):
    label: str
    owner_type: str = F(examples=["oaic", "agrodrive", "ccls", "private"])
    owner_name: str | None = None
    home_wilaya_code: int = 19
    home_commune: str | None = None
    position: Point = F(examples=[{"type": "Point", "coordinates": [5.31, 36.19]}])
    capacity_ha_per_day: float = F(gt=0)
    grain_tank_t: float = F(default=5.0, gt=0)
    status: str = F(default="available", pattern="^(available|travelling|harvesting|idle_waiting_truck|broken)$")
    operator_user_id: str | None = None


class TruckIn(BaseModel):
    plate: str
    owner_type: str
    capacity_t: float = F(gt=0)
    position: Point
    status: str = F(default="idle", pattern="^(idle|to_pickup|loading|to_centre|queueing|unloading)$")
    driver_user_id: str | None = None


class CentreIn(BaseModel):
    name: str
    wilaya_code: int = 19
    commune: str | None = None
    position: Point
    bays: int = F(default=2, ge=1)
    unload_minutes: int = F(default=10, ge=1)
    open_time: str = F(default="07:00", pattern=r"^\d\d:\d\d$")
    close_time: str = F(default="20:00", pattern=r"^\d\d:\d\d$")
    storage_capacity_t: float = F(default=20000, ge=0)
    phone: str | None = None
    email: str | None = None
    address: str | None = None


class TechnicianIn(BaseModel):
    user_id: str | None = None
    base: Point
    work_start: str = F(default="07:00", pattern=r"^\d\d:\d\d$")
    work_end: str = F(default="18:00", pattern=r"^\d\d:\d\d$")


class UserIn(BaseModel):
    name: str
    phone: str
    password: str = F(min_length=6)
    role: str = F(pattern="^(farmer|combine_operator|truck_driver|technician|dispatcher|admin)$")
    wilaya_code: int = 19
    lang: str = F(default="ar", pattern="^(ar|fr|en)$")
    email: str | None = None


def _patch_model(model: type[BaseModel]) -> type[BaseModel]:
    """Same fields as `model`, all optional (for PATCH)."""
    return create_model(model.__name__.replace("In", "Patch"),
                        **{k: (v.annotation | None, None) for k, v in model.model_fields.items()})


def _xy(p: dict) -> tuple[float, float]:
    if not isinstance(p, dict) or p.get("type") != "Point" or len(p.get("coordinates", [])) < 2:
        raise ApiError(422, "VALIDATION_ERROR", "position must be a GeoJSON Point [lon, lat]")
    return float(p["coordinates"][0]), float(p["coordinates"][1])


def truck_out(t: Truck) -> dict:
    return {"id": t.id, "plate": t.plate, "owner_type": t.owner_type, "capacity_t": t.capacity_t,
            "position": point(t.lon, t.lat), "status": t.status, "driver_user_id": t.driver_user_id}


def centre_out(c: Centre) -> dict:
    return {"id": c.id, "name": c.name, "wilaya_code": c.wilaya_code, "commune": c.commune, "position": point(c.lon, c.lat),
            "bays": c.bays, "unload_minutes": c.unload_minutes, "open_time": c.open_time, "close_time": c.close_time,
            "storage_capacity_t": c.storage_capacity_t, "current_queue": 0, "phone": c.phone, "email": c.email,
            "address": c.address}


def technician_out(t: Technician) -> dict:
    return {"id": t.id, "user_id": t.user_id, "base": point(t.lon, t.lat), "work_start": t.work_start, "work_end": t.work_end}


def _to_row(db: Session, model, data: dict) -> dict:
    data = dict(data)
    for geo in ("position", "base"):
        if geo in data and data[geo] is not None:
            data["lon"], data["lat"] = _xy(data.pop(geo))
    if model is User and "password" in data:
        data["password_hash"] = hash_password(data.pop("password"))
    if model is Combine and not data.get("home_commune") and "lon" in data:
        data["home_commune"] = nearest_commune(db, data["lon"], data["lat"])
    return data


def crud(path: str, model, prefix: str, width: int, out, body_model: type[BaseModel]):
    patch_model = _patch_model(body_model)

    @router.get(path, name=f"list_{path.strip('/')}")
    def list_(page: int = 1, page_size: int = 50, db: Session = Depends(get_db)):
        return paginate([out(r) for r in db.scalars(select(model).order_by(model.id)).all()], page, page_size)

    @router.post(path, status_code=201, name=f"create_{path.strip('/')}")
    def create(body: body_model, db: Session = Depends(get_db)):
        data = _to_row(db, model, body.model_dump())
        if model is User and db.scalar(select(User).where(User.phone == data["phone"])):
            raise ApiError(409, "PHONE_TAKEN", "An account already uses this phone number")
        row = model(id=next_id(db, model, prefix, width), **data)
        db.add(row)
        db.commit()
        return out(row)

    @router.get(path + "/{item_id}", name=f"get_{path.strip('/')}")
    def get(item_id: str, db: Session = Depends(get_db)):
        row = db.get(model, item_id)
        if row is None:
            raise not_found(model.__name__, item_id)
        return out(row)

    @router.patch(path + "/{item_id}", name=f"patch_{path.strip('/')}")
    def patch(item_id: str, body: patch_model, db: Session = Depends(get_db)):
        row = db.get(model, item_id)
        if row is None:
            raise not_found(model.__name__, item_id)
        for k, v in _to_row(db, model, body.model_dump(exclude_unset=True)).items():
            setattr(row, k, v)
        db.commit()
        return out(row)

    @router.delete(path + "/{item_id}", status_code=204, name=f"delete_{path.strip('/')}")
    def delete(item_id: str, db: Session = Depends(get_db)):
        row = db.get(model, item_id)
        if row is None:
            raise not_found(model.__name__, item_id)
        db.delete(row)
        db.commit()
        return Response(status_code=204)


crud("/combines", Combine, "cmb", 3, combine_out, CombineIn)
crud("/trucks", Truck, "trk", 3, truck_out, TruckIn)
crud("/centres", Centre, "ctr", 2, centre_out, CentreIn)
crud("/technicians", Technician, "tec", 2, technician_out, TechnicianIn)
crud("/users", User, "usr", 4, user_out, UserIn)


# --- requests (all farmers) + import --------------------------------------------------------------
@router.get("/requests")
def admin_requests(wilaya_code: int | None = None, status: str | None = None, crop: str | None = None,
                   date_from: date | None = None, date_to: date | None = None, page: int = 1, page_size: int = 50,
                   db: Session = Depends(get_db)):
    """All requests, filtered. date_from/date_to filter on the submission day."""
    fields = {f.id: f for f in db.scalars(select(Field)).all()}
    plan = planner.published_plan(db)
    rows = []
    for r in db.scalars(select(HarvestRequest).order_by(HarvestRequest.id)).all():
        f = fields.get(r.field_id)
        if (status and r.status != status) or (crop and (f is None or f.crop != crop)) \
                or (wilaya_code and (f is None or f.wilaya_code != wilaya_code)) \
                or (date_from and r.submitted_at[:10] < date_from.isoformat()) \
                or (date_to and r.submitted_at[:10] > date_to.isoformat()):
            continue
        rows.append(r)
    total = len(rows)
    start = (max(1, page) - 1) * page_size
    return {"items": [request_out(db, r, plan) for r in rows[start:start + page_size]], "total": total}


IMPORT_COLUMNS = ["farmer_phone", "farmer_name", "field_name", "lon", "lat", "area_ha", "crop", "variety",
                  "sowing_date", "irrigated", "submitted_at"]


@router.post("/import/requests")
def import_requests(file: UploadFile = File(..., description="CSV with columns: " + ", ".join(IMPORT_COLUMNS)),
                    db: Session = Depends(get_db)):
    """Mock of a hassad.dz export: one row = one field + its harvest request. Rows breaking the
    registration rules (e.g. no sowing date) are rejected and listed; the others are created."""
    text = file.file.read().decode("utf-8-sig")
    created = {"users": 0, "fields": 0, "requests": 0}
    rejected = []
    for n, row in enumerate(csv.DictReader(io.StringIO(text)), start=2):
        try:
            cand = {"lon": float(row["lon"]), "lat": float(row["lat"]), "area_ha": float(row["area_ha"]),
                    "crop": (row.get("crop") or "").strip(), "sowing_date": (row.get("sowing_date") or "").strip() or None,
                    "irrigated": {"true": True, "yes": True, "1": True, "false": False, "no": False, "0": False}
                    .get((row.get("irrigated") or "").strip().lower())}
        except (KeyError, ValueError) as exc:
            rejected.append({"row": n, "errors": [f"VALIDATION_ERROR: {exc}"]})
            continue
        errs = validate_field(cand, today())
        if errs:
            rejected.append({"row": n, "errors": errs})
            continue
        phone = (row.get("farmer_phone") or "").strip()
        u = db.scalar(select(User).where(User.phone == phone))
        if u is None:
            u = User(id=next_id(db, User, "usr"), name=row.get("farmer_name") or phone, phone=phone,
                     password_hash="!imported (sets a password at first login)", role="farmer")
            db.add(u)
            db.flush()
            created["users"] += 1
        f = Field(id=next_id(db, Field, "fld"), owner_id=u.id, name=row.get("field_name") or "", wilaya_code=u.wilaya_code,
                  commune=nearest_commune(db, cand["lon"], cand["lat"]), lon=cand["lon"], lat=cand["lat"],
                  area_ha=cand["area_ha"], crop=cand["crop"], variety=row.get("variety") or None,
                  sowing_date=cand["sowing_date"], irrigated=cand["irrigated"], registered_at=today().isoformat(), extra={})
        f.name = f.name or f"{f.commune} parcel"
        db.add(f)
        db.flush()
        at = (row.get("submitted_at") or "").strip() or now_iso()
        db.add(HarvestRequest(id=next_id(db, HarvestRequest, "req"), field_id=f.id, farmer_id=u.id, submitted_at=at,
                              status="predicted", timeline=[{"status": "submitted", "at": at}, {"status": "predicted", "at": now_iso()}]))
        db.flush()
        created["fields"] += 1
        created["requests"] += 1
    db.commit()
    return {"created": created, "rejected": rejected}


# --- settings ---------------------------------------------------------------------------------------
@router.get("/settings")
def get_settings_(db: Session = Depends(get_db)):
    """Effective engine settings (defaults + calibration + changes made here)."""
    overrides = {s.key: s.value for s in db.scalars(select(Setting)).all()}
    return {"settings": settings(db), "changed": overrides, "crops": CROP_CODES}


@router.put("/settings")
def put_settings(changes: dict = Body(..., examples=[{"price_usd_per_t": 320, "guarantee_days_small": 4}]),
                 db: Session = Depends(get_db)):
    bad = {}
    for k, v in changes.items():
        if k not in DEFAULT_SETTINGS:
            bad[k] = "unknown setting"
        elif isinstance(DEFAULT_SETTINGS[k], (int, float)) and not isinstance(DEFAULT_SETTINGS[k], bool) \
                and not (isinstance(v, (int, float)) and not isinstance(v, bool)):
            bad[k] = "must be a number"
        elif isinstance(DEFAULT_SETTINGS[k], dict) and not isinstance(v, dict):
            bad[k] = "must be an object"
    if bad:
        raise ApiError(422, "VALIDATION_ERROR", "Some settings were rejected", {"settings": bad})
    for k, v in changes.items():
        db.merge(Setting(key=k, value=v))
    db.commit()
    return get_settings_(db)


# --- planning ----------------------------------------------------------------------------------------
class PlanIn(BaseModel):
    date_from: date | None = None
    date_to: date | None = None
    wilaya_codes: list[int] = [19]
    mode: str = F(default="optimized", pattern="^(optimized|baseline)$")
    time_limit_s: float | None = F(default=None, gt=0, le=1800, description="whole season; default: 6 s per 7-day window")
    replan: bool = F(default=False, description="re-plan the published plan from its current state (keeps what is "
                                                "done, freezes tomorrow, few changes)")
    reason: str | None = None


def _plan(db: Session, plan_id: str, ready: bool = False) -> Plan:
    p = db.get(Plan, plan_id)
    if p is None:
        raise not_found("Plan", plan_id)
    if ready and p.status != "done":
        raise ApiError(409, "PLAN_NOT_READY", f"Plan {plan_id} is {p.status}", {"status": p.status, "error": p.error})
    return p


@router.post("/plans", status_code=202)
def create_plan(body: PlanIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Starts a plan in the background (about 1-2 min for the optimizer, seconds for the baseline).
    Poll GET /api/admin/plans/{id} until status is done or failed."""
    if body.replan:
        p = planner.start_replan(db, body.reason or "manual re-plan", user.id)
        if p is None:
            raise ApiError(409, "NOTHING_TO_REPLAN", "Publish a plan first: a re-plan starts from the published plan")
        return {"plan_id": p.id, "status": "queued", "parent_plan_id": p.parent_plan_id}
    p = Plan(id=next_id(db, Plan, "pln"), created_at=now_iso(), created_by=user.id, mode=body.mode,
             scope={"wilaya_codes": body.wilaya_codes}, status="queued",
             params=json.loads(body.model_dump_json()))
    db.add(p)
    db.commit()
    planner.start(p.id)
    return {"plan_id": p.id, "status": "queued"}


@router.get("/plans")
def list_plans(page: int = 1, page_size: int = 50, db: Session = Depends(get_db)):
    rows = db.scalars(select(Plan).order_by(Plan.created_at.desc(), Plan.id.desc())).all()
    return paginate([planner.plan_out(p) for p in rows], page, page_size)


@router.get("/plans/{plan_id}")
def get_plan(plan_id: str, db: Session = Depends(get_db)):
    return planner.plan_out(_plan(db, plan_id))


@router.get("/plans/{plan_id}/combine-schedule")
def combine_schedule(plan_id: str, db: Session = Depends(get_db)):
    """Gantt data: each combine's jobs with clock times."""
    p = _plan(db, plan_id, ready=True)
    return {"plan_id": p.id, "combines": p.body["combine_schedule"]}


@router.get("/plans/{plan_id}/field-assignments")
def field_assignments(plan_id: str, db: Session = Depends(get_db)):
    """Per field: which combine(s), which day(s), how many ha."""
    p = _plan(db, plan_id, ready=True)
    return {"plan_id": p.id, "fields": p.body["field_assignments"]}


@router.get("/plans/{plan_id}/combine-locations")
def combine_locations(plan_id: str, db: Session = Depends(get_db)):
    """Per combine: the commune it works in, each day (for the map)."""
    p = _plan(db, plan_id, ready=True)
    return {"plan_id": p.id, "combines": p.body["combine_locations"]}


@router.post("/plans/{plan_id}/publish")
def publish_plan(plan_id: str, db: Session = Depends(get_db)):
    """Makes the plan official: requests become 'scheduled', farmers and operators get a notification."""
    return planner.publish(db, _plan(db, plan_id, ready=True))


@router.get("/plans/{plan_id}/truck-routes")
def truck_routes(plan_id: str):
    raise ApiError(501, "NOT_PLANNED", "Truck routing is not planned: enough trucks are assumed. "
                   "Each truckload's centre and unloading time are in /centre-slots.", {"see": "centre-slots"})


@router.get("/plans/{plan_id}/centre-slots")
def centre_slots(plan_id: str, date: str | None = None, db: Session = Depends(get_db)):
    """Slot board: per centre, each truckload's unloading appointment (bay, start, end), its field and wait.
    `date=YYYY-MM-DD` keeps one day."""
    p = _plan(db, plan_id, ready=True)
    slots = [x for x in p.body.get("centre_slots", []) if not date or x["start"][:10] == date]
    out = []
    for c in db.scalars(select(Centre).order_by(Centre.id)).all():
        mine = [x for x in slots if x["centre_id"] == c.id]
        out.append({"centre_id": c.id, "name": c.name, "bays": c.bays, "loads": len(mine),
                    "tonnes": round(sum(x["tonnes"] for x in mine), 1), "slots": mine})
    return {"plan_id": p.id, "date": date, "centres": out}


@router.get("/plans/{plan_id}/diff")
def plan_diff(plan_id: str, against: str | None = None, db: Session = Depends(get_db)):
    """What changed for each field: earlier, later, other combine, other centre, added, removed.
    `against` defaults to the plan this one was re-planned from."""
    p = _plan(db, plan_id, ready=True)
    other = against or p.parent_plan_id
    if not other:
        raise ApiError(422, "VALIDATION_ERROR", "Give ?against=<plan id> (this plan has no parent)")
    return planner.diff(_plan(db, other, ready=True), p)


class Move(BaseModel):
    field_id: str
    combine_id: str
    date: date


class OverrideIn(BaseModel):
    moves: list[Move] = F(min_length=1)
    reason: str | None = None


@router.post("/plans/{plan_id}/override", status_code=202)
def plan_override(plan_id: str, body: OverrideIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Force jobs (this combine works this field that day), then re-solve the rest -> a new plan to review."""
    parent = _plan(db, plan_id, ready=True)
    moves = [{"field_id": m.field_id, "combine_id": m.combine_id, "date": m.date.isoformat()} for m in body.moves]
    p = planner.start_replan(db, body.reason or "dispatcher override", user.id, moves=moves, parent=parent)
    return {"plan_id": p.id, "status": "queued", "parent_plan_id": parent.id}


# --- events -----------------------------------------------------------------------------------------
EVENT_TYPES = ("combine_breakdown", "combine_repaired", "storm_forecast", "centre_closed", "new_request",
               "truck_unavailable")


class EventIn(BaseModel):
    type: str = F(pattern="^(" + "|".join(EVENT_TYPES) + ")$")
    payload: dict = F(default_factory=dict, examples=[{"wilaya_codes": [19], "date": "2026-06-13", "severity": "high"}])


@router.post("/events", status_code=201)
def create_event(body: EventIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Recorded and used by the next plan run (a storm makes its day too wet to harvest; a breakdown
    removes the combine for `repair_days`). Automatic re-planning (replan_id) arrives in step 10."""
    p = dict(body.payload)
    if body.type in ("combine_breakdown", "combine_repaired"):
        c = db.get(Combine, p.get("combine_id", ""))
        if c is None:
            raise ApiError(422, "VALIDATION_ERROR", "payload.combine_id must be an existing combine")
        c.status = "broken" if body.type == "combine_breakdown" else "available"
        p.setdefault("date", today().isoformat())
        p.setdefault("repair_days", 1)
    if body.type == "storm_forecast" and "date" not in p:
        raise ApiError(422, "VALIDATION_ERROR", "payload.date is required for a storm forecast")
    e = Event(id=next_id(db, Event, "evt"), type=body.type, at=now_iso(), payload=p, created_by=user.id)
    db.add(e)
    db.commit()
    replan = None
    if settings(db)["replan_on_events"] and body.type in ("combine_breakdown", "combine_repaired", "storm_forecast",
                                                          "centre_closed"):
        replan = planner.start_replan(db, _reason(db, body.type, p), user.id)
        if replan:
            e.replan_id = replan.id
            db.commit()
    return {"event_id": e.id, "replan_id": replan.id if replan else None}


def _reason(db: Session, kind: str, p: dict) -> str:
    """The event in words, as farmers read it in their notification."""
    if kind in ("combine_breakdown", "combine_repaired"):
        c = db.get(Combine, p.get("combine_id", ""))
        name = c.label if c else p.get("combine_id")
        if kind == "combine_repaired":
            return f"{name} is repaired"
        return f"{name} broken down from {p.get('date')} for {p.get('repair_days', 1)} day(s)"
    if kind == "storm_forecast":
        return f"storm forecast on {p.get('date')}"
    if kind == "centre_closed":
        return f"collection centre {p.get('centre_id')} closed on {p.get('date')}"
    return kind.replace("_", " ")


@router.get("/events")
def list_events(page: int = 1, page_size: int = 50, db: Session = Depends(get_db)):
    rows = db.scalars(select(Event).order_by(Event.at.desc(), Event.id.desc())).all()
    return paginate([{"id": e.id, "type": e.type, "at": e.at, "payload": e.payload, "created_by": e.created_by,
                      "replan_id": e.replan_id} for e in rows], page, page_size)


# --- live map ---------------------------------------------------------------------------------------
@router.get("/live")
def live(db: Session = Depends(get_db)):
    """GeoJSON FeatureCollection of combines, trucks and centres (poll every 10 s)."""
    feats = []
    for c in db.scalars(select(Combine)).all():
        feats.append({"type": "Feature", "geometry": point(c.lon, c.lat),
                      "properties": {"kind": "combine", "id": c.id, "label": c.label, "status": c.status}})
    for t in db.scalars(select(Truck)).all():
        feats.append({"type": "Feature", "geometry": point(t.lon, t.lat),
                      "properties": {"kind": "truck", "id": t.id, "label": t.plate, "status": t.status}})
    for c in db.scalars(select(Centre)).all():
        feats.append({"type": "Feature", "geometry": point(c.lon, c.lat),
                      "properties": {"kind": "centre", "id": c.id, "label": c.name, "queue": 0}})
    return {"type": "FeatureCollection", "features": feats}


@router.get("/scenarios")
def scenarios(db: Session = Depends(get_db)):
    """Demo datasets (one per wilaya). 'current' marks the one loaded in the database."""
    meta = db.get(Dataset, "meta")
    current = meta.value.get("id") if meta else None
    out = []
    for path in sorted(SCENARIO_DIR.glob("*.json")):
        sc = json.loads(path.read_text(encoding="utf-8"))
        out.append({"id": sc["id"], "name": sc.get("name", sc["id"]), "wilaya": sc.get("wilaya_name", "Setif"),
                    "about": sc.get("about", "The original demo: 200 fields, 12 combines (2026-like shortage)."),
                    "current": sc["id"] == current,
                    "params": {"seed": sc.get("seed"), "wilaya_code": sc.get("wilaya_code"), "fields": len(sc["fields"]),
                               "area_ha": round(sum(f["area_ha"] for f in sc["fields"])), "combines": len(sc["combines"]),
                               "centres": len(sc["centres"]), "trucks": len(sc["trucks"])}})
    return out


@router.post("/scenarios/{scenario_id}/load")
def load_dataset(scenario_id: str, db: Session = Depends(get_db)):
    """Replace ALL data with this demo dataset (plans, requests, users... are wiped). Demo accounts keep the same
    password; the dispatcher stays usr_0001. Refused while a plan or simulation is running."""
    if not (SCENARIO_DIR / f"{scenario_id}.json").exists():
        raise not_found("Scenario", scenario_id)
    if planner._lock.locked():
        raise ApiError(409, "SOLVER_BUSY", "A plan or simulation is running: try again when it is done")
    db.close()                                   # release this request's transaction before the tables are dropped
    from ..seed import seed
    with planner._lock:
        counts = seed(scenario_id)
    return {"loaded": scenario_id, "counts": counts}


class SimulationIn(BaseModel):
    scenario_id: str | None = F(default=None, description="demo dataset; default: the one loaded in the database")
    policy: str = F(default="optimized", pattern="^(optimized|baseline)$", description="baseline = first come first served")
    seed: int = F(default=1, description="draws the hidden truth; use the same seed to compare policies")
    real_queue: bool = F(default=True, description="farmers' claims, proofs and replies (optimized only)")
    time_limit_s: float | None = F(default=None, gt=0, le=1800)


def sim_out(x: Simulation) -> dict:
    return {"id": x.id, "created_at": x.created_at, "scenario_id": x.scenario_id, "policy": x.policy, "seed": x.seed,
            "real_queue": x.params.get("real_queue"), "status": x.status, "progress": x.progress, "kpis": x.kpis,
            "time_s": x.params.get("time_s"), "error": x.error}


@router.post("/simulations", status_code=202)
def create_simulation(body: SimulationIn, db: Session = Depends(get_db)):
    """Replays the season against a hidden truth (true ripe days differ from the guesses). Optimized takes
    about 3 minutes, baseline seconds. Poll GET /simulations/{id}."""
    if body.scenario_id is None:
        meta = db.get(Dataset, "meta")
        body.scenario_id = meta.value.get("id") if meta else "setif_2026_demo"
    if not (SCENARIO_DIR / f"{body.scenario_id}.json").exists():
        raise not_found("Scenario", body.scenario_id)
    x = Simulation(id=next_id(db, Simulation, "sim"), created_at=now_iso(), scenario_id=body.scenario_id, policy=body.policy,
                   seed=body.seed, params={"real_queue": body.real_queue, "time_limit_s": body.time_limit_s}, status="queued")
    db.add(x)
    db.commit()
    simulations.start(x.id)
    return {"sim_id": x.id, "status": "queued"}


@router.get("/simulations")
def list_simulations(page: int = 1, page_size: int = 50, db: Session = Depends(get_db)):
    rows = db.scalars(select(Simulation).order_by(Simulation.created_at.desc(), Simulation.id.desc())).all()
    return paginate([sim_out(x) for x in rows], page, page_size)


@router.get("/simulations/{sim_id}")
def get_simulation(sim_id: str, db: Session = Depends(get_db)):
    x = db.get(Simulation, sim_id)
    if x is None:
        raise not_found("Simulation", sim_id)
    return sim_out(x)


@router.get("/simulations/{sim_id}/timeline")
def simulation_timeline(sim_id: str, db: Session = Depends(get_db)):
    """One frame per day: combines (commune, coordinates, status), fields (growing / ripe_waiting / harvesting /
    harvested), centres (loads, waiting minutes), harvested tonnes so far."""
    x = db.get(Simulation, sim_id)
    if x is None:
        raise not_found("Simulation", sim_id)
    if x.status != "done":
        raise ApiError(409, "SIMULATION_NOT_READY", f"Simulation {sim_id} is {x.status}")
    return {"sim_id": x.id, "frames": x.frames}


@router.get("/compare")
def compare(sim_a: str, sim_b: str, db: Session = Depends(get_db)):
    """Side by side: KPIs of two simulations and b - a."""
    a, b = db.get(Simulation, sim_a), db.get(Simulation, sim_b)
    if a is None or b is None:
        raise not_found("Simulation", sim_a if a is None else sim_b)
    if a.status != "done" or b.status != "done":
        raise ApiError(409, "SIMULATION_NOT_READY", "Both simulations must be done")
    keys = [k for k in a.kpis if isinstance(a.kpis[k], (int, float)) and isinstance(b.kpis.get(k), (int, float))]
    return {"a": sim_out(a), "b": sim_out(b), "delta": {k: round(b.kpis[k] - a.kpis[k], 2) for k in keys}}
