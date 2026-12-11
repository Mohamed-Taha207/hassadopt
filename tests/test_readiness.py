import copy
from datetime import date

from engine.calibrate import effective_gdd
from engine.config import get_settings
from engine.readiness import daily_gdd, predict_all, predict_field, ripeness_list
from sim.scenario import build_scenario

SC = build_scenario("t", 42)
S = get_settings(use_calibration=False)        # tests never depend on a local calibration file
W = SC["weather"]


def _weather_with(fn):
    """Copy of the scenario weather, with fn(date_str, i, w) applied to every day."""
    w = copy.deepcopy(W)
    for i, d in enumerate(w["dates"]):
        fn(d, i, w)
    return w


def test_every_field_gets_a_window_inside_the_season():
    for p in predict_all(SC["fields"], W, S).values():
        assert "2026-05-01" <= p["ready_from"] <= p["maturity_date"] <= p["ready_to"] <= "2026-07-31"


def test_barley_ripens_before_durum():
    preds = predict_all(SC["fields"], W, S)
    crop = {f["id"]: f["crop"] for f in SC["fields"]}

    def median(c):
        ds = sorted(p["maturity_date"] for i, p in preds.items() if crop[i] == c)
        return ds[len(ds) // 2]

    assert median("barley") < median("durum_wheat")


def test_temperature_cap():
    assert daily_gdd(40, 20, S) == 25          # (30 + 20) / 2, not (40 + 20) / 2
    assert daily_gdd(-3, -9, S) == 0


def test_irrigated_ripens_earlier_in_a_normal_year():
    f = dict(SC["fields"][0], irrigated=False)
    assert predict_field(dict(f, irrigated=True), W, S)["maturity_date"] <= predict_field(f, W, S)["maturity_date"]


def test_drought_forces_early_ripening_and_cuts_rainfed_yield_only():
    f = dict(SC["fields"][0], irrigated=False)
    dry = _weather_with(lambda d, i, w: w["precip"].__setitem__(i, 0.0))
    normal, drought = predict_field(f, W, S), predict_field(f, dry, S)
    assert drought["maturity_date"] < normal["maturity_date"]                 # "echaudage"
    assert drought["drivers"]["drought_days"] > 0
    assert drought["expected_yield_t_ha"] == S["yield_floor_t_ha"]            # no rain -> floor yield
    irrigated = predict_field(dict(f, irrigated=True), dry, S)
    assert irrigated["expected_yield_t_ha"] == f["yield_t_per_ha"]            # irrigation protects yield
    assert irrigated["drivers"]["drought_days"] == 0


def test_heat_wave_brings_ripeness_earlier():
    f = SC["fields"][0]
    hot = _weather_with(lambda d, i, w: w["tmax"].__setitem__(i, 38.0) if "2026-05-01" <= d else None)
    assert predict_field(f, hot, S)["maturity_date"] < predict_field(f, W, S)["maturity_date"]
    assert predict_field(f, hot, S)["drivers"]["heat_stress_days"] > 0


def test_storm_day_is_not_harvestable():
    p = predict_field(dict(SC["fields"][0], sowing_date="2025-11-15"), W, S)
    assert p["ready_from"] <= "2026-06-20"
    assert "2026-06-20" not in p["harvestable_days"] and "2026-06-21" not in p["harvestable_days"]


def test_registration_without_sowing_date_is_rejected():
    import pytest
    from engine.readiness import validate_field
    f = SC["fields"][0]
    assert validate_field(f, today=date(2026, 3, 1)) == []
    errs = validate_field(dict(f, sowing_date=None))
    assert any(e.startswith("SOWING_DATE_REQUIRED") for e in errs)
    assert any(e.startswith("SOWING_DATE_IN_FUTURE") for e in validate_field(f, today=date(2025, 10, 1)))
    assert any(e.startswith("SOWING_DATE_OUT_OF_SEASON") for e in validate_field(dict(f, sowing_date="2026-06-01")))
    assert any(e.startswith("CROP_INVALID") for e in validate_field(dict(f, crop="maize")))
    assert any(e.startswith("LOCATION_INVALID") for e in validate_field(dict(f, lon=2.35, lat=48.85)))
    with pytest.raises(ValueError):
        predict_field(dict(f, sowing_date=None), W, S)


def test_early_guess_is_close_and_less_confident():
    truth = predict_all(SC["fields"], W, S)
    guess = predict_all(SC["fields"], W, S, as_of=date(2026, 5, 10))
    errs = [abs((date.fromisoformat(guess[i]["maturity_date"]) - date.fromisoformat(truth[i]["maturity_date"])).days)
            for i in truth]
    assert sum(errs) / len(errs) < 5
    assert sum(p["confidence"] for p in guess.values()) < sum(p["confidence"] for p in truth.values())


def test_ripeness_list_is_sorted_and_names_the_farmers():
    rows = ripeness_list(SC, predict_all(SC["fields"], W, S))
    assert len(rows) == 200
    assert [r["maturity_date"] for r in rows] == sorted(r["maturity_date"] for r in rows)
    assert all(r["farmer_name"] and r["farmer_phone"] for r in rows)


def test_calibration_round_trip():
    """Back-calculate a target from a known sowing/harvest pair, then predict: same day back."""
    f = dict(SC["fields"][0], crop="durum_wheat", variety="X", irrigated=False, sowing_date="2025-12-01")
    target = effective_gdd(W, date(2025, 12, 1), date(2026, 6, 20), S)
    s2 = get_settings({"gdd_to_maturity": {"durum_wheat": target}}, use_calibration=False)
    got = date.fromisoformat(predict_field(f, W, s2)["maturity_date"])
    assert abs((got - date(2026, 6, 20)).days) <= 1


def test_all_registration_crops_are_supported():
    from engine.crops import CROP_CODES, label
    assert CROP_CODES == ["durum_wheat", "soft_wheat", "barley", "triticale", "oats"]
    assert label("triticale", "ar") == "تريتيكال" and label("oats", "fr") == "Avoine"
    s = get_settings(use_calibration=False)
    for c in CROP_CODES:
        assert c in s["gdd_to_maturity"] and c in s["loss_rate_per_day"]
        p = predict_field(dict(SC["fields"][0], crop=c, variety=None), W, s)
        assert p["maturity_date"] and p["expected_tonnes"] > 0
    assert {f["crop"] for f in SC["fields"]} == set(CROP_CODES)
