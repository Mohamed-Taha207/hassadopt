import json

from sim.scenario import build_scenario, validate


def test_same_seed_gives_identical_scenario():
    a = json.dumps(build_scenario("t", 42), sort_keys=True)
    b = json.dumps(build_scenario("t", 42), sort_keys=True)
    assert a == b


def test_different_seed_changes_data():
    assert build_scenario("t", 1)["fields"] != build_scenario("t", 2)["fields"]


def test_scenario_is_valid_and_complete():
    sc = build_scenario("t", 42)
    assert validate(sc) == []
    assert len(sc["fields"]) == 200 and len(sc["requests"]) == 200
    assert len(sc["combines"]) == 12 and len(sc["trucks"]) == 40 and len(sc["centres"]) == 5
    assert len(sc["weather"]["dates"]) == 273          # 2025-11-01 .. 2026-07-31
    farmers = {u["id"] for u in sc["users"] if u["role"] == "farmer"}
    assert {f["owner_id"] for f in sc["fields"]} == farmers   # every farmer owns a field


def test_weather_is_seasonal():
    w = build_scenario("t", 42)["weather"]
    mean = lambda m: sum((a + b) / 2 for d, a, b in zip(w["dates"], w["tmax"], w["tmin"])
                         if int(d[5:7]) == m) / sum(1 for d in w["dates"] if int(d[5:7]) == m)
    assert 2 < mean(1) < 8 and 23 < mean(7) < 29
    assert w["precip"][w["dates"].index("2026-06-20")] == 15.0   # scripted storm
