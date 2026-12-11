"""Shared building blocks for planning (step 3): the planning problem, the common
harvest-record format, the per-combine schedule (Gantt) and the KPIs.

Both planners - the FCFS baseline (today's practice) and the optimizer - return the
same thing: a list of harvest records + where each combine is each day. Everything
after that (schedule, KPIs, JSON) is shared, so the comparison is fair.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field as dfield
from datetime import date, datetime, timedelta, timezone

UNIT = 10                    # capacities and areas in 0.1 ha (integers for the solver)
ALGIERS = timezone(timedelta(hours=1))   # contract: datetimes carry the +01:00 offset
KM_PER_DEG_LAT = 111.0


def km_between(a: tuple[float, float], b: tuple[float, float], road_factor: float) -> float:
    """Approximate road km between two (lon, lat) points."""
    kx = KM_PER_DEG_LAT * math.cos(math.radians((a[1] + b[1]) / 2))
    return road_factor * math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * KM_PER_DEG_LAT)


@dataclass
class Job:                    # one field to harvest
    id: str
    commune: str
    area_u: int               # area in 0.1 ha
    yield_t_ha: float
    loss_rate: float
    ready: date               # ready_from: losses start counting after this day
    ok_days: set              # days it can be harvested (ripe and dry)
    small: bool
    submitted_at: str
    crop: str
    guarantee: int | None = None   # promised max days between ripe and harvested (None = registered late)


@dataclass
class Machine:                # one combine
    id: str
    label: str
    home: str                 # commune where it starts
    cap_u: int                # capacity per day in 0.1 ha
    down: set = dfield(default_factory=set)    # days unavailable (breakdown)


@dataclass
class Problem:
    jobs: list
    machines: list
    communes: dict            # name -> (lon, lat)
    days: list                # planning horizon, consecutive dates
    settings: dict

    def km(self, a: str, b: str) -> float:
        return 0.0 if a == b else km_between(self.communes[a], self.communes[b], self.settings["road_factor"])


@dataclass
class Result:
    mode: str
    records: list             # {"combine_id","field_id","date","u"} harvested 0.1-ha units
    location: dict            # combine_id -> {date: commune}
    solver: dict


def dry_days(weather: dict, rain_block_mm: float) -> set:
    """Days without significant rain that day or the day before (shared weather)."""
    ok, prev = set(), 0.0
    for d, p in zip(weather["dates"], weather["precip"]):
        if p < rain_block_mm and prev < rain_block_mm:
            ok.add(date.fromisoformat(d))
        prev = p
    return ok


def build_problem(scenario: dict, preds: dict, settings: dict,
                  date_from: date | None = None, date_to: date | None = None) -> Problem:
    s = settings
    requests = {r["field_id"]: r for r in scenario["requests"]}
    dry = dry_days(scenario["weather"], s["rain_block_mm"])
    last_weather = date.fromisoformat(scenario["weather"]["dates"][-1])
    ready = {f["id"]: date.fromisoformat(preds[f["id"]]["ready_from"]) for f in scenario["fields"]}
    d0 = date_from or min(ready.values())
    d1 = date_to or min(last_weather, max(date.fromisoformat(p["ready_to"]) for p in preds.values()) + timedelta(days=14))
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]
    mm, dd = map(int, s["registration_deadline_mmdd"].split("-"))
    deadline = date(d0.year, mm, dd)
    jobs = []
    for f in scenario["fields"]:
        p = preds[f["id"]]
        small = f["area_ha"] <= s["small_farm_ha"]
        on_time = date.fromisoformat(f.get("registered_at", deadline.isoformat())) <= deadline
        jobs.append(Job(
            id=f["id"], commune=f["commune"], area_u=int(round(f["area_ha"] * UNIT)),
            yield_t_ha=p["expected_yield_t_ha"], loss_rate=p["loss_rate_per_day"], ready=ready[f["id"]],
            ok_days={d for d in days if d >= ready[f["id"]] and d in dry},
            small=small, submitted_at=requests.get(f["id"], {}).get("submitted_at", ""), crop=f["crop"],
            guarantee=(s["guarantee_days_small"] if small else s["guarantee_days"]) if on_time else None))
    down: dict[str, set] = {}
    for e in scenario.get("events", []):
        if e["type"] == "combine_breakdown":
            start = date.fromisoformat(e["date"])
            down.setdefault(e["combine_id"], set()).update(start + timedelta(days=i) for i in range(e["repair_days"]))
    machines = [Machine(id=c["id"], label=c["label"], home=c["home_commune"],
                        cap_u=int(round(c["capacity_ha_per_day"] * UNIT)), down=down.get(c["id"], set()))
                for c in scenario["combines"]]
    communes = {c["name"]: (c["lon"], c["lat"]) for c in scenario["communes"]}
    return Problem(jobs, machines, communes, days, s)


def transfer_loss_u(m: Machine, s: dict) -> int:
    """0.1-ha units lost on a day the combine arrives in a new commune (same formula everywhere)."""
    return int(m.cap_u * s["transfer_capacity_loss"])


def day_capacity(m: Machine, d: date, arrived: bool, s: dict) -> int:
    if d in m.down:
        return 0
    return m.cap_u - transfer_loss_u(m, s) if arrived else m.cap_u


# --- outputs -----------------------------------------------------------------------
def combine_schedule(prob: Problem, res: Result) -> list[dict]:
    """Per-combine ordered items with clock times (the Gantt the website shows)."""
    s = prob.settings
    jobs = {j.id: j for j in prob.jobs}
    by_cd: dict[tuple, list] = {}
    for r in res.records:
        by_cd.setdefault((r["combine_id"], r["date"]), []).append(r)
    out = []
    for m in prob.machines:
        items, prev = [], m.home
        for d in prob.days:
            loc = res.location[m.id].get(d, prev)
            recs = sorted(by_cd.get((m.id, d), []), key=lambda r: r["field_id"])
            if recs:
                t = datetime.combine(d, datetime.min.time()) + timedelta(hours=s["day_start_hour"])
                travel = round(60 * prob.km(prev, loc) / s["road_speed_kmh"])
                t += timedelta(minutes=travel)
                rate = m.cap_u / UNIT / s["work_hours_per_day"]            # ha per hour
                for i, r in enumerate(recs):
                    if i:
                        t += timedelta(minutes=s["intra_commune_move_min"])
                    ha = r["u"] / UNIT
                    end = t + timedelta(hours=ha / rate)
                    j = jobs[r["field_id"]]
                    items.append({"field_id": j.id, "date": d.isoformat(), "start": t.replace(tzinfo=ALGIERS).isoformat(),
                                  "end": end.replace(tzinfo=ALGIERS).isoformat(), "travel_in_minutes": travel if i == 0 else 0,
                                  "ha": round(ha, 1), "expected_tonnes": round(ha * j.yield_t_ha, 1),
                                  "days_late": max(0, (d - j.ready).days)})
                    t = end
            prev = loc
        out.append({"combine_id": m.id, "label": m.label, "items": items})
    return out


def kpis(prob: Problem, res: Result) -> dict:
    s = prob.settings
    jobs = {j.id: j for j in prob.jobs}
    harvested = {j.id: 0 for j in prob.jobs}
    last_day: dict[str, date] = {}
    loss_t, t_days, t_sum = 0.0, 0.0, 0.0
    for r in res.records:
        j = jobs[r["field_id"]]
        late = max(0, (r["date"] - j.ready).days)
        tonnes = r["u"] / UNIT * j.yield_t_ha
        loss_t += tonnes * j.loss_rate * late
        t_days += tonnes * late
        t_sum += tonnes
        harvested[j.id] += r["u"]
        last_day[j.id] = max(last_day.get(j.id, r["date"]), r["date"])
    end = prob.days[-1]
    unharvested_t, waits, small_waits, over = 0.0, [], [], []
    for j in prob.jobs:
        left = j.area_u - harvested[j.id]
        if left > 0:
            late = (end - j.ready).days + 1 + s["unharvested_penalty_days"]
            unharvested_t += left / UNIT * j.yield_t_ha
            loss_t += left / UNIT * j.yield_t_ha * j.loss_rate * late
            wait = late
        else:
            wait = max(0, (last_day[j.id] - j.ready).days)
        waits.append((wait, j.area_u))
        if j.small:
            small_waits.append(wait)
        if j.guarantee is not None:
            over.append((max(0, wait - j.guarantee), j.small))
    waits_sorted = sorted(w for w, _ in waits)
    transfers, km = 0, 0.0
    for m in prob.machines:
        prev = m.home
        for d in prob.days:
            loc = res.location[m.id].get(d, prev)
            if loc != prev:
                transfers += 1
                km += prob.km(prev, loc)
            prev = loc
    total_t = sum(j.area_u / UNIT * j.yield_t_ha for j in prob.jobs)
    return {
        "expected_loss_t": round(loss_t, 1),
        "expected_loss_usd": round(loss_t * s["price_usd_per_t"]),
        "loss_share_pct": round(100 * loss_t / total_t, 2),
        "avg_delay_per_tonne_days": round(t_days / t_sum, 2) if t_sum else 0.0,   # how long harvested grain waited
        "avg_days_late": round(sum(w * a for w, a in waits) / sum(a for _, a in waits), 2),   # until a field is finished
        "p95_days_late": waits_sorted[int(0.95 * (len(waits_sorted) - 1))],
        "max_wait_small_farm_days": max(small_waits) if small_waits else 0,
        "avg_wait_small_farm_days": round(sum(small_waits) / len(small_waits), 2) if small_waits else 0,
        "fields_scheduled": sum(1 for j in prob.jobs if harvested[j.id] >= j.area_u),
        "fields_unscheduled": sum(1 for j in prob.jobs if harvested[j.id] < j.area_u),
        "unharvested_t": round(unharvested_t, 1),
        "guarantee_days_small": s["guarantee_days_small"], "guarantee_days": s["guarantee_days"],
        "fields_over_guarantee": sum(1 for o, _ in over if o > 0),
        "small_fields_over_guarantee": sum(1 for o, sm in over if o > 0 and sm),
        "days_over_guarantee_total": sum(o for o, _ in over),
        "max_days_over_guarantee": max((o for o, _ in over), default=0),
        "late_registrations": sum(1 for j in prob.jobs if j.guarantee is None),
        "combine_transfers": transfers,
        "combine_transfer_km": round(km),
        # filled by later steps (truck dispatcher, simulator):
        "combine_idle_hours": None, "truck_queue_hours": None, "truck_km": None,
    }


def check_feasibility(prob: Problem, res: Result) -> list[str]:
    """Independent check of a plan against the physical rules. Empty list = feasible."""
    s = prob.settings
    jobs = {j.id: j for j in prob.jobs}
    machines = {m.id: m for m in prob.machines}
    errs = []
    done: dict[str, int] = {}
    used: dict[tuple, int] = {}
    for r in res.records:
        j, c, d = jobs[r["field_id"]], machines[r["combine_id"]], r["date"]
        if d not in j.ok_days:
            errs.append(f"{j.id} harvested on {d}: not ripe or not dry")
        if d in c.down:
            errs.append(f"{c.id} works on {d} while broken")
        if res.location[c.id].get(d) != j.commune:
            errs.append(f"{c.id} harvests {j.id} in {j.commune} on {d} but is located in {res.location[c.id].get(d)}")
        done[j.id] = done.get(j.id, 0) + r["u"]
        used[c.id, d] = used.get((c.id, d), 0) + r["u"]
    for jid, u in done.items():
        if u > jobs[jid].area_u:
            errs.append(f"{jid} harvested {u / UNIT} ha > area {jobs[jid].area_u / UNIT} ha")
    for c in prob.machines:
        prev = c.home
        for d in prob.days:
            loc = res.location[c.id].get(d, prev)
            cap = day_capacity(c, d, loc != prev, s)
            if used.get((c.id, d), 0) > cap:
                errs.append(f"{c.id} on {d}: {used[c.id, d] / UNIT} ha > capacity {cap / UNIT} ha")
            prev = loc
    return errs
