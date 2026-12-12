"""Run the planners on a scenario and compare them.

    python -m engine.plan                         # baseline + optimized, full season
    python -m engine.plan --mode baseline
    python -m engine.plan --time-limit 30

Saves data/plans/<scenario>_<mode>.json in the shape of the API contract
(plan header + KPIs + combine schedule + field assignments).
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from .allocator import plan_optimized
from .baseline import plan_baseline
from .config import get_settings
from .planning import UNIT, Problem, Result, build_problem, combine_schedule, kpis
from .readiness import load_scenario, predict_all
from .slots import plan_slots

PLAN_DIR = Path(__file__).resolve().parents[1] / "data" / "plans"


def field_assignments(prob: Problem, res: Result) -> dict:
    """What the farmer page needs: which combine(s), which day(s)."""
    out: dict[str, dict] = {}
    for r in sorted(res.records, key=lambda r: r["date"]):
        a = out.setdefault(r["field_id"], {"combine_ids": [], "dates": [], "ha": 0.0})
        if r["combine_id"] not in a["combine_ids"]:
            a["combine_ids"].append(r["combine_id"])
        if r["date"].isoformat() not in a["dates"]:
            a["dates"].append(r["date"].isoformat())
        a["ha"] = round(a["ha"] + r["u"] / UNIT, 1)
    return out


def to_plan_json(prob: Problem, res: Result, scenario: dict, workers: int | None = None) -> dict:
    """The plan in the API contract's shape: combines, then the collection-centre slots for their grain
    (baseline plans get today's practice for the slots too, so the comparison stays end to end)."""
    sched = combine_schedule(prob, res)
    sl = plan_slots(sched, scenario, prob.settings, res.mode, prob.days[0], workers or 4)
    k = kpis(prob, res)
    k.update(sl["kpis"])
    return {
        "id": f"pln_{scenario['id']}_{res.mode}",
        "mode": res.mode,
        "horizon": {"from": prob.days[0].isoformat(), "to": prob.days[-1].isoformat()},
        "scope": {"wilaya_codes": [scenario["wilaya_code"]]},
        "status": "done",
        "solver": res.solver,
        "kpis": k,
        "combine_schedule": sched,
        "field_assignments": field_assignments(prob, res),
        "combine_locations": {c: {d.isoformat(): k for d, k in v.items()} for c, v in res.location.items()},
        "centre_slots": sl["slots"],
        "field_centres": sl["field_centres"],
        "slot_solver": sl["solver"],
    }


def run(scenario_name: str, modes: list[str], time_limit: float | None = None, settings: dict | None = None):
    sc = load_scenario(scenario_name)
    s = settings or get_settings()
    preds = predict_all(sc["fields"], sc["weather"], s)
    prob = build_problem(sc, preds, s)
    results = {}
    base = plan_baseline(prob)
    if "baseline" in modes:
        results["baseline"] = base
    if "optimized" in modes:
        results["optimized"] = plan_optimized(prob, time_limit_s=time_limit)
    return sc, prob, results


def main() -> None:
    p = argparse.ArgumentParser(description="Plan the harvest: FCFS baseline vs optimizer.")
    p.add_argument("--scenario", default="setif_2026_demo")
    p.add_argument("--mode", choices=["both", "baseline", "optimized"], default="both")
    p.add_argument("--time-limit", type=float, default=None, help="solver seconds (default from config)")
    a = p.parse_args()
    modes = ["baseline", "optimized"] if a.mode == "both" else [a.mode]
    sc, prob, results = run(a.scenario, modes, a.time_limit)
    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    plans = {}
    for mode, res in results.items():
        plans[mode] = to_plan_json(prob, res, sc)
        (PLAN_DIR / f"{a.scenario}_{mode}.json").write_text(json.dumps(plans[mode], indent=2), encoding="utf-8")

    area = sum(j.area_u for j in prob.jobs) / UNIT
    cap = sum(c.cap_u for c in prob.machines) / UNIT
    print(f"Harvest plan - {a.scenario}: {len(prob.jobs)} fields, {area:,.0f} ha, {len(prob.machines)} combines "
          f"({cap:,.0f} ha/day together), horizon {prob.days[0]} -> {prob.days[-1]} ({len(prob.days)} days)")
    keys = ["fields_over_guarantee", "small_fields_over_guarantee", "days_over_guarantee_total",   # goal 1
            "max_days_over_guarantee", "avg_wait_small_farm_days", "max_wait_small_farm_days",
            "expected_loss_t", "expected_loss_usd", "loss_share_pct", "avg_delay_per_tonne_days",  # goal 2
            "avg_days_late", "p95_days_late", "fields_unscheduled", "unharvested_t",
            "combine_transfers", "combine_transfer_km",                                           # goal 3
            "truck_loads", "truck_queue_hours", "loads_waiting_over_1h", "truck_km"]              # centre slots
    print(f"{'KPI':<28}" + "".join(f"{m:>14}" for m in plans))
    for k in keys:
        print(f"{k:<28}" + "".join(f"{plans[m]['kpis'][k]:>14,}" for m in plans))
    if "optimized" in plans:
        sv = plans["optimized"]["solver"]
        k = plans["optimized"]["kpis"]
        print(f"promise: small farms within {k['guarantee_days_small']} days of ripe, others within "
              f"{k['guarantee_days']} ({k['late_registrations']} late registrations have no promise)")
        print(f"solver: {sv['name']} - {sv['windows']} windows of {sv['window_days']} days, goals in order "
              + ", ".join(f"{g} ({sv['optimal_windows'][g]} proven best)" for g in sv["goals_in_order"])
              + f", {sv['time_s']} s")
        if "baseline" in plans:
            b, o = plans["baseline"]["kpis"], plans["optimized"]["kpis"]
            saved = b["expected_loss_t"] - o["expected_loss_t"]
            print(f"=> optimizer saves {saved:,.1f} t of grain (${saved * prob.settings['price_usd_per_t']:,.0f}) "
                  f"= {100 * saved / b['expected_loss_t']:.0f}% of the baseline loss")
    print(f"Saved plans to {PLAN_DIR}")


if __name__ == "__main__":
    main()
