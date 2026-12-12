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
    "unharvested_penalty_days": 7,
    # --- collection-centre slots (step 8; enough trucks assumed) ---------------------------
    "truck_load_t": 10.0,              # grain per truckload (tractor-trailers and small trucks)
    "truck_speed_kmh": 50.0,
    "centre_check_minutes": 15,        # weighing + moisture/impurity sample, on top of unloading
    "slot_seconds_per_day": 2.0,       # solver time per day of loads
    # --- the real queue: a farmer's own date needs proof when it is much earlier than the guess ----
    "proof_threshold_days": 3,         # claimed date more than this many days before the guessed ripe day
    "proof_deadline_days": 3,          # days to send the proof, else the guess is kept
    "proof_max_age_hours": 48,         # a video/photo must have been taken this recently
    "proof_max_mb": 50,
    "proof_min_gps_points": 3,
    "proof_gps_inside_share": 0.8,     # share of GPS points that must fall on the field
    "visit_after_rejections": 2,       # after this many rejected proofs, only a visit is accepted
    "proof_spot_check_share": 0.1,     # accepted videos/photos also checked by a visit
    # --- season simulator (step 9) ----------------------------------------------------------
    "sim_truth_sigma_days": 3.0,       # true ripe day = guess + normal noise (the guesser is an approximation)
    "sim_claim_probability": 0.7,      # share of farmers who claim their real date (real queue on)
    "sim_proof_delay_days": 1,         # days between ripeness and an accepted proof
    "sim_reply_probability": 0.9,      # farmers who answer "not ripe yet" to a "combine tomorrow" notice
    # --- re-planner (step 10) ----------------------------------------------------------------
    "replan_on_events": True,          # a storm, a breakdown or a repair starts a re-plan of the published plan
    "replan_freeze_days": 1,           # tomorrow's jobs (already announced) stay unless an event makes them impossible
    "replan_commit_far": 7,            # beyond the first week, re-plan in 7-day steps (faster)     # grain still standing at the window end: charged this many extra days
    "solver_seconds_per_window": 6.0,  # each 7-day window; below ~5 s plans get clearly worse (25 windows = 2.5 min)
    "solver_min_stage_s": 1.0,         # minimum time for each goal of a window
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
