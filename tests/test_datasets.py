"""Demo datasets for several wilayas: valid files, switch from the API, wilaya-specific office, climate and accounts."""
import json
import os
import tempfile
import time
import warnings

import pytest

os.environ.setdefault("HASSAD_JWT_SECRET", "test-secret-" + "x" * 32)
warnings.filterwarnings("ignore")

from fastapi.testclient import TestClient  # noqa: E402

from api import db as dbm  # noqa: E402
from api.main import app  # noqa: E402
from api.seed import seed  # noqa: E402
from engine import weather  # noqa: E402
from engine.readiness import SCENARIO_DIR  # noqa: E402
from sim import scenario as S  # noqa: E402
from sim.wilayas import PROFILES, build  # noqa: E402


@pytest.fixture(scope="module")
def client():
    dbm.init_db(f"sqlite:///{tempfile.mkdtemp()}/test.db")
    seed()
    with TestClient(app) as c:
        yield c
    weather.use_normals(None)


def test_files_are_up_to_date_and_valid():
    for pid in PROFILES:
        sc = build(pid)
        assert sc.pop("_errors") == [], pid
        on_disk = json.loads((SCENARIO_DIR / f"{pid}.json").read_text(encoding="utf-8"))
        assert on_disk == json.loads(json.dumps(sc)), f"{pid}: run python -m sim.wilayas"
    assert S.WILAYA_CODE == 19 and S.N_FIELDS == 200          # the Setif generator is left untouched


def test_switch_dataset(client):
    a = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"phone": "+213000000001", "password": "demo1234"}).json()["token"]}
    lst = client.get("/api/admin/scenarios", headers=a).json()
    assert {x["id"] for x in lst} >= {"setif_2026_demo", *PROFILES}
    assert [x["id"] for x in lst if x["current"]] == ["setif_2026_demo"]

    r = client.post("/api/admin/scenarios/guelma_2026_small/load", headers=a)
    assert r.status_code == 200 and r.json()["counts"]["fields"] == 60
    assert "Guelma" in client.get("/api/contacts").json()["office"]["name"]
    assert client.get("/api/me", headers=a).json()["name"] == "Dispatcher Guelma"
    assert weather.load_normals()["source"].endswith("rain x1.2")       # Guelma's climate drives the guesser
    acc = client.get("/api/demo-accounts").json()
    driver = client.post("/api/auth/login", json={"phone": acc["driver"], "password": "demo1234"}).json()
    assert driver["user"]["role"] == "combine_operator"
    sim = client.post("/api/admin/simulations", headers=a, json={"policy": "baseline", "seed": 1}).json()
    assert client.get(f"/api/admin/simulations/{sim['sim_id']}", headers=a).json()["scenario_id"] == "guelma_2026_small"
    for _ in range(120):                                   # let the simulation finish before switching back
        if client.get(f"/api/admin/simulations/{sim['sim_id']}", headers=a).json()["status"] in ("done", "failed"):
            break
        time.sleep(0.5)

    assert client.post("/api/admin/scenarios/nowhere/load", headers=a).status_code == 404
    client.post("/api/admin/scenarios/setif_2026_demo/load", headers=a)
    assert weather.load_normals() is not None and "demo shift" not in weather.load_normals()["source"]
