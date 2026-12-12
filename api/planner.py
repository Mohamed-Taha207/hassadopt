"""Runs plans and re-plans in the background (a season plan takes 1-3 minutes) and publishes them."""
from __future__ import annotations

import threading
import traceback
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from engine.allocator import plan_optimized
from engine.baseline import plan_baseline
from engine.plan import to_plan_json
from engine.planning import build_problem
from engine.readiness import predict_all

from . import db as dbm
from .bridge import ACTIVE_REQUEST, apply_overrides, ripe_overrides, settings, scenario_from_db
from .core import next_id, now_iso, today
from .models import Combine, Field, HarvestRequest, Notification, Plan, User

_lock = threading.Lock()          # one solver at a time: it already uses all CPU cores


def run_plan(plan_id: str) -> None:
    """Worker: build the scenario from the database, predict, allocate, store the result.
    A re-plan (params.replan) starts from the current state of its parent plan: it keeps what is done,
    freezes the next `replan_freeze_days` days unless an event makes a job impossible, and prefers the
    parent's choices when they are as good (stability goal)."""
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
            from .routers.proofs import expire_overdue          # late import: the router imports this module
            expire_overdue(db)
            preds = apply_overrides(predict_all(sc["fields"], sc["weather"], s, as_of=today()), ripe_overrides(db))
            p = plan.params
            parent = db.get(Plan, plan.parent_plan_id) if plan.parent_plan_id else None
            if p.get("replan") and parent and parent.body:
                res, prob = _replan(db, plan, parent, sc, preds, s)
            else:
                d_from = date.fromisoformat(p["date_from"]) if p.get("date_from") else None
                d_to = date.fromisoformat(p["date_to"]) if p.get("date_to") else None
                prob = build_problem(sc, preds, s, date_from=d_from, date_to=d_to)
                res = plan_baseline(prob) if plan.mode == "baseline" else plan_optimized(prob, time_limit_s=p.get("time_limit_s"))
            out = to_plan_json(prob, res, sc)
            plan.horizon_from, plan.horizon_to = out["horizon"]["from"], out["horizon"]["to"]
            plan.kpis = out["kpis"]
            plan.body = {k: out[k] for k in ("combine_schedule", "field_assignments", "combine_locations",
                                             "centre_slots", "field_centres")}
            plan.solver = {**out["solver"], "centre_slots": out["slot_solver"]}
            plan.status = "done"
            if p.get("replan") and parent is not None:
                plan.params = {**p, "diff_summary": diff(parent, plan)["summary"]}
        except Exception as exc:                       # the error is stored and shown by GET /plans/{id}
            plan.status, plan.error = "failed", f"{type(exc).__name__}: {exc}"
            traceback.print_exc()
        finally:
            db.commit()
            db.close()


def _records(plan: Plan) -> list[dict]:
    """A plan's work as engine records (combine, field, day, 0.1-ha units)."""
    return [{"combine_id": c["combine_id"], "field_id": it["field_id"], "date": date.fromisoformat(it["date"]),
             "u": int(round(it["ha"] * 10))} for c in plan.body["combine_schedule"] for it in c["items"]]


def _replan(db: Session, plan: Plan, parent: Plan, sc: dict, preds: dict, s: dict):
    """Re-plan from tomorrow (or the season start) using the parent plan as the current state."""
    prob = build_problem(sc, preds, s, date_from=date.fromisoformat(parent.horizon_from))
    start = max(today() + timedelta(days=1), prob.days[0])
    if start not in prob.days:
        raise ValueError(f"Nothing left to re-plan after {start}")
    old = [r for r in _records(parent) if r["field_id"] in {j.id for j in prob.jobs}]
    history = [r for r in old if r["date"] < start]                      # assumed done as planned
    done = {}
    for r in history:
        done[r["field_id"]] = done.get(r["field_id"], 0) + r["u"]
    remaining = {j.id: max(0, j.area_u - done.get(j.id, 0)) for j in prob.jobs}
    locs = parent.body.get("combine_locations", {})
    prev_day = (start - timedelta(days=1)).isoformat()
    loc = {m.id: locs.get(m.id, {}).get(prev_day, m.home) for m in prob.machines}
    freeze = {start + timedelta(days=i) for i in range(s["replan_freeze_days"])}
    keep = [r for r in old if r["date"] in freeze] + _forced(plan, prob, remaining)
    previous = {(r["field_id"], r["date"]) for r in old if r["date"] >= start}
    res = plan_optimized(prob, start_day=start, remaining=remaining, loc=loc, keep=keep, previous=previous,
                         commit_far=s["replan_commit_far"], time_limit_s=plan.params.get("time_limit_s"))
    res.records = history + res.records
    for m in prob.machines:
        res.location[m.id] = {**{date.fromisoformat(d): k for d, k in locs.get(m.id, {}).items()
                                 if date.fromisoformat(d) < start}, **res.location[m.id]}
    res.solver = {**res.solver, "replan_from": start.isoformat(), "frozen_jobs": len(keep), "parent": parent.id}
    return res, prob


def _forced(plan: Plan, prob, remaining: dict) -> list[dict]:
    """Dispatcher overrides: {field_id, combine_id, date} -> that combine works that field that day."""
    caps = {m.id: m.cap_u for m in prob.machines}
    out = []
    for mv in plan.params.get("moves", []):
        u = min(remaining.get(mv["field_id"], 0), caps.get(mv["combine_id"], 0))
        if u > 0:
            out.append({"combine_id": mv["combine_id"], "field_id": mv["field_id"], "date": date.fromisoformat(mv["date"]), "u": u})
    return out


def diff(a: Plan, b: Plan) -> dict:
    """What changed for each field between two plans (a = before, b = after)."""
    fields = sorted(set(a.body["field_assignments"]) | set(b.body["field_assignments"]))
    rows, summary = [], {"unchanged": 0, "earlier": 0, "later": 0, "combine_changed": 0, "centre_changed": 0,
                         "added": 0, "removed": 0}
    for fid in fields:
        sa, sb = field_slot(a, fid), field_slot(b, fid)
        if sa and not sb:
            kind = "removed"
        elif sb and not sa:
            kind = "added"
        elif sa["date"] < sb["date"]:
            kind = "later"
        elif sa["date"] > sb["date"]:
            kind = "earlier"
        elif sa["combine_id"] != sb["combine_id"]:
            kind = "combine_changed"
        elif sa.get("centre_id") != sb.get("centre_id"):
            kind = "centre_changed"
        else:
            kind = "unchanged"
        summary[kind] += 1
        if kind != "unchanged":
            rows.append({"field_id": fid, "change": kind,
                         "before": {k: sa.get(k) for k in ("date", "start", "combine_id", "centre_id")} if sa else None,
                         "after": {k: sb.get(k) for k in ("date", "start", "combine_id", "centre_id")} if sb else None,
                         "days_moved": (date.fromisoformat(sb["date"]) - date.fromisoformat(sa["date"])).days if sa and sb else None})
    keys = ["fields_over_guarantee", "expected_loss_t", "combine_transfer_km", "truck_queue_hours"]
    kpi_delta = {k: round((b.kpis or {}).get(k, 0) - (a.kpis or {}).get(k, 0), 1) for k in keys
                 if isinstance((a.kpis or {}).get(k), (int, float)) and isinstance((b.kpis or {}).get(k), (int, float))}
    return {"plan_id": b.id, "against": a.id, "summary": summary, "kpi_delta": kpi_delta, "changes": rows}


def start_replan(db: Session, reason: str, created_by: str | None, moves: list | None = None,
                 parent: Plan | None = None) -> Plan | None:
    """Queue a re-plan of the published plan (or `parent`). Returns None when there is nothing to re-plan."""
    parent = parent or published_plan(db)
    if parent is None or parent.status != "done":
        return None
    p = Plan(id=next_id(db, Plan, "pln"), created_at=now_iso(), created_by=created_by, mode="optimized",
             scope=parent.scope, status="queued", parent_plan_id=parent.id,
             params={"replan": True, "reason": reason, "moves": moves or []})
    db.add(p)
    db.commit()
    start(p.id)
    return p


def start(plan_id: str, wait: bool = False) -> None:
    t = threading.Thread(target=run_plan, args=(plan_id,), daemon=True)
    t.start()
    if wait:
        t.join()


def plan_out(p: Plan) -> dict:
    return {"id": p.id, "created_at": p.created_at, "created_by": p.created_by, "mode": p.mode,
            "horizon": {"from": p.horizon_from, "to": p.horizon_to}, "scope": p.scope, "status": p.status,
            "solver": p.solver, "published": p.published, "parent_plan_id": p.parent_plan_id,
            "reason": (p.params or {}).get("reason"), "diff_summary": (p.params or {}).get("diff_summary"),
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
            **_centre(plan, field_id)}


def _centre(plan: Plan, field_id: str) -> dict:
    fc = (plan.body.get("field_centres") or {}).get(field_id)
    if not fc:
        return {"centre_id": None, "centre_name": None, "first_unloading": None}
    return {"centre_id": fc["centre_id"], "centre_name": fc["centre_name"], "first_unloading": fc["first_unloading"]}


def _slot_words(slot: dict, labels: dict) -> str:
    words = f"{slot['date']} from {slot['start'][11:16]} by {labels.get(slot['combine_id'], slot['combine_id'])}"
    if slot.get("centre_name"):
        words += f"; grain to {slot['centre_name']}" + (f" (first unloading {slot['first_unloading'][11:16]})"
                                                        if slot.get("first_unloading") else "")
    return words


def _changed(old: dict, new: dict) -> bool:
    """A change worth telling the farmer: another day, a start moved by an hour or more, another combine or centre."""
    if old["date"] != new["date"] or old["combine_id"] != new["combine_id"] or old.get("centre_id") != new.get("centre_id"):
        return True
    t0, t1 = datetime.fromisoformat(old["start"]), datetime.fromisoformat(new["start"])
    return abs((t1 - t0).total_seconds()) >= 3600


def notify(db: Session, user_id: str, kind: str, title: str, body: str, key: str) -> None:
    db.add(Notification(id=f"ntf_{key}"[:60], user_id=user_id, at=now_iso(), type=kind, title=title, body=body))


def publish(db: Session, plan: Plan) -> dict:
    """Make a plan the official one. Requests become 'scheduled'. Farmers are told when they get their
    first slot, when it changes (urgent when the old or new day is within 2 days, or it moves earlier),
    and when they leave the plan. Unchanged slots send nothing. Operators get their new work plan."""
    for other in db.scalars(select(Plan).where(Plan.published.is_(True))).all():
        other.published = False
    plan.published = True
    at = now_iso()
    soon = (today() + timedelta(days=2)).isoformat()
    labels = {c.id: c.label for c in db.scalars(select(Combine)).all()}
    fields = {f.id: f for f in db.scalars(select(Field)).all()}
    counts = {"first": 0, "changed": 0, "urgent": 0, "removed": 0, "unchanged": 0}
    scheduled = 0
    for r in db.scalars(select(HarvestRequest)).all():
        if r.status not in ACTIVE_REQUEST:
            continue
        name = fields[r.field_id].name if r.field_id in fields else r.field_id
        slot, old = field_slot(plan, r.field_id), r.last_slot
        key = f"{plan.id}_{r.id}"
        if slot is None:
            if old:
                notify(db, r.farmer_id, "harvest_unscheduled", "Harvest no longer scheduled",
                       f"{name}: your slot of {old['date']} was removed from the plan. The dispatcher will contact you.", key)
                counts["removed"] += 1
                r.last_slot = None
            continue
        if r.status in ("submitted", "predicted", "scheduled"):
            if r.status != "scheduled":
                r.timeline = list(r.timeline or []) + [{"status": "scheduled", "at": at, "plan_id": plan.id}]
                scheduled += 1
            r.status = "scheduled"
        if not old:
            notify(db, r.farmer_id, "harvest_scheduled", "Harvest scheduled", f"{name}: harvest on {_slot_words(slot, labels)}.", key)
            counts["first"] += 1
        elif _changed(old, slot):
            urgent = old["date"] <= soon or slot["date"] <= soon or slot["date"] < old["date"]
            notify(db, r.farmer_id, "harvest_changed_urgent" if urgent else "harvest_changed",
                   "Urgent: harvest slot changed" if urgent else "Harvest slot changed",
                   f"{name}: was {_slot_words(old, labels)}. Now {_slot_words(slot, labels)}."
                   + (f" Reason: {plan.params.get('reason')}." if plan.params.get("reason") else ""), key)
            counts["urgent" if urgent else "changed"] += 1
        else:
            counts["unchanged"] += 1
        r.last_slot = {k: slot.get(k) for k in ("plan_id", "date", "start", "end", "combine_id", "centre_id",
                                                "centre_name", "first_unloading")}
    for c in db.scalars(select(Combine)).all():
        if c.operator_user_id and db.get(User, c.operator_user_id):
            n = sum(len(x["items"]) for x in plan.body["combine_schedule"] if x["combine_id"] == c.id)
            notify(db, c.operator_user_id, "jobs_published", "New work plan",
                   f"{c.label}: {n} jobs in the published plan {plan.id}.", f"{plan.id}_{c.id}")
    db.commit()
    return {"plan_id": plan.id, "published": True, "requests_scheduled": scheduled,
            "farmers_notified": counts["first"] + counts["changed"] + counts["urgent"] + counts["removed"],
            "notifications": counts}
