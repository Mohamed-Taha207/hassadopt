"""Module 2 - Combine allocator (operation: optimize), solved as a ROLLING plan.

Like a real dispatcher, it plans the next `window` days (default 7), commits the first
`commit` days (default 2), moves forward and plans again with the updated state.

Each window is optimized LEXICOGRAPHICALLY: three goals in strict priority order. Each goal is
optimized, then its best value is locked as a constraint, so a later goal can never make an
earlier one worse:
  1. promise   keep the harvest-date promise: total days that fields go beyond their guarantee
               (small farms 5 days after ripe, others 10; late registrations have no promise)
  2. loss      tonnes of grain lost (shedding while waiting, per crop, from the guesser's ripe day)
  3. road      km driven by combines between communes

Decisions per window day:
  z[c,k,t]     combine c is in commune k on day t
  mv[c,a,b,t]  combine c went from commune a (day t-1) to commune b (day t)  - a flow, tight LP
  x[f,t]       0.1-ha units of field f harvested on day t (only ripe, dry days)
Rules:
  arriving in a new commune costs 30% of that day's capacity
  per commune and day, harvested area <= capacity of the combines present
  a broken combine has no capacity; a field cannot be harvested twice
Starting hint: the previous window's plan for the days that overlap, FCFS for the new days.
"""
from __future__ import annotations

import math
import os
import time

from ortools.sat.python import cp_model

from .baseline import fcfs
from .planning import UNIT, Problem, Result, day_capacity, transfer_loss_u

SCALE = 10              # loss unit = 0.1 kg of grain; road unit = 0.1 km
STAGES = ("promise", "loss", "road")
REPLAN_STAGES = ("promise", "stability", "loss", "road")   # re-plans: change only what the event forces (close shifts)
UNHARVESTED_OVER_DAYS = 60   # a promised field never harvested by season end counts as 60 days over


def _solve_window(prob: Problem, days: list, remaining: dict, loc: dict, time_limit: float, workers: int,
                  prev_plan: dict | None = None, keep: list | None = None, previous: set | None = None,
                  min_stage_s: float = 1.0):
    """keep = jobs that must stay as they are (frozen near term), dropped when an event makes them impossible.
    previous = (field_id, day) pairs of the plan being replaced: in re-plans, keeping them comes right after the
    promise and before grain, so an event moves only the slots it must (the guess is approximate anyway)."""
    try:
        return _solve(prob, days, remaining, loc, time_limit, workers, prev_plan, keep, previous, min_stage_s)
    except RuntimeError:          # frozen jobs made it impossible, or the old hint no longer fits: start fresh
        try:
            return _solve(prob, days, remaining, loc, 2 * time_limit, workers, None, None, previous, 2 * min_stage_s)
        except RuntimeError:      # still nothing in time (very slow machine): first come first served this week
            return _fcfs_window(prob, days, remaining, loc)


def _fcfs_window(prob: Problem, days: list, remaining: dict, loc: dict):
    """Safety net: the FCFS plan for the window, in the solver's output format."""
    recs, location = fcfs(prob, days, dict(remaining), dict(loc))
    amounts, arrived = {}, {}
    for r in recs:
        key = (r["field_id"], days.index(r["date"]))
        amounts[key] = amounts.get(key, 0) + r["u"]
    for c in prob.machines:
        prev = loc[c.id]
        for d in days:
            location[c.id].setdefault(d, prev)
            arrived[c.id, d] = location[c.id][d] != prev
            prev = location[c.id][d]
    stage = {"value": None, "status": "FALLBACK_FCFS", "gap": 0.0}
    return amounts, location, arrived, {g: stage for g in REPLAN_STAGES}


def _solve(prob: Problem, days: list, remaining: dict, loc: dict, time_limit: float, workers: int,
           prev_plan: dict | None, keep: list | None, previous: set | None, min_stage_s: float):
    """Solve one window, goal after goal. `prev_plan` = the previous window's plan (by date), used as the
    starting hint: its uncommitted days are still valid from the current state, new days are filled by FCFS."""
    s = prob.settings
    K = list(prob.communes)
    jobs = [j for j in prob.jobs if remaining[j.id] > 0 and any(d in j.ok_days for d in days)]
    # a smaller model: combines only go to communes with work this week (or stay where they are)
    K = [k for k in K if k in {j.commune for j in jobs} or k in set(loc.values())]
    m = cp_model.CpModel()
    T = range(len(days))
    allv = []

    def boolv():
        v = m.NewBoolVar("")
        allv.append(v)
        return v

    def intv(hi):
        v = m.NewIntVar(0, hi, "")
        allv.append(v)
        return v

    order = REPLAN_STAGES if previous else STAGES
    goal = {name: [] for name in order}

    # combine movement as a flow (one path per combine through the commune x day grid)
    km10 = {(a, b): int(round(SCALE * prob.km(a, b))) for a in K for b in K}
    z = {(c.id, k, t): boolv() for c in prob.machines for k in K for t in T}
    mv, arrive = {}, {}
    for c in prob.machines:
        for t in T:
            m.AddExactlyOne(z[c.id, k, t] for k in K)
            for b in K:
                if t == 0:
                    arrive[c.id, b, 0] = z[c.id, b, 0] if b != loc[c.id] else 0
                    if km10[loc[c.id], b]:
                        goal["road"].append(km10[loc[c.id], b] * z[c.id, b, 0])
                    continue
                for a_ in K:
                    mv[c.id, a_, b, t] = boolv()
                m.Add(sum(mv[c.id, a_, b, t] for a_ in K) == z[c.id, b, t])
                arrive[c.id, b, t] = sum(mv[c.id, a_, b, t] for a_ in K if a_ != b)
                goal["road"] += [km10[a_, b] * mv[c.id, a_, b, t] for a_ in K if km10[a_, b]]
            if t > 0:
                for a_ in K:
                    m.Add(sum(mv[c.id, a_, b, t] for b in K) == z[c.id, a_, t - 1])

    season_end = days[-1] >= prob.days[-1]
    x = {}
    for j in jobs:
        kg = j.yield_t_ha * 1000 / UNIT
        area = remaining[j.id]
        G = j.guarantee
        over = intv(len(prob.days) + UNHARVESTED_OVER_DAYS) if G is not None else None
        for t, d in enumerate(days):
            if d in j.ok_days:
                x[j.id, t] = intv(area)
                late = max(0, (d - j.ready).days)
                goal["loss"].append(int(round(kg * j.loss_rate * late * SCALE)) * x[j.id, t])
                if over is not None and late > G:            # harvesting this day breaks the promise
                    worked = boolv()
                    m.Add(x[j.id, t] <= area * worked)
                    m.Add(over >= (late - G) * worked)
        left = intv(area)
        m.Add(sum(x[j.id, t] for t in T if (j.id, t) in x) + left == area)
        late_end = max(1, (days[-1] - j.ready).days + 1 + s["unharvested_penalty_days"])
        per_unit = kg * j.loss_rate * late_end + (kg if season_end else 0)   # at season end: all lost
        goal["loss"].append(int(round(per_unit * SCALE)) * left)
        if over is not None:
            next_over = max(0, (days[-1] - j.ready).days + 1 - G) + (UNHARVESTED_OVER_DAYS if season_end else 0)
            if next_over:                                   # leaving some for later breaks it too
                pending = boolv()
                m.Add(left <= area * pending)
                m.Add(over >= next_over * pending)
            goal["promise"].append(over)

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

    # frozen jobs (re-plans, overrides): the combine stays where it was planned and the field keeps its hectares
    by_id = {j.id: j for j in prob.jobs}
    mach = {c.id: c for c in prob.machines}
    for k in keep or []:
        if k["date"] not in days or k["combine_id"] not in mach or k["field_id"] not in by_id:
            continue
        t, c = days.index(k["date"]), mach[k["combine_id"]]
        if k["date"] in c.down:                                 # broken since: this job cannot stay
            continue
        m.Add(z[c.id, by_id[k["field_id"]].commune, t] == 1)
        if (k["field_id"], t) in x and remaining.get(k["field_id"], 0) > 0:
            m.Add(x[k["field_id"], t] >= min(k["u"], remaining[k["field_id"]]))
    # stability: each (field, day) of the old plan that is kept counts
    for fid, d in previous or ():
        if d in days and (fid, days.index(d)) in x:
            w = boolv()
            m.Add(x[fid, days.index(d)] >= 1).OnlyEnforceIf(w)
            goal["stability"].append(1 - w)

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

    # the three goals, one after another; each best value is locked before the next goal
    t0, stages, good = time.time(), {}, None
    share = {"promise": 0.25, "loss": 0.6, "stability": 0.6, "road": 1.0}   # of the time still left in this window
    for name in order:
        if not goal[name]:
            stages[name] = {"value": 0, "status": "OPTIMAL", "gap": 0.0}
            continue
        expr = sum(goal[name])
        m.Minimize(expr)
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = workers
        solver.parameters.max_time_in_seconds = max(min_stage_s, (time_limit - (time.time() - t0)) * share[name])
        status = solver.Solve(m)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            if good is None:
                raise RuntimeError(f"window {days[0]}, goal {name}: no solution ({solver.StatusName(status)})")
            stages[name] = {"value": None, "status": "KEPT_PREVIOUS", "gap": 0.0}   # earlier plan stays valid
            continue
        good = solver
        best = int(round(solver.ObjectiveValue()))
        gap = (best - solver.BestObjectiveBound()) / best if best else 0.0
        stages[name] = {"value": best, "status": solver.StatusName(status), "gap": max(0.0, gap)}
        m.Add(expr <= best)                                   # lock: later goals cannot worsen this one
        m.ClearHints()
        for v in allv:
            m.AddHint(v, solver.Value(v))
    if good is None:                                          # nothing to decide in this window
        good = cp_model.CpSolver()
        good.Solve(m)
    solver = good

    location, arrived = {c.id: {} for c in prob.machines}, {}
    for c in prob.machines:
        for t, d in enumerate(days):
            for k in K:
                if solver.Value(z[c.id, k, t]):
                    location[c.id][d] = k
                    arrived[c.id, d] = bool(solver.Value(arrive[c.id, k, t])) if t or k != loc[c.id] else False
    amounts = {key: solver.Value(v) for key, v in x.items() if solver.Value(v) > 0}
    return amounts, location, arrived, stages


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
                   workers: int | None = None, hint=None, time_limit_s=None, warm_start: bool = True,
                   start_day=None, remaining: dict | None = None, loc: dict | None = None,
                   keep: list | None = None, previous: set | None = None,
                   commit_far: int | None = None, near_days: int = 7, min_stage_s: float | None = None) -> Result:
    """Rolling-horizon optimization from `start_day` (default: the first day) to the end of the season.
    warm_start: each window starts from the previous window's plan (else from FCFS).
    Re-plans pass the current state (remaining area, combine positions), `keep` (frozen jobs) and `previous`
    (the old plan, for the stability goal); `commit_far` plans the far future in bigger steps (faster)."""
    workers = workers or min(8, os.cpu_count() or 4)
    min_stage_s = min_stage_s if min_stage_s is not None else prob.settings.get("solver_min_stage_s", 1.0)
    i0 = prob.days.index(start_day) if start_day else 0
    steps, i = [], i0
    while i < len(prob.days):
        c = commit if (i - i0) < near_days or not commit_far else commit_far
        steps.append((i, c))
        i += c
    per_window = time_per_window or (max(2.0, time_limit_s / len(steps)) if time_limit_s
                                     else prob.settings["solver_seconds_per_window"])
    remaining = dict(remaining) if remaining is not None else {j.id: j.area_u for j in prob.jobs}
    loc = dict(loc) if loc is not None else {c.id: c.home for c in prob.machines}
    records, location = [], {c.id: {} for c in prob.machines}
    window_stages, t0, prev = [], time.time(), None
    for start, step in steps:
        days = prob.days[start:start + max(window, step)]
        amounts, wloc, arrived, stages = _solve_window(
            prob, days, remaining, loc, per_window, workers, prev_plan=prev if warm_start else None,
            keep=keep, previous=previous, min_stage_s=min_stage_s)
        window_stages.append(stages)
        for t, d in enumerate(days[:step]):
            day_recs = _split(prob, d, t, amounts, wloc, arrived)
            records += day_recs
            for r in day_recs:
                remaining[r["field_id"]] -= r["u"]
            for c in prob.machines:
                location[c.id][d] = wloc[c.id][d]
                loc[c.id] = wloc[c.id][d]
        later = days[step:]
        prev = {"days": set(later), "location": wloc,
                "amounts": {(fid, days[t]): u for (fid, t), u in amounts.items() if days[t] in later}}
    goals = list(REPLAN_STAGES if previous else STAGES)
    n = len(window_stages)
    return Result("optimized", records, location, {
        "name": "cp-sat rolling horizon, lexicographic", "goals_in_order": goals,
        "window_days": window, "commit_days": commit, "windows": n,
        "optimal_windows": {g: sum(w[g]["status"] == "OPTIMAL" for w in window_stages) for g in goals},
        "worst_gap": {g: round(max(w[g]["gap"] for w in window_stages), 4) for g in goals},
        "time_s": round(time.time() - t0, 1), "seconds_per_window": round(per_window, 1),
        "warm_start": warm_start, "workers": workers,
        "status": "OPTIMAL" if all(w[g]["status"] == "OPTIMAL" for w in window_stages for g in goals) else "FEASIBLE"})
