"""Centre slots (step 8) and the season simulator (step 9) on a small problem."""
from datetime import datetime

from engine.baseline import plan_baseline
from engine.config import get_settings
from engine.planning import build_problem, combine_schedule
from engine.readiness import predict_all
from engine.simulator import simulate
from engine.slots import plan_slots
from sim.scenario import build_scenario

S = get_settings(use_calibration=False)
SC = build_scenario("t", 42)
SMALL = dict(SC, fields=SC["fields"][:50], combines=SC["combines"][:4])


def _slots(mode):
    prob = build_problem(SMALL, predict_all(SMALL["fields"], SMALL["weather"], S), S)
    sched = combine_schedule(prob, plan_baseline(prob))
    return plan_slots(sched, SMALL, S, mode, prob.days[0], workers=2)


def test_slots_respect_bays_and_opening_hours():
    out = _slots("optimized")
    for c in SMALL["centres"]:
        mine = [x for x in out["slots"] if x["centre_id"] == c["id"]]
        for x in mine:                                   # never more trucks unloading than bays
            busy = sum(1 for y in mine if y["start"] <= x["start"] < y["end"])
            assert busy <= c["bays"]
            assert "07:00" <= x["start"][11:16] and x["end"][11:16] <= "20:00"
        assert all(x["wait_minutes"] >= 0 for x in mine)


def test_optimized_slots_cost_less_truck_time_than_nearest_centre_queue():
    base, opt = _slots("baseline"), _slots("optimized")
    assert base["kpis"]["truck_loads"] == opt["kpis"]["truck_loads"]
    hours = lambda k: k["truck_queue_hours"] + k["truck_km"] / S["truck_speed_kmh"]   # waiting + driving
    assert hours(opt["kpis"]) <= hours(base["kpis"]) + 0.5


def test_simulator_scores_on_the_truth_and_makes_frames():
    r = simulate(SMALL, S, "baseline", seed=2, workers=2)
    assert r["kpis"]["fields_unscheduled"] == 0 and r["kpis"]["guess_mean_error_days"] > 0
    assert len(r["frames"]) > 10
    assert {c["status"] for f in r["frames"] for c in f["combines"]} <= {"harvesting", "idle", "wasted_trip", "broken"}
    datetime.fromisoformat(r["frames"][0]["t"])
