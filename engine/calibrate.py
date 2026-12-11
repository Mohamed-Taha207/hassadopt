"""Calibrate the degree-day targets from REAL past weather (back-calculation).

Idea: if durum is usually sown around 1 December and harvested around 30 June in
Setif, then the degree-days accumulated between those two dates (with the same
formula the guesser uses) ARE the durum target. Average it over several years.

Run on a machine with internet (Open-Meteo, free, no key):
    python -m engine.calibrate
    python -m engine.calibrate --years 2016-2025 --sowing 12-01 --harvest barley=06-15 soft_wheat=06-25 durum_wheat=06-30

Writes data/calibration.json; engine.config.get_settings() then uses these targets
instead of the placeholders.

The typical dates are ASSUMPTIONS to confirm with ITGC Setif. Context found so far:
- ITGC Setif trials sowed durum on 23 Nov, 27 Dec and 19 Jan (campaign 2008/09).
- Durum varieties are recommended for sowing mid-November to mid-December.
- The 2025 harvest campaign for the north and high plateaus was launched on 14 June.
"""
from __future__ import annotations

import argparse
import json
import statistics
from datetime import date, timedelta

from .config import CALIBRATION_FILE, get_settings
from .readiness import daily_gdd
from .weather import NORMALS_FILE, build_normals, fetch_open_meteo

# Typical harvest dates in Setif (ASSUMPTIONS to confirm with ITGC Setif).
# Triticale: harvested together with barley in Tunisian campaigns (same opening date);
# oats: placeholder between barley and soft wheat.
DEFAULT_HARVEST = {"barley": "06-15", "triticale": "06-15", "oats": "06-20",
                   "soft_wheat": "06-25", "durum_wheat": "06-30"}


def effective_gdd(weather: dict, sowing: date, harvest: date, settings: dict) -> float:
    """Degree-days between sowing and harvest with the guesser's own rules
    (temperature cap + heat/drought acceleration during grain filling).
    Two passes: pass 1 finds the total, pass 2 knows when grain filling starts."""
    s = settings
    idx = {date.fromisoformat(d): (tx, tn, p) for d, tx, tn, p in
           zip(weather["dates"], weather["tmax"], weather["tmin"], weather["precip"])}
    days = []
    d = sowing
    while d <= harvest:
        v = idx.get(d)
        if v is not None and None not in v:
            days.append(v)
        d += timedelta(days=1)
    total = sum(daily_gdd(tx, tn, s) for tx, tn, _ in days)          # pass 1
    fill_from, gdd, window = s["grain_filling_from"] * total, 0.0, []
    for tx, tn, p in days:                                             # pass 2
        window = (window + [p])[-s["drought_window_days"]:]
        g = daily_gdd(tx, tn, s)
        if gdd >= fill_from:
            if tx >= s["heat_stress_tmax_c"]:
                g *= s["heat_stress_factor"]
            if len(window) == s["drought_window_days"] and sum(window) < s["drought_rain_mm"]:
                g *= s["drought_factor"]
        gdd += g
    return gdd


def calibrate(weather: dict, years: list[int], sowing_mmdd: str, harvest_mmdd: dict[str, str],
              settings: dict) -> dict[str, dict]:
    sm, sd = (int(x) for x in sowing_mmdd.split("-"))
    out = {}
    for crop, hmmdd in harvest_mmdd.items():
        hm, hd = (int(x) for x in hmmdd.split("-"))
        vals = [effective_gdd(weather, date(y - 1, sm, sd), date(y, hm, hd), settings) for y in years]
        out[crop] = {"mean": round(statistics.mean(vals)), "min": round(min(vals)), "max": round(max(vals)),
                     "stdev": round(statistics.pstdev(vals)), "per_year": dict(zip(years, map(round, vals)))}
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Back-calculate degree-day targets from real weather.")
    p.add_argument("--lat", type=float, default=36.19)
    p.add_argument("--lon", type=float, default=5.41)
    p.add_argument("--years", default="2016-2025", help="harvest years, e.g. 2016-2025")
    p.add_argument("--sowing", default="12-01", help="typical sowing date MM-DD (year before harvest)")
    p.add_argument("--harvest", nargs="*", default=[f"{k}={v}" for k, v in DEFAULT_HARVEST.items()],
                   help="crop=MM-DD typical harvest dates")
    a = p.parse_args()
    y0, y1 = (int(x) for x in a.years.split("-"))
    years = list(range(y0, y1 + 1))
    harvest = dict(h.split("=") for h in a.harvest)
    s = get_settings(use_calibration=False)

    print(f"Getting daily weather {y0 - 1}-{y1} for ({a.lat}, {a.lon}) from Open-Meteo (uses the cache if already downloaded) ...")
    weather = fetch_open_meteo(a.lat, a.lon, date(y0 - 1, 9, 1), date(y1, 8, 31))
    res = calibrate(weather, years, a.sowing, harvest, s)

    print(f"{'crop':<12} {'target':>7} {'min':>6} {'max':>6} {'+/-':>5}   (placeholder)")
    for crop, r in res.items():
        print(f"{crop:<12} {r['mean']:>7} {r['min']:>6} {r['max']:>6} {r['stdev']:>5}   "
              f"({s['gdd_to_maturity'].get(crop)})")
    cal = {
        "source": f"back-calculated from Open-Meteo {y0}-{y1} at ({a.lat}, {a.lon})",
        "assumptions": {"sowing": a.sowing, "harvest": harvest,
                        "note": "typical dates to confirm with ITGC Setif"},
        "gdd_to_maturity": {c: float(r["mean"]) for c, r in res.items()},
        "details": res,
    }
    CALIBRATION_FILE.parent.mkdir(parents=True, exist_ok=True)
    CALIBRATION_FILE.write_text(json.dumps(cal, indent=2), encoding="utf-8")
    print(f"Saved {CALIBRATION_FILE} - the guesser now uses these targets.")
    normals = {"source": f"Open-Meteo daily {y0 - 1}-09 .. {y1}-08 at ({a.lat}, {a.lon}), 15-day smoothing",
               **build_normals(weather)}
    NORMALS_FILE.parent.mkdir(parents=True, exist_ok=True)
    NORMALS_FILE.write_text(json.dumps(normals), encoding="utf-8")
    print(f"Saved {NORMALS_FILE} - climate normals for guesses and for the demo weather.")


if __name__ == "__main__":
    main()
