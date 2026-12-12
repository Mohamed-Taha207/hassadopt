"""Module 3 - Collection-centre slots (operation: schedule).

Enough trucks are assumed: every load of grain leaves the field as soon as it is ready.
What is scarce are the centres' unloading bays (weighing + sampling + unloading ~25 min a truck),
which is where the 48-hour queues come from. For every truckload this module decides:
  - which collection centre it goes to,
  - its unloading appointment: start time and bay.

Loads come from the combine timetable: a combine harvests a field from `start` to `end`;
its grain leaves in loads of `truck_load_t`, each ready when enough grain is harvested.

Optimized (one CP-SAT model per day, bays as a limited resource), goals in strict priority:
  1. the least truck time: waiting at the gate + driving there and back (both are hours lost by a truck
     and its driver, so a far centre is only chosen when it really saves time)
  2. the least waiting at the gates (between plans that cost the same truck time)
Baseline (today's practice): every load goes to the nearest centre and queues in arrival order.
Centres open 07:00-20:00; a load arriving too late is unloaded the next morning.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta

from ortools.sat.python import cp_model

from .planning import ALGIERS, km_between

DAY = 1440


def _hm(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def make_loads(schedule: list[dict], fields_xy: dict, s: dict) -> list[dict]:
    """Truckloads from the combine timetable, each with its ready time."""
    loads = []
    for c in schedule:
        for it in c["items"]:
            t0, t1 = datetime.fromisoformat(it["start"]), datetime.fromisoformat(it["end"])
            n = max(1, math.ceil(it["expected_tonnes"] / s["truck_load_t"]))
            for k in range(n):
                ready = t0 + (t1 - t0) * (k + 1) / n
                loads.append({"id": f"lod_{len(loads) + 1:05d}", "field_id": it["field_id"], "combine_id": c["combine_id"],
                              "date": it["date"], "ready": ready, "tonnes": round(it["expected_tonnes"] / n, 2),
                              "xy": fields_xy[it["field_id"]]})
    loads.sort(key=lambda x: (x["ready"], x["id"]))
    return loads


class _Centres:
    def __init__(self, centres: list[dict], s: dict, day0: date):
        self.c = centres
        self.s = s
        self.day0 = day0
        self.dur = {c["id"]: c["unload_minutes"] + s["centre_check_minutes"] for c in centres}
        self.open = {c["id"]: _hm(c["open_time"]) for c in centres}
        self.close = {c["id"]: _hm(c["close_time"]) for c in centres}

    def minute(self, t: datetime) -> int:
        """Minutes since midnight of the horizon's first day."""
        return (t.date() - self.day0).days * DAY + t.hour * 60 + t.minute

    def stamp(self, m: int) -> str:
        t = datetime.combine(self.day0, datetime.min.time()) + timedelta(minutes=m)
        return t.replace(tzinfo=ALGIERS).isoformat()

    def km(self, xy, c) -> float:
        return km_between(xy, (c["lon"], c["lat"]), self.s["road_factor"])

    def arrival(self, ld: dict, c: dict) -> int:
        return self.minute(ld["ready"]) + round(60 * self.km(ld["xy"], c) / self.s["truck_speed_kmh"])

    def windows(self, cid: str, arr: int, days: int = 3) -> list[list[int]]:
        """Times an unloading can START, from the arrival on: inside opening hours, up to `days` days."""
        out, d = [], arr // DAY
        for k in range(days):
            lo, hi = (d + k) * DAY + self.open[cid], (d + k) * DAY + self.close[cid] - self.dur[cid]
            lo = max(lo, arr)
            if lo <= hi:
                out.append([lo, hi])
        return out

    def next_start(self, cid: str, t: int) -> int:
        """Earliest start >= t inside opening hours."""
        for w in self.windows(cid, t, days=30):
            return w[0]
        raise ValueError("no opening window")


def _assign_bays(chosen: list[tuple], bays: int, busy: list[int]) -> list[int]:
    """chosen = [(start, end, key)] sorted by start; busy = when each bay is free. Returns a bay per item."""
    out = []
    for start, end, _ in chosen:
        b = min(range(bays), key=lambda i: (busy[i] > start, busy[i]))
        busy[b] = max(busy[b], end)
        out.append(b + 1)
    return out


def baseline_slots(loads: list[dict], centres: list[dict], s: dict, day0: date) -> list[dict]:
    """Today's practice: nearest centre, first come first served at the gate."""
    C = _Centres(centres, s, day0)
    queues: dict[str, list] = {c["id"]: [] for c in centres}
    for ld in loads:
        c = min(centres, key=lambda c: C.km(ld["xy"], c))
        queues[c["id"]].append((C.arrival(ld, c), ld, c))
    out = []
    for cid, q in queues.items():
        c = next(x for x in centres if x["id"] == cid)
        free = [0] * c["bays"]
        for arr, ld, _ in sorted(q, key=lambda x: (x[0], x[1]["id"])):
            b = min(range(c["bays"]), key=lambda i: free[i])
            start = C.next_start(cid, max(arr, free[b]))
            free[b] = start + C.dur[cid]
            out.append(_slot(C, ld, c, arr, start, b + 1))
    return out


def optimized_slots(loads: list[dict], centres: list[dict], s: dict, day0: date,
                    seconds_per_day: float = 2.0, workers: int = 4) -> tuple[list[dict], dict]:
    """One CP-SAT model per day of loads: centre choice + unloading start, bays as a resource.
    Unloadings pushed to a later day are kept as fixed bookings for the next day's model."""
    C = _Centres(centres, s, day0)
    booked: dict[str, list[tuple[int, int]]] = {c["id"]: [] for c in centres}
    out, statuses = [], []
    for day in sorted({ld["date"] for ld in loads}):
        todays = [ld for ld in loads if ld["date"] == day]
        m = cp_model.CpModel()
        x, st, arr, iv = {}, {}, {}, {c["id"]: [] for c in centres}
        wait = {}
        for ld in todays:
            choices = []
            for c in centres:
                cid = c["id"]
                a = C.arrival(ld, c)
                win = C.windows(cid, a)
                if not win:
                    continue
                x[ld["id"], cid] = m.NewBoolVar("")
                st[ld["id"], cid] = m.NewIntVarFromDomain(cp_model.Domain.FromIntervals(win), "")
                arr[ld["id"], cid] = a
                iv[cid].append(m.NewOptionalFixedSizeIntervalVar(st[ld["id"], cid], C.dur[cid], x[ld["id"], cid], ""))
                choices.append(x[ld["id"], cid])
            m.AddExactlyOne(choices)
            wait[ld["id"]] = m.NewIntVar(0, 3 * DAY, "")
            for c in centres:
                if (ld["id"], c["id"]) in x:
                    m.Add(wait[ld["id"]] >= st[ld["id"], c["id"]] - arr[ld["id"], c["id"]]).OnlyEnforceIf(x[ld["id"], c["id"]])
        for c in centres:
            fixed = [m.NewFixedSizeIntervalVar(b0, b1 - b0, "") for b0, b1 in booked[c["id"]]]
            if iv[c["id"]] or fixed:
                m.AddCumulative(iv[c["id"]] + fixed, [1] * (len(iv[c["id"]]) + len(fixed)), c["bays"])
        ready = {ld["id"]: C.minute(ld["ready"]) for ld in todays}
        drive = sum(2 * (arr[key] - ready[key[0]]) * v for key, v in x.items())
        goals = [sum(wait.values()) + drive, sum(wait.values())]
        solver, good = None, None
        for g in goals:
            m.Minimize(g)
            solver = cp_model.CpSolver()
            solver.parameters.max_time_in_seconds = seconds_per_day / len(goals)
            solver.parameters.num_workers = workers
            status = solver.Solve(m)
            if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                if good is None:
                    raise RuntimeError(f"centre slots {day}: {solver.StatusName(status)}")
                break
            good = solver
            statuses.append(solver.StatusName(status))
            m.Add(g <= int(round(solver.ObjectiveValue())))
            m.ClearHints()
            for key, v in x.items():
                m.AddHint(v, solver.Value(v))
                m.AddHint(st[key], solver.Value(st[key]))
        for ld in todays:
            for c in centres:
                key = (ld["id"], c["id"])
                if key in x and good.Value(x[key]):
                    start = good.Value(st[key])
                    booked[c["id"]].append((start, start + C.dur[c["id"]]))
                    out.append(_slot(C, ld, c, arr[key], start, 0))
        for cid in booked:                                       # keep only bookings that reach the next days
            booked[cid] = [b for b in booked[cid] if b[1] > (date.fromisoformat(day) - day0).days * DAY + DAY]
    # bays: per centre, in start order, the first free bay (the cumulative constraint guarantees one exists)
    for c in centres:
        mine = sorted((x for x in out if x["centre_id"] == c["id"]), key=lambda x: x["_start"])
        bays = _assign_bays([(x["_start"], x["_start"] + C.dur[c["id"]], x["slot_id"]) for x in mine], c["bays"], [0] * c["bays"])
        for slot, b in zip(mine, bays):
            slot["bay"] = b
    return out, {"days": len({ld["date"] for ld in loads}), "optimal_share": round(
        statuses.count("OPTIMAL") / len(statuses), 2) if statuses else 1.0}


def _slot(C: _Centres, ld: dict, c: dict, arr: int, start: int, bay: int) -> dict:
    return {"slot_id": "slt_" + ld["id"][4:], "centre_id": c["id"], "bay": bay, "start": C.stamp(start),
            "end": C.stamp(start + C.dur[c["id"]]), "arrival": C.stamp(arr), "wait_minutes": start - arr,
            "field_id": ld["field_id"], "combine_id": ld["combine_id"], "tonnes": ld["tonnes"],
            "km": round(C.km(ld["xy"], c), 1), "_start": start}


def plan_slots(schedule: list[dict], scenario: dict, s: dict, mode: str, day0: date, workers: int = 4) -> dict:
    """Slots + per-field centre + KPIs for one plan (mode 'baseline' = today's practice)."""
    fields_xy = {f["id"]: (f["lon"], f["lat"]) for f in scenario["fields"]}
    centres = scenario["centres"]
    loads = make_loads(schedule, fields_xy, s)
    if not loads:
        return {"slots": [], "field_centres": {}, "kpis": slot_kpis([]), "solver": None}
    if mode == "baseline":
        slots, solver = baseline_slots(loads, centres, s, day0), {"name": "nearest centre, first come first served"}
    else:
        slots, info = optimized_slots(loads, centres, s, day0, s["slot_seconds_per_day"], workers)
        solver = {"name": "cp-sat per day (bays as resource), lexicographic: truck time, then waiting", **info}
    for x in slots:
        x.pop("_start", None)
    slots.sort(key=lambda x: (x["centre_id"], x["start"]))
    names = {c["id"]: c["name"] for c in centres}
    field_centres: dict[str, dict] = {}
    for x in sorted(slots, key=lambda x: x["start"]):
        fc = field_centres.setdefault(x["field_id"], {"centre_id": x["centre_id"], "centre_name": names[x["centre_id"]],
                                                       "first_unloading": x["start"], "loads": 0, "centre_ids": []})
        fc["loads"] += 1
        if x["centre_id"] not in fc["centre_ids"]:
            fc["centre_ids"].append(x["centre_id"])
    return {"slots": slots, "field_centres": field_centres, "kpis": slot_kpis(slots), "solver": solver}


def slot_kpis(slots: list[dict]) -> dict:
    waits = sorted(x["wait_minutes"] for x in slots)
    return {
        "truck_loads": len(slots),
        "truck_queue_hours": round(sum(waits) / 60, 1),
        "avg_wait_at_centre_min": round(sum(waits) / len(waits), 1) if waits else 0.0,
        "max_wait_at_centre_min": waits[-1] if waits else 0,
        "loads_waiting_over_1h": sum(1 for w in waits if w > 60),
        "truck_km": round(sum(2 * x["km"] for x in slots)),          # round trips field <-> centre
    }
