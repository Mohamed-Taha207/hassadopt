"""Season simulations in the background (step 9): one policy, one seed, replayed against a hidden truth."""
from __future__ import annotations

import threading
import traceback

from engine.readiness import load_scenario
from engine.simulator import simulate

from . import db as dbm
from . import impact
from .bridge import settings
from .models import Simulation
from .planner import _lock


def run(sim_id: str) -> None:
    with _lock:
        db = dbm.SessionLocal()
        sim = db.get(Simulation, sim_id)
        try:
            sim.status = "running"
            db.commit()

            def progress(x: float) -> None:
                sim.progress = round(x, 2)
                db.commit()

            out = simulate(load_scenario(sim.scenario_id), settings(db), "baseline" if sim.policy == "baseline" else "optimized",
                           seed=sim.seed, proofs=bool(sim.params.get("real_queue", True)),
                           time_limit_s=sim.params.get("time_limit_s"), progress=progress)
            sim.kpis, sim.frames, sim.progress, sim.status = out["kpis"], out["frames"], 1.0, "done"
            sim.params = {**sim.params, "time_s": out["time_s"], "solver": out["solver"], "knowledge_events": len(out["knowledge"])}
        except Exception as exc:
            sim.status, sim.error = "failed", f"{type(exc).__name__}: {exc}"
            traceback.print_exc()
        finally:
            db.commit()
            try:
                impact.record(sim)              # kept across dataset switches (impact across wilayas)
            except Exception:
                traceback.print_exc()
            db.close()


def start(sim_id: str) -> None:
    threading.Thread(target=run, args=(sim_id,), daemon=True).start()
