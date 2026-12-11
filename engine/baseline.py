"""Baseline planner = today's practice: first come, first served.

Every day, ripe-and-dry fields are served in the order their requests were submitted;
each one gets the nearest combine that still has capacity (a combine works in one
commune per day). Not a straw man: it is a sensible human rule, just without foresight.
"""
from __future__ import annotations

from datetime import date

from .planning import Problem, Result, day_capacity


def fcfs(prob: Problem, days: list[date], remaining: dict[str, int], loc: dict[str, str]):
    """Run first-come-first-served over `days` from a given state.
    Mutates `remaining` and `loc`; returns (records, location)."""
    s = prob.settings
    queue = sorted(prob.jobs, key=lambda j: (j.submitted_at, j.id))
    location = {m.id: {} for m in prob.machines}
    records = []
    for d in days:
        cap = {m.id: (0 if d in m.down else m.cap_u) for m in prob.machines}
        today: dict[str, str] = {}
        for j in queue:
            if remaining[j.id] <= 0 or d not in j.ok_days:
                continue
            while remaining[j.id] > 0:
                cands = [m for m in prob.machines if cap[m.id] > 0 and today.get(m.id, j.commune) == j.commune]
                if not cands:
                    break
                m = min(cands, key=lambda m: (prob.km(today.get(m.id, loc[m.id]), j.commune), m.id))
                if m.id not in today:
                    today[m.id] = j.commune
                    if loc[m.id] != j.commune:
                        cap[m.id] = day_capacity(m, d, True, s)
                amount = min(cap[m.id], remaining[j.id])
                if amount <= 0:
                    break
                records.append({"combine_id": m.id, "field_id": j.id, "date": d, "u": amount})
                remaining[j.id] -= amount
                cap[m.id] -= amount
        for mid, commune in today.items():
            loc[mid] = commune
        for mid in loc:
            location[mid][d] = loc[mid]
    return records, location


def plan_baseline(prob: Problem) -> Result:
    remaining = {j.id: j.area_u for j in prob.jobs}
    loc = {m.id: m.home for m in prob.machines}
    records, location = fcfs(prob, prob.days, remaining, loc)
    return Result("baseline", records, location, {"name": "fcfs-nearest-combine", "status": "DONE"})
