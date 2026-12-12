"""Impact across wilayas: finished simulations are kept in a ledger that survives dataset switches."""
import os
import tempfile
import warnings

import pytest

os.environ.setdefault("HASSAD_JWT_SECRET", "test-secret-" + "x" * 32)
warnings.filterwarnings("ignore")

from fastapi.testclient import TestClient  # noqa: E402

from api import db as dbm  # noqa: E402
from api.main import app  # noqa: E402
from api.models import Simulation  # noqa: E402
from api.seed import seed  # noqa: E402
from engine import weather  # noqa: E402


@pytest.fixture(scope="module")
def client():
    os.environ["HASSAD_DATA_DIR"] = tempfile.mkdtemp()
    dbm.init_db(f"sqlite:///{tempfile.mkdtemp()}/test.db")
    seed()
    with TestClient(app) as c:
        yield c
    weather.use_normals(None)
    os.environ.pop("HASSAD_DATA_DIR", None)


def add_sim(sid, dataset, policy, loss, missed, at):
    with dbm.SessionLocal() as db:
        db.add(Simulation(id=sid, created_at=at, scenario_id=dataset, policy=policy, seed=1, status="done", progress=1.0,
                          params={"real_queue": True}, kpis={"expected_loss_t": loss, "expected_loss_usd": loss * 300,
                                                             "fields_over_guarantee": missed, "days_over_guarantee_total": missed * 3,
                                                             "combine_transfer_km": 1000.0}))
        db.commit()


def test_impact_accumulates_across_wilayas(client):
    a = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"phone": "+213000000001", "password": "demo1234"}).json()["token"]}
    assert client.get("/api/admin/impact", headers=a).json()["seasons"] == 0
    add_sim("sim_0001", "setif_2026_demo", "baseline", 170.0, 64, "2026-12-12T10:00:00+01:00")
    add_sim("sim_0002", "setif_2026_demo", "optimized", 140.0, 15, "2026-12-12T10:05:00+01:00")
    assert client.get("/api/admin/impact", headers=a).json()["saved"]["expected_loss_t"] == 30.0

    client.post("/api/admin/scenarios/guelma_2026_small/load", headers=a)      # wipes the database
    add_sim("sim_0001", "guelma_2026_small", "baseline", 50.0, 10, "2026-12-12T11:00:00+01:00")
    add_sim("sim_0002", "guelma_2026_small", "optimized", 40.0, 4, "2026-12-12T11:05:00+01:00")
    im = client.get("/api/admin/impact", headers=a).json()
    assert im["seasons"] == 2 and sorted(im["wilayas"]) == ["Guelma", "Setif"]
    assert im["saved"]["expected_loss_t"] == 40.0 and im["saved"]["fields_over_guarantee"] == 55
    assert im["saved_per_1000_ha"]["expected_loss_t"] == round(1000 * 40 / im["area_ha"], 3)

    assert client.delete("/api/admin/impact", headers=a).status_code == 204
    assert client.get("/api/admin/impact", headers=a).json()["seasons"] == 0     # the reset is not undone by back-fill
    client.post("/api/admin/scenarios/setif_2026_demo/load", headers=a)
