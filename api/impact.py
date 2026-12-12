"""Impact ledger: every finished simulation is kept here, across dataset switches and restarts.

Loading another wilaya's dataset wipes the database, so results are also written to a small JSON file in the data
folder (HASSAD_DATA_DIR, a Docker volume). The summary pairs, for each dataset and seed, the latest
"first come first served" run with the latest "optimized + real queue" run (same hidden truth), and adds the
differences up across all wilayas: grain and money saved, promises kept, waiting avoided, per hectare.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from engine.readiness import load_scenario

ROOT = Path(__file__).resolve().parents[1]
_io = threading.Lock()
MEASURES = ["expected_loss_t", "expected_loss_usd", "fields_over_guarantee", "days_over_guarantee_total",
            "avg_wait_small_farm_days", "combine_transfer_km", "truck_queue_hours", "truck_km", "combine_idle_hours"]


def ledger_path() -> Path:
    return Path(os.environ.get("HASSAD_DATA_DIR", ROOT / "data" / "runtime")) / "impact_ledger.json"


def _read() -> list[dict]:
    p = ledger_path()
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    except (OSError, ValueError):
        return []


def _dataset_info(scenario_id: str) -> dict:
    try:
        sc = load_scenario(scenario_id)
    except Exception:
        return {"wilaya": scenario_id, "area_ha": None, "fields": None}
    return {"wilaya": sc.get("wilaya_name", "Setif"), "area_ha": round(sum(f["area_ha"] for f in sc["fields"]), 1),
            "fields": len(sc["fields"]), "wilaya_code": sc.get("wilaya_code")}


def record(sim) -> None:
    """Add (or replace) one finished simulation in the ledger."""
    if sim.status != "done" or not sim.kpis:
        return
    key = f"{sim.scenario_id}:{sim.id}:{sim.created_at}"
    row = {"key": key, "sim_id": sim.id, "created_at": sim.created_at, "dataset": sim.scenario_id, "policy": sim.policy,
           "real_queue": bool((sim.params or {}).get("real_queue", True)), "seed": sim.seed,
           "kpis": {k: sim.kpis.get(k) for k in MEASURES if isinstance(sim.kpis.get(k), (int, float))},
           **_dataset_info(sim.scenario_id)}
    with _io:
        rows = [r for r in _read() if r["key"] != key] + [row]
        p = ledger_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        tmp.replace(p)


def reset(existing_keys: list[str]) -> None:
    """Empty the ledger; runs that exist right now are not added back by the back-fill."""
    with _io:
        p = ledger_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("[]", encoding="utf-8")
        ign = p.with_name("impact_ignored.json")
        old = json.loads(ign.read_text(encoding="utf-8")) if ign.exists() else []
        ign.write_text(json.dumps(sorted(set(old) | set(existing_keys))), encoding="utf-8")


def ignored() -> set[str]:
    p = ledger_path().with_name("impact_ignored.json")
    try:
        return set(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else set()
    except ValueError:
        return set()


def summary() -> dict:
    rows = sorted(_read(), key=lambda r: r["created_at"])
    latest: dict[tuple, dict] = {}
    for r in rows:
        kind = "baseline" if r["policy"] == "baseline" else ("optimized" if r["real_queue"] else None)
        if kind:
            latest[(r["dataset"], r["seed"], kind)] = r
    pairs = []
    for (ds, seed, kind), base in latest.items():
        if kind != "baseline" or (ds, seed, "optimized") not in latest:
            continue
        opt = latest[(ds, seed, "optimized")]
        saved = {k: round(base["kpis"][k] - opt["kpis"][k], 2) for k in MEASURES if k in base["kpis"] and k in opt["kpis"]}
        pairs.append({"dataset": ds, "wilaya": base["wilaya"], "seed": seed, "area_ha": base.get("area_ha"),
                      "fields": base.get("fields"), "baseline": base["sim_id"], "optimized": opt["sim_id"],
                      "baseline_kpis": base["kpis"], "optimized_kpis": opt["kpis"], "saved": saved})
    total = {k: round(sum(p["saved"].get(k, 0) for p in pairs), 2) for k in MEASURES}
    area = round(sum(p["area_ha"] or 0 for p in pairs), 1)
    per_1000 = {k: round(1000 * v / area, 3) if area else None for k, v in total.items()}
    return {"pairs": sorted(pairs, key=lambda p: (p["wilaya"], p["seed"])), "seasons": len(pairs),
            "wilayas": sorted({p["wilaya"] for p in pairs}), "area_ha": area, "fields": sum(p["fields"] or 0 for p in pairs),
            "saved": total, "saved_per_1000_ha": per_1000, "runs_recorded": len(rows)}
