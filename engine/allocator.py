"""Module 2 - Combine allocator (operation: optimize), solved as a ROLLING plan.

Like a real dispatcher, it plans the next `window` days (default 7), commits the first
`commit` days (default 2), moves forward and plans again with the updated state.
Each window is a CP-SAT model small enough to be solved well in a few seconds.

Decisions per window day:
  z[c,k,d]  combine c works in commune k on day d (exactly one commune per day)
  x[f,d]    0.1-ha units of field f harvested on day d (only ripe, dry days)
  y[f,d]    field f is worked on day d (small cost: finish fields instead of nibbling)
Constraints:
  arriving in a new commune costs 30% of that day's capacity (road move)
  sum over a commune's fields x[f,d] <= capacity of the combines present that day
  a broken combine has no capacity; a field cannot be harvested twice
Objective (all in grain, so terms are comparable):
  grain lost while waiting   x[f,d] * kg/unit * loss_rate * delay(d) * (1.5 if small farm)
                             delay(d) = days late, days beyond 10 count 3x (fairness)
  grain still standing at the window end, charged (days late at window end + 7);
  at the end of the season it is charged as fully lost
  combine road km x alpha,  + small cost per field-day
Starting hint: the previous window's plan for the days that overlap, FCFS for the new days.
"""
from __future__ import annotations

import math
import os
import time

from ortools.sat.python import cp_model

from .baseline import fcfs
from .planning import UNIT, Problem, Result, day_capacity, transfer_loss_u

SCALE = 10              # objective unit = 0.1 kg of grain


def _solve_window(prob: Problem, days: list, remaining: dict, loc: dict, time_limit: float, workers: int,
                  prev_plan: dict | None = None):
    """Solve one window. `prev_plan` = the previous window's plan (by date), used as the starting hint:
    its uncommitted days are still valid from the current state, the new days are filled by FCFS."""
    s = prob.settings
    K = list(prob.communes)
    jobs = [j for j in prob.jobs if remaining[j.id] > 0 and any(d in j.ok_days for d in days)]
    m = cp_model.CpModel()
    T = range(len(days))

    # Combine movement as a flow: z = where combine c is on day t, mv = which road it took to get there.
    # (one path per combine through a commune x day grid: its LP relaxation is exact, so bounds are tight)
    per_km = s["transfer_cost_t_per_km"] * 1000 * SCALE
    road = {(a, b): int(round(per_km * prob.km(a, b))) for a in K for b in K}
    z = {(c.id, k, t): m.NewBoolVar("") for c in prob.machines for k in K for t in T}
    mv, arrive, obj = {}, {}, []
    for c in prob.machines:
        for t in T:
            m.AddExactlyOne(z[c.id, k, t] for k in K)
            for b in K:
                if t == 0:
                    arrive[c.id, b, 0] = z[c.id, b, 0] if b != loc[c.id] else 0
                    if road[loc[c.id], b]:
                        obj.append(road[loc[c.id], b] * z[c.id, b, 0])
                    continue
                for a_ in K:
                    mv[c.id, a_, b, t] = m.NewBoolVar("")
                m.Add(sum(mv[c.id, a_, b, t] for a_ in K) == z[c.id, b, t])
                arrive[c.id, b, t] = sum(mv[c.id, a_, b, t] for a_ in K if a_ != b)
                obj += [road[a_, b] * mv[c.id, a_, b, t] for a_ in K if road[a_, b]]
            if t > 0:
                for a_ in K:
                    m.Add(sum(mv[c.id, a_, b, t] for b in K) == z[c.id, a_, t - 1])

    def delay_cost(late: int) -> float:
        """Days of delay, with days beyond `fair_after_days` counting `overdue_factor` times."""
        extra = max(0, late - s["fair_after_days"])
        return late + (s["overdue_factor"] - 1) * extra

    season_end = days[-1] >= prob.days[-1]
    x, y = {}, {}
    for j in jobs:
        w = s["small_farm_weight"] if j.small else 1.0
        kg = j.yield_t_ha * 1000 / UNIT
        area = remaining[j.id]
        for t, d in enumerate(days):
            if d in j.ok_days:
                x[j.id, t] = m.NewIntVar(0, area, "")
                late = max(0, (d - j.ready).days)
                obj.append(int(round(kg * j.loss_rate * delay_cost(late) * w * SCALE)) * x[j.id, t])
                if s["field_day_cost_kg"] > 0:
                    y[j.id, t] = m.NewBoolVar("")
                    m.Add(x[j.id, t] <= area * y[j.id, t])
                    obj.append(int(s["field_day_cost_kg"] * SCALE) * y[j.id, t])
        left = m.NewIntVar(0, area, "")
        m.Add(sum(x[j.id, t] for t in T if (j.id, t) in x) + left == area)
        late_end = max(1, (days[-1] - j.ready).days + 1 + s["unharvested_penalty_days"])
        per_unit = kg * j.loss_rate * delay_cost(late_end) * w
        if season_end:
            per_unit += kg            # grain still standing when the season is over is lost
        obj.append(int(round(per_unit * SCALE)) * left)

    for t, d in enumerate(days):
        for k in K:
            xs = [x[j.id, t] for j in jobs if j.commune == k and (j.id, t) in x]
            if not xs:
                continue
            cap = []
            for c in prob.machines:
                if d not in c.down:
                    cap += [c.cap_u * z[c.id, k, t], -transfer_loss_u(c, s) * arrive[c.id, k, t]]
            m.Add(sum(xs) <= sum(cap)) if cap else m.Add(sum(xs) == 0)
    m.Minimize(sum(obj))

    # hint: previous plan for the overlapping days, then FCFS from the state it leaves
    h_rem, h_loc = dict(remaining), dict(loc)
    h_location = {c.id: {} for c in prob.machines}
    amounts = {}
    tail = [d for d in days if prev_plan and d in prev_plan["days"]]
    for d in tail:
        for c in prob.machines:
            h_location[c.id][d] = h_loc[c.id] = prev_plan["location"][c.id][d]
        for (fid, dd), u in prev_plan["amounts"].items():
            if dd == d:
                amounts[fid, days.index(d)] = u
                h_rem[fid] -= u
    rest = days[len(tail):]
    h_rec, h_loc2 = fcfs(prob, rest, h_rem, h_loc)
    for c in prob.machines:
        h_location[c.id].update(h_loc2[c.id])
    for r in h_rec:
        key = (r["field_id"], days.index(r["date"]))
        amounts[key] = amounts.get(key, 0) + r["u"]
    for c in prob.machines:
        for t, d in enumerate(days):
            for k in K:
                m.AddHint(z[c.id, k, t], int(h_location[c.id][d] == k))
            if t > 0:
                was = h_location[c.id][days[t - 1]]
                for a_ in K:
                    for b in K:
                        m.AddHint(mv[c.id, a_, b, t], int(a_ == was and b == h_location[c.id][d]))
    for key, var in x.items():
        m.AddHint(var, amounts.get(key, 0))
        if key in y:
            m.AddHint(y[key], int(amounts.get(key, 0) > 0))

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = workers
    solver.parameters.max_time_in_seconds = time_limit
    status = solver.Solve(m)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"window {days[0]}: no solution ({solver.StatusName(status)})")
    location, arrived = {c.id: {} for c in prob.machines}, {}
    for c in prob.machines:
        for t, d in enumerate(days):
            for k in K:
                if solver.Value(z[c.id, k, t]):
                    location[c.id][d] = k
                    arrived[c.id, d] = bool(solver.Value(arrive[c.id, k, t])) if t or k != loc[c.id] else False
    amounts = {key: solver.Value(v) for key, v in x.items() if solver.Value(v) > 0}
    gap = 0.0
    if solver.ObjectiveValue():
        gap = (solver.ObjectiveValue() - solver.BestObjectiveBound()) / solver.ObjectiveValue()
    return amounts, location, arrived, solver.StatusName(status), gap


def _split(prob: Problem, day, t, amounts: dict, location: dict, arrived: dict) -> list[dict]:
    """Give one day's hectares to the combines present in each commune."""
    s = prob.settings
    jobs = {j.id: j for j in prob.jobs}
    out = []
    for k in prob.communes:
        present = [c for c in prob.machines if location[c.id][day] == k and day not in c.down]
        if not present:
            continue
        cap = {c.id: day_capacity(c, day, arrived[c.id, day], s) for c in present}
        todo = sorted(((u, fid) for (fid, tt), u in amounts.items() if tt == t and jobs[fid].commune == k), reverse=True)
        for u, fid in todo:
            while u > 0:
                cid = max(cap, key=lambda c: (cap[c], c))
                take = min(u, cap[cid])
                if take <= 0:
                    raise RuntimeError(f"capacity split failed on {day} in {k}")
                out.append({"combine_id": cid, "field_id": fid, "date": day, "u": take})
                cap[cid] -= take
                u -= take
    return out


def plan_optimized(prob: Problem, window: int = 7, commit: int = 2, time_per_window: float | None = None,
                   workers: int | None = None, hint=None, time_limit_s=None,
                   warm_start: bool = True) -> Result:
    """Rolling-horizon optimization over the whole season.
    warm_start: each window starts from the previous window's plan (else from FCFS)."""
    workers = workers or min(8, os.cpu_count() or 4)
    n_windows = math.ceil(len(prob.days) / commit)
    per_window = time_per_window or max(2.0, (time_limit_s or prob.settings["solver_time_limit_s"]) / n_windows)
    remaining = {j.id: j.area_u for j in prob.jobs}
    loc = {c.id: c.home for c in prob.machines}
    records, location = [], {c.id: {} for c in prob.machines}
    statuses, gaps, t0, prev = [], [], time.time(), None
    for start in range(0, len(prob.days), commit):
        days = prob.days[start:start + window]
        amounts, wloc, arrived, status, gap = _solve_window(
            prob, days, remaining, loc, per_window, workers,
            prev_plan=prev if warm_start else None)
        statuses.append(status)
        gaps.append(gap)
        for t, d in enumerate(days[:commit]):
            day_recs = _split(prob, d, t, amounts, wloc, arrived)
            records += day_recs
            for r in day_recs:
                remaining[r["field_id"]] -= r["u"]
            for c in prob.machines:
                location[c.id][d] = wloc[c.id][d]
                loc[c.id] = wloc[c.id][d]
        later = days[commit:]
        prev = {"days": set(later), "location": wloc,
                "amounts": {(fid, days[t]): u for (fid, t), u in amounts.items() if days[t] in later}}
    return Result("optimized", records, location, {
        "name": "cp-sat rolling horizon", "window_days": window, "commit_days": commit,
        "windows": len(statuses), "optimal_windows": statuses.count("OPTIMAL"),
        "worst_gap": round(max(gaps), 4), "time_s": round(time.time() - t0, 1),
        "seconds_per_window": round(per_window, 1), "warm_start": warm_start, "workers": workers,
        "status": "OPTIMAL" if all(st == "OPTIMAL" for st in statuses) else "FEASIBLE"})
