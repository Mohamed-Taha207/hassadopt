"""Bridge between the database and the engine: builds the engine's scenario dict from the
tables, computes predictions with the current settings, and serializes rows for the API."""
from __future__ import annotations

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from engine.config import DEFAULT_SETTINGS, get_settings
from engine.readiness import predict_field

from .core import point, today
from .models import Centre, Combine, Dataset, Event, Field, HarvestRequest, Setting

ACTIVE_REQUEST = {"submitted", "predicted", "scheduled", "in_progress"}


def settings(db: Session) -> dict:
    overrides = {s.key: s.value for s in db.scalars(select(Setting)).all() if s.key in DEFAULT_SETTINGS}
    return get_settings(overrides)


def dataset(db: Session, key: str):
    row = db.get(Dataset, key)
    return row.value if row else None


def nearest_commune(db: Session, lon: float, lat: float) -> str | None:
    communes = dataset(db, "communes") or []
    if not communes:
        return None
    return min(communes, key=lambda c: math.hypot((c["lon"] - lon) * math.cos(math.radians(lat)), c["lat"] - lat))["name"]


# --- serializers ---------------------------------------------------------------------------
def field_engine(f: Field) -> dict:
    return {"id": f.id, "owner_id": f.owner_id, "name": f.name, "wilaya_code": f.wilaya_code, "commune": f.commune,
            "lon": f.lon, "lat": f.lat, "area_ha": f.area_ha, "crop": f.crop, "variety": f.variety,
            "sowing_date": f.sowing_date, "irrigated": f.irrigated, "registered_at": f.registered_at,
            "yield_t_per_ha": (f.extra or {}).get("potential_yield_t_ha")}     # None -> crop average


def field_out(f: Field) -> dict:
    return {"id": f.id, "owner_id": f.owner_id, "name": f.name, "wilaya_code": f.wilaya_code, "commune": f.commune,
            "geometry": f.geometry, "centroid": point(f.lon, f.lat), "area_ha": f.area_ha, "crop": f.crop,
            "variety": f.variety, "sowing_date": f.sowing_date, "irrigated": f.irrigated,
            "registered_at": f.registered_at}


def combine_out(c: Combine) -> dict:
    return {"id": c.id, "label": c.label, "owner_type": c.owner_type, "owner_name": c.owner_name,
            "home_wilaya_code": c.home_wilaya_code, "home_commune": c.home_commune, "position": point(c.lon, c.lat),
            "capacity_ha_per_day": c.capacity_ha_per_day, "grain_tank_t": c.grain_tank_t, "status": c.status,
            "operator_user_id": c.operator_user_id}


# --- predictions -----------------------------------------------------------------------------
_cache: dict = {}


def predict(db: Session, f: Field, s: dict | None = None) -> dict:
    """The guesser's prediction for one field, as of the platform's today (later days use climate normals)."""
    s = s or settings(db)
    key = (f.id, f.crop, f.variety, f.sowing_date, f.irrigated, f.area_ha, f.commune, today(), repr(sorted(s.items())))
    if key not in _cache:
        _cache[key] = predict_field(field_engine(f), dataset(db, "weather"), s, as_of=today())
    return _cache[key]


def prediction_out(p: dict) -> dict:
    keep = ("ready_from", "ready_to", "maturity_date", "harvestable_days", "expected_yield_t_ha", "expected_tonnes",
            "loss_rate_per_day", "confidence", "drivers")
    return {k: p[k] for k in keep if k in p}


# --- the engine's scenario, built from the database --------------------------------------------
def ripe_overrides(db: Session) -> dict[str, str]:
    """Fields whose ripe date is the farmer's own, proven or close enough to the guess (the real queue)."""
    return {r.field_id: r.effective_ready for r in db.scalars(select(HarvestRequest)).all()
            if r.status in ACTIVE_REQUEST and r.effective_ready}


def apply_overrides(preds: dict, overrides: dict[str, str]) -> dict:
    out = dict(preds)
    for fid, ripe in overrides.items():
        if fid in out:
            p = dict(out[fid])
            p["ready_from"] = ripe
            p["ready_to"] = max(p["ready_to"], ripe)
            out[fid] = p
    return out


def scenario_from_db(db: Session) -> dict:
    """Same shape as data/scenarios/*.json, limited to fields with an active harvest request."""
    reqs = [r for r in db.scalars(select(HarvestRequest)).all() if r.status in ACTIVE_REQUEST]
    wanted = {r.field_id for r in reqs}
    fields = [field_engine(f) for f in db.scalars(select(Field).order_by(Field.id)).all() if f.id in wanted]
    combines = [{"id": c.id, "label": c.label, "home_commune": c.home_commune, "lon": c.lon, "lat": c.lat,
                 "capacity_ha_per_day": c.capacity_ha_per_day} for c in db.scalars(select(Combine).order_by(Combine.id))]
    events = []
    for e in db.scalars(select(Event).order_by(Event.at)).all():
        p = e.payload or {}
        if e.type == "combine_breakdown" and p.get("combine_id"):
            events.append({"type": e.type, "combine_id": p["combine_id"], "date": p.get("date", e.at[:10]),
                           "repair_days": int(p.get("repair_days", 1))})
        elif e.type == "storm_forecast":
            events.append({"type": e.type, "date": p.get("date", e.at[:10]), "wilaya_codes": p.get("wilaya_codes", [19])})
    weather = dict(dataset(db, "weather"))
    storms = {e["date"] for e in events if e["type"] == "storm_forecast"}
    if storms:                                   # a forecast storm makes its day (and the next) too wet to harvest
        weather["precip"] = [max(p, 25.0) if d in storms else p for d, p in zip(weather["dates"], weather["precip"])]
    centres = [{"id": c.id, "name": c.name, "lon": c.lon, "lat": c.lat, "bays": c.bays, "unload_minutes": c.unload_minutes,
                "open_time": c.open_time, "close_time": c.close_time, "storage_capacity_t": c.storage_capacity_t}
               for c in db.scalars(select(Centre).order_by(Centre.id))]
    meta = dataset(db, "meta") or {}
    return {"centres": centres, "id": meta.get("id", "db"), "wilaya_code": meta.get("wilaya_code", 19), "communes": dataset(db, "communes"),
            "fields": fields, "requests": [{"field_id": r.field_id, "submitted_at": r.submitted_at} for r in reqs],
            "combines": combines, "events": events, "weather": weather}
