"""Runs plans in the background (a plan takes about 1-2 minutes) and publishes them."""
from __future__ import annotations

import threading
import traceback
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from engine.allocator import plan_optimized
from engine.baseline import plan_baseline
from engine.plan import to_plan_json
from engine.planning import build_problem
from engine.readiness import predict_all

from . import db as dbm
from .bridge import ACTIVE_REQUEST, settings, scenario_from_db
from .core import now_iso, today
from .models import Combine, Field, HarvestRequest, Notification, Plan, User

_lock = threading.Lock()          # one solver at a time: it already uses all CPU cores


def run_plan(plan_id: str) -> None:
    """Worker: build the scenario from the database, predict, allocate, store the result."""
    with _lock:
        db: Session = dbm.SessionLocal()
        plan = db.get(Plan, plan_id)
        try:
            plan.status = "running"
            db.commit()
            s = settings(db)
            sc = scenario_from_db(db)
            if not sc["fields"]:
                raise ValueError("No field has an active harvest request")
            preds = predict_all(sc["fields"], sc["weather"], s, as_of=today())
            p = plan.params
            d_from = date.fromisoformat(p["date_from"]) if p.get("date_from") else None
            d_to = date.fromisoformat(p["date_to"]) if p.get("date_to") else None
            prob = build_problem(sc, preds, s, date_from=d_from, date_to=d_to)
            if plan.mode == "baseline":
                res = plan_baseline(prob)
            else:
                res = plan_optimized(prob, time_limit_s=p.get("time_limit_s") or s["solver_time_limit_s"])
            out = to_plan_json(prob, res, sc)
            plan.horizon_from, plan.horizon_to = out["horizon"]["from"], out["horizon"]["to"]
            plan.solver, plan.kpis = out["solver"], out["kpis"]
            plan.body = {k: out[k] for k in ("combine_schedule", "field_assignments", "combine_locations")}
            plan.status = "done"
        except Exception as exc:                       # the error is stored and shown by GET /plans/{id}
            plan.status, plan.error = "failed", f"{type(exc).__name__}: {exc}"
            traceback.print_exc()
        finally:
            db.commit()
            db.close()


def start(plan_id: str, wait: bool = False) -> None:
    t = threading.Thread(target=run_plan, args=(plan_id,), daemon=True)
    t.start()
    if wait:
        t.join()


def plan_out(p: Plan) -> dict:
    return {"id": p.id, "created_at": p.created_at, "created_by": p.created_by, "mode": p.mode,
            "horizon": {"from": p.horizon_from, "to": p.horizon_to}, "scope": p.scope, "status": p.status,
            "solver": p.solver, "published": p.published, "parent_plan_id": p.parent_plan_id,
            "kpis": p.kpis, "error": p.error}


def published_plan(db: Session) -> Plan | None:
    return db.scalars(select(Plan).where(Plan.published.is_(True)).order_by(Plan.created_at.desc())).first()


def field_slot(plan: Plan, field_id: str) -> dict | None:
    """The assignment a farmer sees: which combine, which day, from when to when."""
    items = [(c, it) for c in plan.body["combine_schedule"] for it in c["items"] if it["field_id"] == field_id]
    if not items:
        return None
    items.sort(key=lambda ci: ci[1]["start"])
    first, last = items[0], items[-1]
    return {"plan_id": plan.id, "combine_id": first[0]["combine_id"], "combine_label": first[0]["label"],
            "combine_ids": sorted({c["combine_id"] for c, _ in items}),
            "date": first[1]["date"], "start": first[1]["start"], "end": last[1]["end"],
            "centre_id": None, "centre_name": None}          # centres: step 8 (truck dispatcher)


def publish(db: Session, plan: Plan) -> dict:
    """Make a plan the official one: requests become 'scheduled', farmers and operators are notified."""
    for other in db.scalars(select(Plan).where(Plan.published.is_(True))).all():
        other.published = False
    plan.published = True
    at = now_iso()
    labels = {c.id: c.label for c in db.scalars(select(Combine)).all()}
    fields = {f.id: f for f in db.scalars(select(Field)).all()}
    notified, scheduled = 0, 0
    for r in db.scalars(select(HarvestRequest)).all():
        if r.status not in ACTIVE_REQUEST:
            continue
        slot = field_slot(plan, r.field_id)
        if slot is None:
            continue
        if r.status in ("submitted", "predicted", "scheduled"):
            r.status = "scheduled"
            r.timeline = list(r.timeline or []) + [{"status": "scheduled", "at": at, "plan_id": plan.id}]
            scheduled += 1
        f = fields.get(r.field_id)
        db.add(Notification(id=f"ntf_{plan.id}_{r.id}", user_id=r.farmer_id, at=at, type="harvest_scheduled",
                            title="Harvest scheduled",
                            body=f"{f.name if f else r.field_id}: harvest on {slot['date']} from {slot['start'][11:16]} "
                                 f"by {labels.get(slot['combine_id'], slot['combine_id'])}."))
        notified += 1
    for c in db.scalars(select(Combine)).all():
        if c.operator_user_id and db.get(User, c.operator_user_id):
            n = sum(len(x["items"]) for x in plan.body["combine_schedule"] if x["combine_id"] == c.id)
            db.add(Notification(id=f"ntf_{plan.id}_{c.id}", user_id=c.operator_user_id, at=at, type="jobs_published",
                                title="New work plan", body=f"{c.label}: {n} jobs in the published plan {plan.id}."))
    db.commit()
    return {"plan_id": plan.id, "published": True, "requests_scheduled": scheduled, "farmers_notified": notified}
