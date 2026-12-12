"""Load a demo scenario into the database (wipes it first).

    python -m api.seed                       # data/scenarios/setif_2026_demo.json, with the scripted events
    python -m api.seed --no-events           # without storm + breakdown (add them live during the demo)
    python -m api.seed --if-empty            # only when the database has no users (used by Docker)
"""
from __future__ import annotations

import argparse
import os

from sqlalchemy import func, select

from engine.readiness import load_scenario
from engine.weather import use_normals

from . import db as dbm
from .core import hash_password
from .models import (Centre, Combine, Dataset, Event, Field, HarvestRequest, Technician, Truck, User)

DEMO_OFFICE = {"name": "Harvest office, wilaya of Setif (demo)", "phone": "+213 36 00 00 00 (demo)",
               "whatsapp": "+213 555 00 00 00 (demo)", "email": "moisson@setif.example.dz",
               "address": "Direction des services agricoles, Setif", "hours": "Every day 07:00-20:00 during the harvest",
               "note": "Demo contact details: replace them in Contacts (dispatcher) before real use."}
OWNER_NAMES = {"oaic": "OAIC", "agrodrive": "AgroDrive", "ccls": "CCLS", "private": "Private owner"}


def seed(scenario: str = "setif_2026_demo", with_events: bool = True, password: str | None = None) -> dict:
    password = password or os.environ.get("HASSAD_DEMO_PASSWORD", "demo1234")
    sc = load_scenario(scenario)
    dbm.Base.metadata.drop_all(dbm.engine)
    dbm.Base.metadata.create_all(dbm.engine)
    pw = hash_password(password)                     # one hash for all demo accounts (demo data only)
    with dbm.SessionLocal() as db:
        db.add_all([Dataset(key="communes", value=sc["communes"]), Dataset(key="weather", value=sc["weather"]),
                    Dataset(key="meta", value={"id": sc["id"], "name": sc.get("name"), "wilaya_code": sc["wilaya_code"],
                                               "wilaya_name": sc.get("wilaya_name", "Setif"), "season": sc.get("season")}),
                    Dataset(key="climate", value=sc.get("climate_normals") or {}),
                    Dataset(key="hidden", value=sc.get("hidden", {}))])      # for the simulator (step 9), never served
        db.add_all([User(id=u["id"], name=u["name"], phone=u["phone"], password_hash=pw, role=u["role"],
                         wilaya_code=u.get("wilaya_code", 19), lang=u.get("lang", "ar")) for u in sc["users"]])
        db.add_all([Field(id=f["id"], owner_id=f["owner_id"], name=f["name"], wilaya_code=f["wilaya_code"],
                          commune=f["commune"], lon=f["lon"], lat=f["lat"], area_ha=f["area_ha"], crop=f["crop"],
                          variety=f.get("variety"), sowing_date=f["sowing_date"], irrigated=f["irrigated"],
                          registered_at=f.get("registered_at", f["sowing_date"]),
                          extra={"potential_yield_t_ha": f.get("yield_t_per_ha")}) for f in sc["fields"]])
        db.add_all([HarvestRequest(id=r["id"], field_id=r["field_id"], farmer_id=r["farmer_id"], submitted_at=r["submitted_at"],
                                   status="predicted", timeline=[{"status": "submitted", "at": r["submitted_at"]},
                                                                 {"status": "predicted", "at": r["submitted_at"]}])
                    for r in sc["requests"]])
        db.add_all([Combine(id=c["id"], label=c["label"], owner_type=c["owner_type"],
                            owner_name=OWNER_NAMES.get(c["owner_type"], c["owner_type"]), home_wilaya_code=sc["wilaya_code"],
                            home_commune=c["home_commune"], lon=c["lon"], lat=c["lat"],
                            capacity_ha_per_day=c["capacity_ha_per_day"], grain_tank_t=c["grain_tank_t"],
                            status=c.get("status", "available"), operator_user_id=c.get("operator_user_id"))
                    for c in sc["combines"]])
        db.add_all([Truck(id=t["id"], plate=t["plate"], owner_type=t["owner_type"], capacity_t=t["capacity_t"],
                          lon=t["lon"], lat=t["lat"], status=t.get("status", "idle"), driver_user_id=t.get("driver_user_id"))
                    for t in sc["trucks"]])
        db.add_all([Centre(id=c["id"], name=c["name"], wilaya_code=c["wilaya_code"], commune=c.get("commune"),
                           lon=c["lon"], lat=c["lat"], bays=c["bays"], unload_minutes=c["unload_minutes"],
                           open_time=c["open_time"], close_time=c["close_time"], storage_capacity_t=c["storage_capacity_t"],
                           phone=f"{sc.get('centre_phone_prefix', '+213 36 00 00')} {i:02d} (demo)", email=f"{c['id']}@centres.example.dz",
                           address=f"{c.get('commune')}, wilaya de {sc.get('wilaya_name', 'Setif')}")
                    for i, c in enumerate(sc["centres"], start=1)])
        db.add(Dataset(key="contacts", value=sc.get("office") or DEMO_OFFICE))
        db.add_all([Technician(id=t["id"], user_id=t.get("user_id"), lon=t["lon"], lat=t["lat"],
                               work_start=t["work_start"], work_end=t["work_end"]) for t in sc["technicians"]])
        if with_events:
            for i, e in enumerate(sc.get("events", []), start=1):
                payload = {k: v for k, v in e.items() if k != "type"}
                if e["type"] == "storm_forecast":
                    payload.setdefault("severity", "high")
                db.add(Event(id=f"evt_{i:04d}", type=e["type"], at=f"{e['date']}T06:00:00+01:00", payload=payload,
                             created_by="usr_0001"))
        db.commit()
        use_normals(sc.get("climate_normals"))          # this wilaya's climate for the guesser
        counts = {m.__tablename__: db.scalar(select(func.count()).select_from(m))
                  for m in (User, Field, HarvestRequest, Combine, Truck, Centre, Technician, Event)}
    return counts


def main() -> None:
    ap = argparse.ArgumentParser(description="Load a demo scenario into the database (wipes it).")
    ap.add_argument("--scenario", default="setif_2026_demo")
    ap.add_argument("--no-events", action="store_true", help="skip the scripted storm + breakdown")
    ap.add_argument("--if-empty", action="store_true", help="do nothing if the database already has users")
    a = ap.parse_args()
    dbm.init_db()
    if a.if_empty:
        with dbm.SessionLocal() as db:
            if db.scalar(select(func.count()).select_from(User)):
                print("database already has data: seed skipped")
                return
    counts = seed(a.scenario, with_events=not a.no_events)
    print("seeded:", ", ".join(f"{k} {v}" for k, v in counts.items()))
    print("demo logins (password: $HASSAD_DEMO_PASSWORD or demo1234):")
    print("  dispatcher/admin  +213000000001")
    print("  farmer            +213000000002")
    print("  combine operator  see GET /api/admin/combines -> operator_user_id -> its phone")


if __name__ == "__main__":
    main()


def apply_climate(db) -> None:
    """At start: use the climate of the dataset that is in the database."""
    d = db.get(Dataset, "climate")
    use_normals(d.value if d and d.value else None)
