"""Weather inputs for the guesser.

- Real weather: Open-Meteo (free, no key). Archive for past days, forecast for
  the next 16 days. Fetched once per commune (fields a few km apart share weather)
  and cached in data/weather_cache/.
- Offline / demo: the scenario's own weather series.
- Beyond the forecast: climate normals (placeholder curve for the Setif highlands,
  to be replaced by a multi-year Open-Meteo average).

A weather series is a dict: {"dates": [...], "tmax": [...], "tmin": [...], "precip": [...]}.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DAILY_VARS = "temperature_2m_max,temperature_2m_min,precipitation_sum"
CACHE_DIR = Path(__file__).resolve().parents[1] / "data" / "weather_cache"


NORMALS_FILE = Path(__file__).resolve().parents[1] / "data" / "climate" / "setif_normals.json"
_NORMALS: dict | None = None


def doy365(day: date) -> int:
    """Day of year on a 365-day calendar (29 Feb counts as 28 Feb)."""
    if day.month == 2 and day.day == 29:
        return 59
    return date(2001, day.month, day.day).timetuple().tm_yday


_OVERRIDE: dict | None = None


def use_normals(normals: dict | None) -> None:
    """Use another wilaya's climate normals (from its demo dataset); None = back to Setif."""
    global _OVERRIDE
    _OVERRIDE = normals


def load_normals() -> dict | None:
    """Climate normals computed from 10 years of real Open-Meteo data (see build_normals)."""
    global _NORMALS
    if _OVERRIDE is not None:
        return _OVERRIDE
    if _NORMALS is None and NORMALS_FILE.exists():
        _NORMALS = json.loads(NORMALS_FILE.read_text(encoding="utf-8"))
    return _NORMALS


def build_normals(series: dict, window: int = 15) -> dict:
    """Average weather for each day of the year, smoothed over `window` days (circular).
    Returns arrays of 365 values: tmax, tmin, precip (mean mm), rain_prob (days >= 1 mm),
    rain_mean_mm (mean amount on rainy days)."""
    acc = {k: [[] for _ in range(365)] for k in ("tmax", "tmin", "precip")}
    for d, tx, tn, p in zip(series["dates"], series["tmax"], series["tmin"], series["precip"]):
        if None in (tx, tn, p):
            continue
        i = doy365(date.fromisoformat(d)) - 1
        acc["tmax"][i].append(tx); acc["tmin"][i].append(tn); acc["precip"][i].append(p)
    half = window // 2

    def smooth(fn):
        out = []
        for i in range(365):
            vals = [v for k in range(i - half, i + half + 1) for v in acc_key[(k % 365)]]
            out.append(round(fn(vals), 2) if vals else 0.0)
        return out

    res = {}
    for key in ("tmax", "tmin"):
        acc_key = acc[key]; res[key] = smooth(lambda v: sum(v) / len(v))
    acc_key = acc["precip"]
    res["precip"] = smooth(lambda v: sum(v) / len(v))
    res["rain_prob"] = smooth(lambda v: sum(1 for x in v if x >= 1.0) / len(v))
    res["rain_mean_mm"] = smooth(lambda v: (sum(x for x in v if x >= 1.0) / max(1, sum(1 for x in v if x >= 1.0))))
    # how much a single real month can differ from year to year: min/max of monthly mean temperature
    monthly: dict[tuple[int, int], list[float]] = {}
    for d, tx, tn in zip(series["dates"], series["tmax"], series["tmin"]):
        if None not in (tx, tn):
            monthly.setdefault((int(d[:4]), int(d[5:7])), []).append((tx + tn) / 2)
    by_month: dict[int, list[float]] = {}
    for (_, m), v in monthly.items():
        if len(v) >= 25:                                   # complete months only
            by_month.setdefault(m, []).append(sum(v) / len(v))
    res["monthly_mean_range"] = {str(m): [round(min(v), 1), round(max(v), 1)] for m, v in sorted(by_month.items())}
    return res


def normal_tmean(day: date) -> float:
    n = load_normals()
    if n:
        i = doy365(day) - 1
        return (n["tmax"][i] + n["tmin"][i]) / 2
    doy = day.timetuple().tm_yday                     # fallback curve if no normals file
    return 15 + 11 * math.sin(2 * math.pi * (doy - 105) / 365)


def normal_day(day: date) -> tuple[float, float, float]:
    """(tmax, tmin, precip) for an average year on this day: real 10-year Setif normals
    if data/climate/setif_normals.json exists, otherwise a rough seasonal curve."""
    n = load_normals()
    if n:
        i = doy365(day) - 1
        return n["tmax"][i], n["tmin"][i], n["precip"][i]
    doy = day.timetuple().tm_yday
    t = normal_tmean(day)
    rain = 2.1 if (doy < 121 or doy > 300) else (0.72 if doy < 152 else 0.24)
    return t + 6, t - 6, rain


# --- Open-Meteo -----------------------------------------------------------------------
def _get_json(url: str, params: dict, timeout: float) -> dict:
    import httpx  # imported here so the rest of the engine works without it
    r = httpx.get(url, params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _to_series(js: dict) -> dict:
    d = js["daily"]
    return {"dates": d["time"], "tmax": d["temperature_2m_max"],
            "tmin": d["temperature_2m_min"], "precip": d["precipitation_sum"]}


def fetch_open_meteo(lat: float, lon: float, start: date, end: date,
                     use_cache: bool = True, timeout: float = 30.0) -> dict:
    """Daily Tmax/Tmin/rain for one point. Past days from the archive (cached),
    recent and next 16 days from the forecast API."""
    today = date.today()
    common = {"latitude": round(lat, 4), "longitude": round(lon, 4),
              "daily": DAILY_VARS, "timezone": "Africa/Algiers"}
    merged: dict[str, tuple] = {}

    arch_end = min(end, today - timedelta(days=6))      # archive lags a few days
    if start <= arch_end:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache = CACHE_DIR / f"{lat:.3f}_{lon:.3f}_{start}_{arch_end}.json"
        if use_cache and cache.exists():
            series = json.loads(cache.read_text(encoding="utf-8"))
        else:
            series = _to_series(_get_json(ARCHIVE_URL, {**common, "start_date": start.isoformat(),
                                                        "end_date": arch_end.isoformat()}, timeout))
            cache.write_text(json.dumps(series), encoding="utf-8")
        for i, d in enumerate(series["dates"]):
            merged[d] = (series["tmax"][i], series["tmin"][i], series["precip"][i])

    fc_start, fc_end = max(start, today - timedelta(days=5)), min(end, today + timedelta(days=15))
    if fc_start <= fc_end:
        series = _to_series(_get_json(FORECAST_URL, {**common, "start_date": fc_start.isoformat(),
                                                     "end_date": fc_end.isoformat()}, timeout))
        for i, d in enumerate(series["dates"]):
            merged[d] = (series["tmax"][i], series["tmin"][i], series["precip"][i])

    days = sorted(merged)
    return {"dates": days, "tmax": [merged[d][0] for d in days],
            "tmin": [merged[d][1] for d in days], "precip": [merged[d][2] for d in days],
            "source": "open-meteo"}


def weather_by_commune(scenario: dict, source: str = "scenario") -> dict[str, dict]:
    """One weather series per commune. source = 'scenario' (offline) or 'open-meteo'.
    If Open-Meteo fails for a commune, that commune falls back to the scenario weather."""
    fallback = dict(scenario["weather"], source="scenario")
    if source == "scenario":
        return {c["name"]: fallback for c in scenario["communes"]}
    start = date.fromisoformat(scenario["season"]["weather_from"])
    end = date.fromisoformat(scenario["season"]["weather_to"])
    out = {}
    for c in scenario["communes"]:
        try:
            out[c["name"]] = fetch_open_meteo(c["lat"], c["lon"], start, end)
        except Exception as e:  # no network, API down, ...
            print(f"  [weather] {c['name']}: Open-Meteo failed ({type(e).__name__}), using scenario weather")
            out[c["name"]] = fallback
    return out
