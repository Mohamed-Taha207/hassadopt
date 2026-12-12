"""Demo datasets for several wilayas, built with the same generator as the Setif demo.

    python -m sim.wilayas            # writes data/scenarios/<id>.json for every wilaya below

Each wilaya has its own communes, collection centres, fleet, crop mix, farm sizes, climate (Setif's 10-year
normals shifted warmer/drier), storm day, combine breakdown and harvest-office contact.
Every number and coordinate is an APPROXIMATE PLACEHOLDER for a demo, not an official statistic.
"""
from __future__ import annotations

import json
import tempfile
from datetime import date
from pathlib import Path

from . import scenario as S

# id: profile.   climate = (temperature shift in degC, rain factor)
PROFILES = {
    "tiaret_2026": {
        "wilaya": "Tiaret", "code": 14, "phone": "046", "seed": 14,
        "about": "Biggest cereal wilaya: many large farms, few combines (strong shortage).",
        "communes": [("Tiaret", 1.32, 35.37, 1), ("Sougueur", 1.50, 35.19, 2), ("Frenda", 1.04, 35.07, 2),
                     ("Ain Deheb", 1.55, 34.85, 2), ("Ksar Chellala", 2.32, 35.21, 1), ("Rahouia", 1.02, 35.53, 1),
                     ("Dahmouni", 1.47, 35.42, 2), ("Mahdia", 1.27, 35.18, 1), ("Hamadia", 1.87, 35.46, 1)],
        "centres": ["Tiaret", "Sougueur", "Frenda", "Ain Deheb", "Dahmouni"],
        "fields": 240, "farmers": 160, "combines": 18, "trucks": 44,
        "areas": [(0.50, 2, 12), (0.88, 12, 45), (1.00, 45, 150)],
        "crops": {"durum_wheat": 0.38, "soft_wheat": 0.12, "barley": 0.42, "triticale": 0.03, "oats": 0.05},
        "irrigated": 0.05, "climate": (0.6, 0.85), "storm": "2026-06-18",
        "breakdown": {"combine_id": "cmb_004", "date": "2026-06-16", "repair_days": 3},
    },
    "constantine_2026": {
        "wilaya": "Constantine", "code": 25, "phone": "031", "seed": 25,
        "about": "Mid-size high plains around the city: mixed farms, moderate shortage, wetter spring.",
        "communes": [("Constantine", 6.61, 36.36, 1), ("El Khroub", 6.69, 36.27, 2), ("Ain Smara", 6.50, 36.27, 2),
                     ("Hamma Bouziane", 6.60, 36.41, 1), ("Zighoud Youcef", 6.71, 36.53, 1),
                     ("Ain Abid", 6.94, 36.23, 2), ("Ibn Ziad", 6.47, 36.38, 1)],
        "centres": ["El Khroub", "Ain Smara", "Ain Abid", "Zighoud Youcef"],
        "fields": 180, "farmers": 130, "combines": 11, "trucks": 34,
        "areas": [(0.65, 1, 12), (0.93, 12, 45), (1.00, 45, 120)],
        "crops": {"durum_wheat": 0.50, "soft_wheat": 0.18, "barley": 0.24, "triticale": 0.04, "oats": 0.04},
        "irrigated": 0.08, "climate": (1.0, 1.2), "storm": "2026-06-21",
        "breakdown": {"combine_id": "cmb_002", "date": "2026-06-14", "repair_days": 2},
    },
    "mila_2026": {
        "wilaya": "Mila", "code": 43, "phone": "031", "seed": 43,
        "about": "Enough combines for the area: shows the planner when there is little shortage.",
        "communes": [("Mila", 6.26, 36.45, 1), ("Chelghoum Laid", 6.17, 36.16, 2), ("Tadjenanet", 5.98, 36.12, 2),
                     ("Ferdjioua", 5.94, 36.41, 1), ("Teleghma", 6.36, 36.12, 2), ("Oued Athmania", 6.29, 36.25, 1),
                     ("Grarem Gouga", 6.33, 36.52, 1)],
        "centres": ["Chelghoum Laid", "Tadjenanet", "Teleghma", "Mila"],
        "fields": 160, "farmers": 120, "combines": 18, "trucks": 34,
        "areas": [(0.70, 1, 10), (0.95, 10, 40), (1.00, 40, 110)],
        "crops": {"durum_wheat": 0.55, "soft_wheat": 0.15, "barley": 0.22, "triticale": 0.04, "oats": 0.04},
        "irrigated": 0.10, "climate": (0.9, 1.1), "storm": "2026-06-19",
        "breakdown": {"combine_id": "cmb_009", "date": "2026-06-15", "repair_days": 2},
    },
    "sidibelabbes_2026": {
        "wilaya": "Sidi Bel Abbes", "code": 22, "phone": "048", "seed": 22,
        "about": "Western plains: warmer and drier, more barley, early ripening, tight fleet.",
        "communes": [("Sidi Bel Abbes", -0.63, 35.19, 1), ("Telagh", -0.57, 34.78, 2), ("Ras El Ma", -0.82, 34.50, 1),
                     ("Sfisef", -0.24, 35.23, 2), ("Tessala", -0.77, 35.24, 1), ("Ben Badis", -0.95, 34.95, 2),
                     ("Mostefa Ben Brahim", -0.37, 35.19, 1)],
        "centres": ["Sidi Bel Abbes", "Telagh", "Sfisef", "Ben Badis"],
        "fields": 210, "farmers": 140, "combines": 13, "trucks": 34,
        "areas": [(0.60, 2, 10), (0.92, 10, 40), (1.00, 40, 120)],
        "crops": {"durum_wheat": 0.30, "soft_wheat": 0.20, "barley": 0.42, "triticale": 0.03, "oats": 0.05},
        "irrigated": 0.06, "climate": (1.3, 0.8), "storm": "2026-06-17",
        "breakdown": {"combine_id": "cmb_005", "date": "2026-06-13", "repair_days": 3},
    },
    "bouira_2026": {
        "wilaya": "Bouira", "code": 10, "phone": "026", "seed": 10,
        "about": "Smaller wilaya: small farms around the Sour El Ghozlane plateau, mid shortage.",
        "communes": [("Bouira", 3.90, 36.37, 1), ("Ain Bessem", 3.67, 36.29, 2), ("Sour El Ghozlane", 3.69, 36.15, 2),
                     ("Bordj Okhriss", 3.97, 36.08, 1), ("El Hachimia", 3.83, 36.23, 1), ("Bir Ghbalou", 3.58, 36.26, 1)],
        "centres": ["Bouira", "Ain Bessem", "Sour El Ghozlane"],
        "fields": 140, "farmers": 115, "combines": 6, "trucks": 24,
        "areas": [(0.80, 1, 8), (0.97, 8, 30), (1.00, 30, 80)],
        "crops": {"durum_wheat": 0.45, "soft_wheat": 0.20, "barley": 0.27, "triticale": 0.04, "oats": 0.04},
        "irrigated": 0.12, "climate": (0.8, 1.05), "storm": "2026-06-20",
        "breakdown": {"combine_id": "cmb_003", "date": "2026-06-15", "repair_days": 2},
    },
    "guelma_2026_small": {
        "wilaya": "Guelma", "code": 24, "phone": "037", "seed": 24,
        "about": "Small and fast: 60 fields and 4 combines, so an optimized plan takes seconds (quick demos).",
        "communes": [("Guelma", 7.43, 36.46, 1), ("Oued Zenati", 7.16, 36.31, 2), ("Heliopolis", 7.44, 36.50, 1),
                     ("Bouchegouf", 7.73, 36.47, 1), ("Hammam Debagh", 7.27, 36.46, 1)],
        "centres": ["Guelma", "Oued Zenati"],
        "fields": 60, "farmers": 45, "combines": 4, "trucks": 10,
        "areas": [(0.70, 1, 10), (0.95, 10, 35), (1.00, 35, 70)],
        "crops": {"durum_wheat": 0.50, "soft_wheat": 0.18, "barley": 0.24, "triticale": 0.04, "oats": 0.04},
        "irrigated": 0.10, "climate": (1.2, 1.2), "storm": "2026-06-19",
        "breakdown": {"combine_id": "cmb_002", "date": "2026-06-14", "repair_days": 2},
    },
}

SETIF_ABOUT = "The original demo: 200 fields, 12 combines (2026-like shortage)."


def shifted_normals(dt: float, rain: float) -> dict:
    base = json.loads(S.NORMALS_FILE.read_text(encoding="utf-8"))
    out = dict(base)
    out["source"] = f"{base.get('source', 'Setif normals')}; demo shift {dt:+.1f} degC, rain x{rain}"
    out["tmax"] = [round(v + dt, 2) for v in base["tmax"]]
    out["tmin"] = [round(v + dt, 2) for v in base["tmin"]]
    for k in ("rain_mean_mm", "precip"):
        if k in base:
            out[k] = [round(v * rain, 3) for v in base[k]]
    return out


def build(pid: str) -> dict:
    p = PROFILES[pid]
    keep = {k: getattr(S, k) for k in ("WILAYA_CODE", "ADMIN_NAME", "COMMUNES", "CENTRE_COMMUNES", "N_FIELDS", "N_FARMERS",
                                       "N_COMBINES", "N_TRUCKS", "AREA_CLASSES", "CROP_SHARES", "IRRIGATED_SHARE",
                                       "STORM_DATES", "BREAKDOWN", "NORMALS_FILE")}
    normals = shifted_normals(*p["climate"])
    tmp = Path(tempfile.mkdtemp()) / "normals.json"
    tmp.write_text(json.dumps(normals), encoding="utf-8")
    try:
        S.WILAYA_CODE, S.ADMIN_NAME = p["code"], f"Dispatcher {p['wilaya']}"
        S.COMMUNES, S.CENTRE_COMMUNES = p["communes"], p["centres"]
        S.N_FIELDS, S.N_FARMERS, S.N_COMBINES, S.N_TRUCKS = p["fields"], p["farmers"], p["combines"], p["trucks"]
        S.AREA_CLASSES, S.CROP_SHARES, S.IRRIGATED_SHARE = p["areas"], p["crops"], p["irrigated"]
        S.STORM_DATES, S.BREAKDOWN = [date.fromisoformat(p["storm"])], p["breakdown"]
        S.NORMALS_FILE = tmp
        lons = [c[1] for c in p["communes"]]
        lats = [c[2] for c in p["communes"]]
        S.BBOX = {"lon_min": min(lons) - 0.3, "lon_max": max(lons) + 0.3, "lat_min": min(lats) - 0.3, "lat_max": max(lats) + 0.3}
        sc = S.build_scenario(pid, p["seed"])
        sc["_errors"] = S.validate(sc)
    finally:
        for k, v in keep.items():
            setattr(S, k, v)
        S.BBOX = {"lon_min": 4.9, "lon_max": 6.0, "lat_min": 35.6, "lat_max": 36.6}
    w = p["wilaya"]
    sc["name"] = f"{w} 2026 (synthetic demo data)"
    sc["wilaya_name"], sc["about"] = w, p["about"]
    sc["climate_normals"] = normals
    sc["office"] = {"name": f"Harvest office, wilaya of {w} (demo)", "phone": f"+213 {p['phone'][1:]} 00 00 00 (demo)",
                    "whatsapp": "+213 555 00 00 00 (demo)", "email": f"moisson@{pid.split('_')[0]}.example.dz",
                    "address": f"Direction des services agricoles, {w}", "hours": "Every day 07:00-20:00 during the harvest",
                    "note": "Demo contacts: replace them with the real ones (Contacts screen)."}
    sc["centre_phone_prefix"] = f"+213 {p['phone'][1:]} 00 00"
    return sc


def main() -> None:
    for pid in PROFILES:
        sc = build(pid)
        errs = sc.pop("_errors")
        out = S.OUT_DIR / f"{pid}.json"
        out.write_text(json.dumps(sc, indent=2, ensure_ascii=False), encoding="utf-8")
        ha = sum(f["area_ha"] for f in sc["fields"])
        print(f"{pid:22s} {len(sc['fields']):4d} fields {ha:7.0f} ha  {len(sc['combines']):3d} combines "
              f"({ha / len(sc['combines']):.0f} ha each)  {len(sc['centres'])} centres  {'OK' if not errs else errs}")


if __name__ == "__main__":
    main()
