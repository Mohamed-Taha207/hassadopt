"""Scenario generator: synthetic but realistic demo data for one wilaya (Setif).

Usage (from the repo root):
    python -m sim.scenario --name setif_2026_demo --seed 42

Writes data/scenarios/<name>.json. The same seed always gives the same file.
Every number below is a PLACEHOLDER for a demo, not an official statistic.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ALGIERS_TZ = timezone(timedelta(hours=1))
WILAYA_CODE = 19
ADMIN_NAME = "Dispatcher Setif"
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "scenarios"

# --- season -------------------------------------------------------------------
SEASON_START, SEASON_END = date(2025, 11, 1), date(2026, 7, 31)
SOWING_FROM, SOWING_TO = date(2025, 11, 15), date(2026, 1, 10)
REQUESTS_FROM, REQUESTS_TO = datetime(2026, 5, 20, 8, 0), datetime(2026, 6, 15, 18, 0)
REGISTRATION_DEADLINE = date(2026, 3, 31)   # fields registered later get no harvest-date promise
LATE_REGISTRATION_SHARE = 0.05
STORM_DATES = [date(2026, 6, 20)]
BREAKDOWN = {"combine_id": "cmb_007", "date": "2026-06-15", "repair_days": 2}

# --- geography (approximate commune centres, demo only) ---------------------
COMMUNES = [  # name, lon, lat, weight
    ("Setif", 5.41, 36.19, 1), ("El Eulma", 5.69, 36.15, 2), ("Ain Arnat", 5.31, 36.18, 1),
    ("Ain Oulmene", 5.30, 35.92, 2), ("Bougaa", 5.09, 36.33, 1), ("Ain Azel", 5.52, 35.84, 2),
    ("Salah Bey", 5.29, 35.85, 2), ("Bir El Arch", 5.82, 36.13, 1), ("Guidjel", 5.53, 36.12, 1),
    ("Ain El Kebira", 5.42, 36.37, 1),
]
BBOX = {"lon_min": 4.9, "lon_max": 6.0, "lat_min": 35.6, "lat_max": 36.6}
POSITION_SIGMA_DEG = 0.04          # fields scattered ~4 km around the commune centre

# --- crops ----------------------------------------------------------------------
CROP_SHARES = {"durum_wheat": 0.42, "soft_wheat": 0.16, "barley": 0.32, "triticale": 0.05, "oats": 0.05}
VARIETIES = {"durum_wheat": ["Vitron", "Waha", "Boussellem"],
             "soft_wheat": ["HD1220", "Ain Abid"],
             "barley": ["Saida 183", "Tichedrett"],
             "triticale": [None],          # variety not asked for minor crops
             "oats": [None]}
YIELD_T_HA = {"durum_wheat": (1.8, 3.0), "soft_wheat": (1.8, 2.8), "barley": (1.5, 2.5),
              "triticale": (2.0, 3.2), "oats": (1.2, 2.2)}
IRRIGATED_SHARE, IRRIGATED_YIELD_FACTOR = 0.10, 1.8
AREA_CLASSES = [(0.70, 1, 10), (0.95, 10, 50), (1.00, 50, 150)]   # (cumulative share, min ha, max ha)
SMALL_FARM_HA = 10

# --- fleet & infrastructure -------------------------------------------------
# 12 combines for ~3,700 ha (~300 ha per machine) reproduces the 2026 shortage: with
# first-come-first-served, some fields wait weeks. (With 30 there is no shortage at all.)
N_FIELDS, N_FARMERS, N_COMBINES, N_TRUCKS, N_TECHNICIANS = 200, 150, 12, 40, 3
CENTRE_COMMUNES = ["Setif", "El Eulma", "Ain Oulmene", "Ain Azel", "Bougaa"]
COMBINE_OWNERS = {"oaic": 4, "agrodrive": 3, "ccls": 3, "private": 2}
COMBINE_MODELS = ["Sampo SR2010", "Claas Lexion", "New Holland TC5", "John Deere W540"]
TRUCK_CAPACITIES = [(10, 0.3), (20, 0.4), (30, 0.3)]      # (tonnes, share)
TRUCK_OWNERS = {"oaic": 0.5, "ccls": 0.3, "private": 0.2}
MIS_SET_COMBINES, MIS_SET_LOSS_FACTOR = 3, 0.85          # hidden truth for the loss hunter

FIRST_NAMES = ["Mohamed", "Ahmed", "Yacine", "Karim", "Sofiane", "Amine", "Nadir", "Samir", "Rachid",
               "Bilal", "Fatima", "Amina", "Nadia", "Samira", "Lynda", "Hocine", "Djamel", "Walid"]
LAST_NAMES = ["Benali", "Boudiaf", "Hamidi", "Saadi", "Khelifi", "Mansouri", "Bouzid", "Cherif",
              "Belkacem", "Haddad", "Ouali", "Zerrouki", "Messaoudi", "Rahmani", "Ferhat", "Larbi"]


# --- helpers --------------------------------------------------------------------
def _sub_rng(seed: int, part: str) -> random.Random:
    """Independent, reproducible random stream per component (changing one part
    of the generator does not change the others)."""
    return random.Random(f"{seed}:{part}")


def _jitter(rng: random.Random, lon: float, lat: float, sigma: float) -> tuple[float, float]:
    return round(lon + rng.gauss(0, sigma), 5), round(lat + rng.gauss(0, sigma), 5)


class _Users:
    """Creates users with sequential ids usr_0001, usr_0002, ... and fake phones."""

    def __init__(self, rng: random.Random):
        self.rng, self.items = rng, []

    def add(self, role: str, name: str | None = None, **extra) -> dict:
        n = len(self.items) + 1
        if name is None:
            name = f"{self.rng.choice(FIRST_NAMES)} {self.rng.choice(LAST_NAMES)}"
        user = {"id": f"usr_{n:04d}", "name": name,
                "phone": f"+21300{n:07d}",          # not a valid Algerian number on purpose
                "role": role, "wilaya_code": WILAYA_CODE,
                "lang": self.rng.choice(["ar", "fr"]), **extra}
        self.items.append(user)
        return user


# --- generators ---------------------------------------------------------------
def make_communes() -> list[dict]:
    return [{"name": n, "lon": lon, "lat": lat, "weight": w} for n, lon, lat, w in COMMUNES]


def make_fields(rng: random.Random, communes: list[dict], n: int = N_FIELDS) -> list[dict]:
    weights = [c["weight"] for c in communes]
    crops, shares = list(CROP_SHARES), list(CROP_SHARES.values())
    sow_days = (SOWING_TO - SOWING_FROM).days
    fields = []
    for i in range(n):
        c = rng.choices(communes, weights=weights)[0]
        lon, lat = _jitter(rng, c["lon"], c["lat"], POSITION_SIGMA_DEG)
        r = rng.random()
        lo, hi = next((lo, hi) for cum, lo, hi in AREA_CLASSES if r < cum)
        crop = rng.choices(crops, weights=shares)[0]
        irrigated = rng.random() < IRRIGATED_SHARE
        y = rng.uniform(*YIELD_T_HA[crop]) * (IRRIGATED_YIELD_FACTOR if irrigated else 1.0)
        fields.append({
            "id": f"fld_{i + 1:04d}",
            "owner_id": None,
            "name": f"{c['name']} parcel {i + 1}",
            "wilaya_code": WILAYA_CODE,
            "commune": c["name"],
            "lon": lon, "lat": lat,
            "area_ha": round(rng.uniform(lo, hi), 1),
            "crop": crop,
            "variety": rng.choice(VARIETIES[crop]),
            "sowing_date": (SOWING_FROM + timedelta(days=rng.randint(0, sow_days))).isoformat(),
            "irrigated": irrigated,
            "yield_t_per_ha": round(y, 2),
        })
    return fields


def assign_owners(rng: random.Random, fields: list[dict], users: _Users,
                  n_farmers: int = N_FARMERS) -> list[dict]:
    """Every farmer owns at least one field; extra fields go to a farmer of the same commune."""
    farmers = [users.add("farmer") for _ in range(n_farmers)]
    order = list(range(len(fields)))
    rng.shuffle(order)
    by_commune: dict[str, list[dict]] = {}
    for k, idx in enumerate(order):
        f = fields[idx]
        if k < n_farmers:
            owner = farmers[k]
        else:
            local = by_commune.get(f["commune"])
            owner = rng.choice(local) if local else rng.choice(farmers)
        f["owner_id"] = owner["id"]
        by_commune.setdefault(f["commune"], []).append(owner)
    return farmers


def add_registration_dates(rng: random.Random, fields: list[dict]) -> None:
    """When each field was registered on the platform (after sowing). Most farmers register
    before the deadline; a few register late and lose the harvest-date promise."""
    for f in fields:
        sow = date.fromisoformat(f["sowing_date"])
        if rng.random() < LATE_REGISTRATION_SHARE:
            reg = REGISTRATION_DEADLINE + timedelta(days=rng.randint(1, 45))
        else:
            reg = sow + timedelta(days=rng.randint(0, (REGISTRATION_DEADLINE - sow).days))
        f["registered_at"] = reg.isoformat()


def make_requests(rng: random.Random, fields: list[dict]) -> list[dict]:
    """One harvest request per field. Farmers ask whenever they want, not when the
    field is ripe: that is what makes first-come-first-served a weak baseline."""
    span = int((REQUESTS_TO - REQUESTS_FROM).total_seconds())
    out = []
    for i, f in enumerate(fields):
        t = REQUESTS_FROM + timedelta(seconds=rng.randint(0, span))
        t = t.replace(second=0, tzinfo=ALGIERS_TZ)
        out.append({"id": f"req_{i + 1:04d}", "field_id": f["id"], "farmer_id": f["owner_id"],
                    "submitted_at": t.isoformat(), "status": "submitted"})
    return out


def make_centres(rng: random.Random, communes: list[dict]) -> list[dict]:
    pos = {c["name"]: (c["lon"], c["lat"]) for c in communes}
    out = []
    for i, name in enumerate(CENTRE_COMMUNES):
        lon, lat = _jitter(rng, *pos[name], 0.01)
        out.append({"id": f"ctr_{i + 1:02d}", "name": f"CCLS {name} - centre de proximite",
                    "wilaya_code": WILAYA_CODE, "commune": name, "lon": lon, "lat": lat,
                    "bays": rng.choice([2, 3]), "unload_minutes": rng.randint(10, 15),
                    "open_time": "07:00", "close_time": "20:00",
                    "storage_capacity_t": rng.randrange(10000, 30001, 1000)})
    return out


def make_combines(rng: random.Random, communes: list[dict], users: _Users,
                  n: int = N_COMBINES) -> list[dict]:
    owners = [o for o, k in COMBINE_OWNERS.items() for _ in range(k)]
    while len(owners) < n:  # if n differs from the default counts
        owners.append(rng.choices(list(COMBINE_OWNERS), weights=list(COMBINE_OWNERS.values()))[0])
    weights = [c["weight"] for c in communes]
    out = []
    for i in range(n):
        home = rng.choices(communes, weights=weights)[0]
        lon, lat = _jitter(rng, home["lon"], home["lat"], 0.02)
        owner = owners[i]
        cap = rng.randint(8, 14) if owner == "private" else rng.randint(10, 20)
        cid = f"cmb_{i + 1:03d}"
        op = users.add("combine_operator", combine_id=cid)
        out.append({"id": cid, "label": f"{rng.choice(COMBINE_MODELS)} #{i + 1:02d}",
                    "owner_type": owner, "home_commune": home["name"], "lon": lon, "lat": lat,
                    "capacity_ha_per_day": cap, "grain_tank_t": rng.choice([4.0, 4.5, 5.0, 5.5, 6.0]),
                    "status": "available", "operator_user_id": op["id"]})
    return out


def make_trucks(rng: random.Random, centres: list[dict], users: _Users,
                n: int = N_TRUCKS) -> list[dict]:
    caps, cap_w = zip(*TRUCK_CAPACITIES)
    out = []
    for i in range(n):
        c = centres[i % len(centres)]                       # trucks start at the centres
        lon, lat = _jitter(rng, c["lon"], c["lat"], 0.005)
        tid = f"trk_{i + 1:03d}"
        drv = users.add("truck_driver", truck_id=tid)
        out.append({"id": tid,
                    "plate": f"{rng.randint(10000, 99999)}-{rng.randint(100, 199)}-{WILAYA_CODE}",
                    "owner_type": rng.choices(list(TRUCK_OWNERS), weights=list(TRUCK_OWNERS.values()))[0],
                    "capacity_t": rng.choices(caps, weights=cap_w)[0],
                    "lon": lon, "lat": lat, "status": "idle", "driver_user_id": drv["id"]})
    return out


def make_technicians(rng: random.Random, centres: list[dict], users: _Users,
                     n: int = N_TECHNICIANS) -> list[dict]:
    out = []
    for i in range(n):
        c = centres[i % len(centres)]
        tid = f"tec_{i + 1:02d}"
        u = users.add("technician", technician_id=tid)
        out.append({"id": tid, "user_id": u["id"], "lon": c["lon"], "lat": c["lat"],
                    "work_start": "07:00", "work_end": "18:00"})
    return out


def RAIN_REGIME(doy: int) -> tuple[float, float]:
    """(chance of rain, mean mm on a rainy day). Wet Nov-Apr, showers in May, dry summer.
    Tuned so a Nov-Jun season gets ~350-400 mm, the order of magnitude reported for Setif."""
    if doy < 121 or doy > 300:
        return 0.30, 7.0
    if doy < 152:
        return 0.12, 6.0
    return 0.04, 6.0


NORMALS_FILE = Path(__file__).resolve().parents[1] / "data" / "climate" / "setif_normals.json"


def _doy365(d: date) -> int:
    return 59 if (d.month == 2 and d.day == 29) else date(2001, d.month, d.day).timetuple().tm_yday


def make_weather(rng: random.Random, start: date, end: date, storms: list[date]) -> dict:
    """Synthetic daily weather.

    If data/climate/setif_normals.json exists (10 years of real Setif weather, written by
    `python -m engine.calibrate`), days follow those real normals plus a random anomaly
    that persists from day to day (so warm and cold spells, heat waves, happen).
    Otherwise a rough seasonal curve is used."""
    storms = set(storms)
    normals = json.loads(NORMALS_FILE.read_text(encoding="utf-8")) if NORMALS_FILE.exists() else None
    w = {"dates": [], "tmax": [], "tmin": [], "precip": []}
    anomaly = 0.0
    d = start
    while d <= end:
        if normals:
            i = _doy365(d) - 1
            anomaly = 0.75 * anomaly + rng.gauss(0, 1.8)          # persistent warm/cold spells
            tmax = normals["tmax"][i] + anomaly + rng.gauss(0, 1.0)
            tmin = normals["tmin"][i] + 0.8 * anomaly + rng.gauss(0, 1.0)
            p_rain, mean_mm = normals["rain_prob"][i], max(1.0, normals["rain_mean_mm"][i])
        else:
            doy = d.timetuple().tm_yday
            tmean = 15 + 11 * math.sin(2 * math.pi * (doy - 105) / 365) + rng.gauss(0, 2)
            amp = 6 + rng.uniform(-1.5, 1.5)
            tmax, tmin = tmean + amp, tmean - amp
            p_rain, mean_mm = RAIN_REGIME(doy)
        rain = rng.expovariate(1 / mean_mm) if rng.random() < p_rain else 0.0
        if d in storms:
            rain = 15.0
        w["dates"].append(d.isoformat())
        w["tmax"].append(round(tmax, 1))
        w["tmin"].append(round(min(tmin, tmax - 2), 1))
        w["precip"].append(round(rain, 1))
        d += timedelta(days=1)
    return w


# --- assembly -----------------------------------------------------------------
def build_scenario(name: str = "setif_2026_demo", seed: int = 42) -> dict:
    users = _Users(_sub_rng(seed, "users"))
    users.add("admin", name=ADMIN_NAME)
    communes = make_communes()
    fields = make_fields(_sub_rng(seed, "fields"), communes, N_FIELDS)
    add_registration_dates(_sub_rng(seed, "registration"), fields)
    assign_owners(_sub_rng(seed, "owners"), fields, users, N_FARMERS)
    requests = make_requests(_sub_rng(seed, "requests"), fields)
    centres = make_centres(_sub_rng(seed, "centres"), communes)
    combines = make_combines(_sub_rng(seed, "combines"), communes, users, N_COMBINES)
    trucks = make_trucks(_sub_rng(seed, "trucks"), centres, users, N_TRUCKS)
    technicians = make_technicians(_sub_rng(seed, "technicians"), centres, users, N_TECHNICIANS)
    weather = make_weather(_sub_rng(seed, "weather"), SEASON_START, SEASON_END, STORM_DATES)
    mis_set = sorted(_sub_rng(seed, "hidden").sample([c["id"] for c in combines], MIS_SET_COMBINES))
    return {
        "id": name, "name": f"{name} (synthetic demo data)", "seed": seed,
        "wilaya_code": WILAYA_CODE,
        "season": {"sowing_from": SOWING_FROM.isoformat(), "sowing_to": SOWING_TO.isoformat(),
                   "weather_from": SEASON_START.isoformat(), "weather_to": SEASON_END.isoformat()},
        "communes": communes, "users": users.items, "fields": fields, "requests": requests,
        "combines": combines, "trucks": trucks, "centres": centres, "technicians": technicians,
        "weather": weather,
        "events": [{"type": "storm_forecast", "date": d.isoformat(), "wilaya_codes": [WILAYA_CODE]}
                   for d in STORM_DATES]
                  + [{"type": "combine_breakdown", **BREAKDOWN}],
        # Only the simulator may read this (the engine must discover it from data).
        "hidden": {"mis_set_combines": mis_set, "loss_factor": MIS_SET_LOSS_FACTOR},
    }


def validate(sc: dict) -> list[str]:
    """Return a list of problems (empty list = scenario is OK)."""
    errs = []
    for key in ("users", "fields", "requests", "combines", "trucks", "centres", "technicians"):
        ids = [x["id"] for x in sc[key]]
        if len(ids) != len(set(ids)):
            errs.append(f"duplicate ids in {key}")
    pts = [(x["lon"], x["lat"]) for k in ("fields", "combines", "trucks", "centres") for x in sc[k]]
    out = [p for p in pts if not (BBOX["lon_min"] <= p[0] <= BBOX["lon_max"]
                                  and BBOX["lat_min"] <= p[1] <= BBOX["lat_max"])]
    if out:
        errs.append(f"{len(out)} points outside the Setif bounding box")
    user_ids = {u["id"] for u in sc["users"]}
    if any(f["owner_id"] not in user_ids for f in sc["fields"]):
        errs.append("field with unknown owner")
    if any(not (1 <= f["area_ha"] <= 150) for f in sc["fields"]):
        errs.append("field area outside 1-150 ha")
    w = sc["weather"]
    if not (len(w["dates"]) == len(w["tmax"]) == len(w["tmin"]) == len(w["precip"])):
        errs.append("weather arrays have different lengths")
    return errs


def summary(sc: dict) -> str:
    f = sc["fields"]
    area = sum(x["area_ha"] for x in f)
    tonnes = sum(x["area_ha"] * x["yield_t_per_ha"] for x in f)
    crops = {c: sum(1 for x in f if x["crop"] == c) for c in CROP_SHARES}
    small = sum(1 for x in f if x["area_ha"] <= SMALL_FARM_HA)
    w = sc["weather"]

    def month_mean(m: int) -> float:
        v = [(a + b) / 2 for d, a, b in zip(w["dates"], w["tmax"], w["tmin"]) if int(d[5:7]) == m]
        return sum(v) / len(v)

    roles: dict[str, int] = {}
    for u in sc["users"]:
        roles[u["role"]] = roles.get(u["role"], 0) + 1
    lines = [
        f"Scenario {sc['id']} (seed {sc['seed']})",
        f"  fields      : {len(f)}  | {area:,.0f} ha | expected {tonnes:,.0f} t",
        "  crops       : " + ", ".join(f"{c} {100 * k / len(f):.0f}%" for c, k in crops.items()),
        f"  small farms : {100 * small / len(f):.0f}% of fields are <= {SMALL_FARM_HA} ha",
        f"  fleet       : {len(sc['combines'])} combines, {len(sc['trucks'])} trucks, "
        f"{len(sc['centres'])} centres, {len(sc['technicians'])} technicians",
        "  users       : " + ", ".join(f"{r} {k}" for r, k in roles.items()),
        f"  weather     : {len(w['dates'])} days | Jan mean {month_mean(1):.1f} C | Jul mean {month_mean(7):.1f} C",
        f"  events      : " + ", ".join(f"{e['type']} {e['date']}" for e in sc["events"]),
    ]
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser(description="Generate a synthetic Sanabil scenario.")
    p.add_argument("--name", default="setif_2026_demo")
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    sc = build_scenario(a.name, a.seed)
    errs = validate(sc)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{a.name}.json"
    text = json.dumps(sc, indent=2, ensure_ascii=False)
    out.write_text(text, encoding="utf-8")
    print(summary(sc))
    print(f"  file        : {out} ({len(text) / 1024:.0f} KB, sha256 {hashlib.sha256(text.encode()).hexdigest()[:12]})")
    if errs:
        print("PROBLEMS:\n  - " + "\n  - ".join(errs))
        raise SystemExit(1)
    print("  checks      : OK")


if __name__ == "__main__":
    main()
