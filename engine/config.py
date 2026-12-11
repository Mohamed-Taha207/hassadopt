"""Default engine parameters.

Every value is a PLACEHOLDER unless a source is given: calibrate with ITGC / OAIC
data before real use. If data/calibration.json exists (written by
`python -m engine.calibrate`), its degree-day targets replace the defaults.
"""
import copy
import json
from pathlib import Path

CALIBRATION_FILE = Path(__file__).resolve().parents[1] / "data" / "calibration.json"

DEFAULT_SETTINGS = {
    # --- readiness: growing degree days (base 0 C) ------------------------------------
    "gdd_base_c": 0.0,
    "gdd_tmax_cap_c": 30.0,            # above ~30 C development stops speeding up
    "gdd_to_maturity": {               # degree-days from sowing to harvest ripeness (placeholders)
        "barley": 1700.0, "triticale": 1750.0, "oats": 1800.0, "soft_wheat": 2000.0, "durum_wheat": 2100.0,
    },
    "variety_gdd_factor": {},          # e.g. {"Waha": 0.97} for an early variety; 1.0 when missing
    "irrigated_gdd_factor": 0.97,      # irrigated crops ripen slightly earlier (placeholder)
    "gdd_uncertainty": 0.04,           # ready window = target x (1 -/+ this)
    # --- stress during grain filling (forced early ripening, "echaudage") ---------------
    "grain_filling_from": 0.65,        # share of the target after which grain filling starts
    "heat_stress_tmax_c": 32.0,        # a day this hot speeds up ripening ...
    "heat_stress_factor": 1.5,         # ... by this factor
    "drought_window_days": 30,         # rainfed only: less than X mm of rain over this window ...
    "drought_rain_mm": 10.0,
    "drought_factor": 1.15,            # ... speeds up ripening by this factor
    # --- harvestability ---------------------------------------------------------------
    "rain_block_mm": 2.0,              # no harvesting on a day (or the day after) with >= this rain
    # --- yield (rainfed): French & Schultz water-limited yield ----------------------------
    "wue_kg_per_ha_mm": 20.0,          # kg of grain per ha per mm of season rain ...
    "wue_evaporation_mm": 110.0,       # ... above this much rain lost to evaporation
    "yield_floor_t_ha": 0.5,
    # potential yield when the field has no own figure (new registrations): Setif averages per crop
    "potential_yield_t_ha": {"durum_wheat": 2.4, "soft_wheat": 2.3, "barley": 2.0, "triticale": 2.6, "oats": 1.7},
    "irrigated_yield_factor": 1.8,
    # --- losses -------------------------------------------------------------------------
    # Share of standing grain lost per day of delay after ripeness.
    # Source: DPIRD Western Australia trials (wheat 0.2-0.5 %/day, barley ~0.5 %/day).
    "loss_rate_per_day": {"barley": 0.005, "triticale": 0.004, "oats": 0.005,
                          "soft_wheat": 0.003, "durum_wheat": 0.003},   # triticale/oats: placeholders
    "price_usd_per_t": 300.0,          # import replacement cost (2026 tenders: 268-327 $/t)
    # --- allocator (step 3) -------------------------------------------------------------
    "work_hours_per_day": 11.0,        # combine working day 08:00-19:00
    "day_start_hour": 8,
    "intra_commune_move_min": 15,      # minutes between two fields of the same commune
    "transfer_capacity_loss": 0.3,     # share of a day's capacity lost when a combine changes commune
    "road_factor": 1.3,                # road km = straight-line km x this
    "road_speed_kmh": 40.0,            # combine moving by road / on a lowbed
    "small_farm_ha": 10.0,
    # the promise to farmers: harvested within N days of the field being ripe
    "guarantee_days_small": 5,         # small farms (<= small_farm_ha)
    "guarantee_days": 10,              # every other field
    "registration_deadline_mmdd": "03-31",   # registered later = still harvested, but without the promise
    "unharvested_penalty_days": 7,     # grain still standing at the window end: charged this many extra days
    "solver_time_limit_s": 100,        # whole season; split over the rolling windows
}


def get_settings(overrides: dict | None = None, use_calibration: bool = True) -> dict:
    """Defaults, then calibration file (if any), then explicit overrides."""
    s = copy.deepcopy(DEFAULT_SETTINGS)
    s["calibration_source"] = None
    if use_calibration and CALIBRATION_FILE.exists():
        cal = json.loads(CALIBRATION_FILE.read_text(encoding="utf-8"))
        s["gdd_to_maturity"].update(cal.get("gdd_to_maturity", {}))
        s["calibration_source"] = cal.get("source")
    for k, v in (overrides or {}).items():
        if isinstance(v, dict) and isinstance(s.get(k), dict):
            s[k].update(v)
        else:
            s[k] = v
    return s
