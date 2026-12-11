from engine.allocator import plan_optimized
from engine.baseline import plan_baseline
from engine.config import get_settings
from engine.planning import build_problem, check_feasibility, combine_schedule, kpis
from engine.readiness import predict_all
from sim.scenario import build_scenario

S = get_settings(use_calibration=False)
SC = build_scenario("t", 42)
PREDS = predict_all(SC["fields"], SC["weather"], S)


def small_problem(n_fields=40, n_combines=3):
    sc = dict(SC, fields=SC["fields"][:n_fields], combines=SC["combines"][:n_combines])
    return build_problem(sc, PREDS, S)


def test_baseline_is_feasible_and_harvests_everything():
    prob = small_problem()
    res = plan_baseline(prob)
    assert check_feasibility(prob, res) == []
    assert kpis(prob, res)["fields_unscheduled"] == 0


def test_optimizer_is_feasible_and_not_worse_than_baseline():
    prob = small_problem()
    base = kpis(prob, plan_baseline(prob))
    res = plan_optimized(prob, window=5, commit=2, time_per_window=1.0, workers=4)
    assert check_feasibility(prob, res) == []
    opt = kpis(prob, res)
    assert opt["fields_unscheduled"] == 0
    assert opt["days_over_guarantee_total"] <= base["days_over_guarantee_total"]   # goal 1 first
    assert opt["expected_loss_t"] <= base["expected_loss_t"] + 0.5                 # then goal 2


def test_promise_depends_on_size_and_registration_date():
    prob = small_problem()
    s = prob.settings
    for j in prob.jobs:
        f = next(f for f in SC["fields"] if f["id"] == j.id)
        if f["registered_at"] > "2026-" + s["registration_deadline_mmdd"]:
            assert j.guarantee is None
        else:
            assert j.guarantee == (s["guarantee_days_small"] if j.small else s["guarantee_days"])


def test_no_harvest_on_storm_days():
    prob = small_problem()
    res = plan_optimized(prob, window=5, commit=2, time_per_window=1.0, workers=4)
    storm_days = {r["date"].isoformat() for r in res.records} & {"2026-06-20", "2026-06-21"}
    assert storm_days == set()


def test_feasibility_checker_catches_violations():
    prob = small_problem()
    res = plan_baseline(prob)
    r = dict(res.records[0], u=10 ** 6)                     # absurd amount
    res.records[0] = r
    assert any("capacity" in e or "area" in e for e in check_feasibility(prob, res))


def test_schedule_has_clock_times_inside_the_day():
    prob = small_problem()
    sched = combine_schedule(prob, plan_baseline(prob))
    items = [it for c in sched for it in c["items"]]
    assert items and all(it["start"] < it["end"] for it in items)
    assert all("08:00" <= it["start"][11:] <= "23:59" for it in items)
