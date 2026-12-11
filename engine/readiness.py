"""Module 1 - Readiness estimator ("the guesser").

For every registered field it predicts WHEN the crop will be ripe and HOW MUCH
grain to expect. Output: one prediction per field, plus a "ripeness list"
(farmer, field, expected ripe day) sorted by date.

Method (explainable, no machine learning):
  1. Growing degree days since sowing:  GDD += max(0, (min(Tmax,30) + min(Tmin,30))/2 - 0)
  2. Ripe when GDD reaches the target of the crop (x variety factor, x irrigated factor).
     Window = dates when GDD reaches target x (1 - 4%) and target x (1 + 4%).
  3. Stress during grain filling (after 65% of the target): very hot days (Tmax >= 32 C)
     and, for rainfed fields, a dry month (< 10 mm in 30 days) speed up ripening.
  4. Yield (rainfed) = min(field potential, 20 kg/ha per mm of season rain above 110 mm).
  5. Harvestable days = days without >= 2 mm of rain on that day or the day before.
  0. Registration is validated first (validate_field): no sowing date -> rejected.
  6. Guessing (--as-of): weather is known up to that date; after it, climate normals.
     The further the guess, the lower the confidence.

Usage:
    python -m engine.readiness                                  # full season, scenario weather
    python -m engine.readiness --as-of 2026-05-10               # a guess made on 10 May
    python -m engine.readiness --weather open-meteo             # real weather (needs internet)
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import deque
from datetime import date, timedelta
from pathlib import Path

from .config import get_settings
from .weather import normal_day, weather_by_commune

ROOT = Path(__file__).resolve().parents[1]
SCENARIO_DIR = ROOT / "data" / "scenarios"
PRED_DIR = ROOT / "data" / "predictions"


# --- building blocks ----------------------------------------------------------------
def daily_gdd(tmax: float, tmin: float, s: dict) -> float:
    """Degree-days of one day, with temperatures capped (development stops speeding up)."""
    cap = s["gdd_tmax_cap_c"]
    return max(0.0, (min(tmax, cap) + min(tmin, cap)) / 2 - s["gdd_base_c"])


def _index(weather: dict, cache: dict) -> dict:
    key = id(weather)
    if key not in cache:
        cache[key] = {date.fromisoformat(d): (tx, tn, p) for d, tx, tn, p in
                      zip(weather["dates"], weather["tmax"], weather["tmin"], weather["precip"])}
    return cache[key]


def _day(idx: dict, d: date, as_of: date | None) -> tuple[float, float, float, bool]:
    """(tmax, tmin, rain, observed?) - observed weather if known, else climate normal."""
    v = idx.get(d)
    if v is not None and (as_of is None or d <= as_of) and None not in v:
        return v[0], v[1], v[2], True
    tx, tn, p = normal_day(d)
    return tx, tn, p, False


def gdd_target(field: dict, s: dict) -> float:
    t = s["gdd_to_maturity"].get(field["crop"], 2000.0)
    t *= s["variety_gdd_factor"].get(field.get("variety") or "", 1.0)
    if field.get("irrigated"):
        t *= s["irrigated_gdd_factor"]
    return t


ALGERIA_BBOX = {"lon": (-8.7, 12.0), "lat": (18.9, 37.2)}


def validate_field(field: dict, today: date | None = None) -> list[str]:
    """Registration rules. The platform REJECTS a registration with any error.
    The sowing date is mandatory: without it there is no prediction."""
    from .crops import CROP_CODES
    errs = []
    sd = field.get("sowing_date")
    if not sd:
        errs.append("SOWING_DATE_REQUIRED: the sowing date is mandatory")
    else:
        try:
            d = date.fromisoformat(sd)
            if today and d > today:
                errs.append("SOWING_DATE_IN_FUTURE: the sowing date cannot be after today")
            if not (9 <= d.month <= 12 or 1 <= d.month <= 3):
                errs.append("SOWING_DATE_OUT_OF_SEASON: cereals are sown between September and March")
        except (TypeError, ValueError):
            errs.append("SOWING_DATE_INVALID: use YYYY-MM-DD")
    if field.get("crop") not in CROP_CODES:
        errs.append(f"CROP_INVALID: crop must be one of {CROP_CODES}")
    area = field.get("area_ha")
    if not isinstance(area, (int, float)) or not (0 < area <= 5000):
        errs.append("AREA_INVALID: area must be between 0 and 5000 ha")
    lon, lat = field.get("lon"), field.get("lat")
    if lon is None or lat is None or not (ALGERIA_BBOX["lon"][0] <= lon <= ALGERIA_BBOX["lon"][1]
                                          and ALGERIA_BBOX["lat"][0] <= lat <= ALGERIA_BBOX["lat"][1]):
        errs.append("LOCATION_INVALID: the field must be located in Algeria")
    if not isinstance(field.get("irrigated"), bool):
        errs.append("IRRIGATED_REQUIRED: answer yes or no")
    return errs


# --- the model ---------------------------------------------------------------------
def predict_field(field: dict, weather: dict, settings: dict | None = None,
                  as_of: date | None = None, _cache: dict | None = None) -> dict:
    """Prediction for one field (shaped like the API contract's `prediction`, plus `drivers`)."""
    s = settings or get_settings()
    cache = _cache if _cache is not None else {}
    idx = _index(weather, cache)
    if not field.get("sowing_date"):
        raise ValueError(f"{field.get('id')}: SOWING_DATE_REQUIRED (registration should have been rejected)")
    sowing = date.fromisoformat(field["sowing_date"])
    irrigated = bool(field.get("irrigated"))

    target = gdd_target(field, s)
    u = s["gdd_uncertainty"]
    thresholds = {"from": target * (1 - u), "mid": target, "to": target * (1 + u)}
    fill_from = s["grain_filling_from"] * target
    hits: dict[str, date | None] = {"from": None, "mid": None, "to": None}

    gdd, season_rain, heat_days, drought_days, guessed_days = 0.0, 0.0, 0, 0, 0
    window = deque(maxlen=s["drought_window_days"])
    d, end = sowing, sowing + timedelta(days=330)
    while d <= end and hits["to"] is None:
        tx, tn, rain, observed = _day(idx, d, as_of)
        window.append(rain)
        g = daily_gdd(tx, tn, s)
        if gdd >= fill_from:                                    # grain filling: stress matters
            if tx >= s["heat_stress_tmax_c"]:
                g *= s["heat_stress_factor"]
                heat_days += hits["mid"] is None
            if (not irrigated and len(window) == window.maxlen
                    and sum(window) < s["drought_rain_mm"]):
                g *= s["drought_factor"]
                drought_days += hits["mid"] is None
        gdd += g
        if hits["mid"] is None:
            season_rain += rain
            guessed_days += not observed
        for k, thr in thresholds.items():
            if hits[k] is None and gdd >= thr:
                hits[k] = d
        d += timedelta(days=1)

    # yield: rainfed fields are limited by season rain (French & Schultz)
    potential = field.get("yield_t_per_ha") or (s["potential_yield_t_ha"][field["crop"]]
                                                * (s["irrigated_yield_factor"] if irrigated else 1.0))
    if irrigated:
        y = potential
    else:
        water_limited = s["wue_kg_per_ha_mm"] / 1000 * (season_rain - s["wue_evaporation_mm"])
        y = min(potential, max(s["yield_floor_t_ha"], water_limited))

    # confidence: lower when the path to ripeness was guessed, not observed
    if hits["mid"] is None:
        conf = 0.2
    else:
        days_to_mid = max(1, (hits["mid"] - sowing).days)
        conf = 0.9 - 0.6 * guessed_days / days_to_mid
    window_days = []
    if hits["from"]:
        prev_rain = _day(idx, hits["from"] - timedelta(days=1), as_of)[2]
        for k in range(31):
            day = hits["from"] + timedelta(days=k)
            tx, tn, rain, observed = _day(idx, day, as_of)
            if not observed or (rain < s["rain_block_mm"] and prev_rain < s["rain_block_mm"]):
                window_days.append(day.isoformat())       # unknown weather counts as workable
            prev_rain = rain

    iso = lambda x: x.isoformat() if x else None
    return {
        "field_id": field["id"],
        "ready_from": iso(hits["from"]),
        "maturity_date": iso(hits["mid"]),
        "ready_to": iso(hits["to"]),
        "harvestable_days": window_days,
        "expected_yield_t_ha": round(y, 2),
        "expected_tonnes": round(field["area_ha"] * y, 2),
        "loss_rate_per_day": s["loss_rate_per_day"].get(field["crop"], 0.003),
        "confidence": round(max(0.1, conf), 2),
        "drivers": {
            "sowing_date": sowing.isoformat(),
            "gdd_target": round(target),
            "season_rain_mm": round(season_rain),
            "heat_stress_days": heat_days,
            "drought_days": drought_days,
            "guessed_weather_days": guessed_days,
        },
    }


def predict_all(fields: list[dict], weather, settings: dict | None = None,
                as_of: date | None = None) -> dict[str, dict]:
    """weather = one series for all fields, or a dict {commune: series}."""
    s = settings or get_settings()
    cache: dict = {}
    per_commune = isinstance(weather, dict) and "dates" not in weather
    return {f["id"]: predict_field(f, weather[f["commune"]] if per_commune else weather,
                                   s, as_of=as_of, _cache=cache) for f in fields}


# --- the output list: farmers and their expected ripe day -------------------------------------
LIST_COLUMNS = ["maturity_date", "ready_from", "ready_to", "farmer_id", "farmer_name", "farmer_phone",
                "field_id", "commune", "crop", "variety", "area_ha", "expected_yield_t_ha",
                "expected_tonnes", "confidence", "season_rain_mm", "heat_stress_days", "drought_days"]


def ripeness_list(scenario: dict, preds: dict[str, dict]) -> list[dict]:
    """One row per registered field (a farmer can own several), sorted by expected ripe day."""
    users = {u["id"]: u for u in scenario["users"]}
    rows = []
    for f in scenario["fields"]:
        p, owner = preds[f["id"]], users.get(f["owner_id"], {})
        rows.append({
            "maturity_date": p["maturity_date"], "ready_from": p["ready_from"], "ready_to": p["ready_to"],
            "farmer_id": f["owner_id"], "farmer_name": owner.get("name"), "farmer_phone": owner.get("phone"),
            "field_id": f["id"], "commune": f["commune"], "crop": f["crop"], "variety": f.get("variety"),
            "area_ha": f["area_ha"], "expected_yield_t_ha": p["expected_yield_t_ha"],
            "expected_tonnes": p["expected_tonnes"], "confidence": p["confidence"],
            "season_rain_mm": p["drivers"]["season_rain_mm"],
            "heat_stress_days": p["drivers"]["heat_stress_days"],
            "drought_days": p["drivers"]["drought_days"],
        })
    rows.sort(key=lambda r: (r["maturity_date"] or "9999", r["field_id"]))
    return rows


def save_outputs(name: str, rows: list[dict], preds: dict, out_dir: Path = PRED_DIR) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path, json_path = out_dir / f"{name}.csv", out_dir / f"{name}.json"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fh:      # utf-8-sig: opens cleanly in Excel
        w = csv.DictWriter(fh, fieldnames=LIST_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    json_path.write_text(json.dumps({"ripeness_list": rows, "predictions": preds}, indent=2,
                                    ensure_ascii=False), encoding="utf-8")
    return csv_path, json_path


def load_scenario(name: str) -> dict:
    return json.loads((SCENARIO_DIR / f"{name}.json").read_text(encoding="utf-8"))


def main() -> None:
    p = argparse.ArgumentParser(description="Predict ripeness for every registered field.")
    p.add_argument("--scenario", default="setif_2026_demo")
    p.add_argument("--as-of", default=None, help="YYYY-MM-DD: the guess is made on this day")
    p.add_argument("--weather", choices=["scenario", "open-meteo"], default="scenario")
    p.add_argument("--top", type=int, default=12, help="rows of the list to print")
    a = p.parse_args()

    sc = load_scenario(a.scenario)
    s = get_settings()
    weather = weather_by_commune(sc, a.weather)
    as_of = date.fromisoformat(a.as_of) if a.as_of else None
    preds = predict_all(sc["fields"], weather, s, as_of=as_of)
    rows = ripeness_list(sc, preds)
    tag = a.scenario + (f"_asof_{as_of}" if as_of else "") + ("_openmeteo" if a.weather == "open-meteo" else "")
    csv_path, json_path = save_outputs(tag, rows, preds)

    farmers = {r["farmer_id"] for r in rows}
    print(f"Ripeness list - {len(rows)} fields, {len(farmers)} farmers"
          + (f" | guess made on {as_of}" if as_of else " | full-season weather")
          + f" | weather: {a.weather}"
          + (f" | targets: {s['calibration_source']}" if s["calibration_source"] else " | targets: placeholders"))
    print(f"{'ripe day':<11} {'window':<13} {'farmer':<20} {'field':<9} {'commune':<13} "
          f"{'crop':<12} {'ha':>6} {'t':>6} {'conf':>5}")
    for r in rows[:a.top]:
        win = f"{r['ready_from'][5:]}..{r['ready_to'][5:]}" if r["ready_from"] and r["ready_to"] else "-"
        print(f"{r['maturity_date'] or '-':<11} {win:<13} {(r['farmer_name'] or '')[:19]:<20} "
              f"{r['field_id']:<9} {r['commune'][:12]:<13} {r['crop']:<12} {r['area_ha']:>6.1f} "
              f"{r['expected_tonnes']:>6.1f} {r['confidence']:>5.2f}")
    if len(rows) > a.top:
        print(f"... {len(rows) - a.top} more rows in the CSV")
    tonnes = sum(r["expected_tonnes"] for r in rows)
    heat = sorted(r["heat_stress_days"] for r in rows)
    drought = sum(1 for r in rows if r["drought_days"])
    print(f"Expected harvest {tonnes:,.0f} t | heat-stress days per field: median {heat[len(heat) // 2]}, "
          f"max {heat[-1]} | fields hit by drought: {drought}")
    print(f"Saved: {csv_path}\n       {json_path}")


if __name__ == "__main__":
    main()
