"""API tests on a temporary SQLite database seeded with the demo scenario."""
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


@pytest.fixture(scope="module")
def client():
    dbm.init_db(f"sqlite:///{tempfile.mkdtemp()}/test.db")
    seed()
    with TestClient(app) as c:
        yield c


def login(c, phone, password="demo1234"):
    r = c.post("/api/auth/login", json={"phone": phone, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def admin(c):
    return login(c, "+213000000001")


def farmer(c):
    return login(c, "+213000000002")


NEW_FIELD = {"crop": "barley", "area_ha": 6.5, "lon": 5.40, "lat": 36.20, "irrigated": False, "sowing_date": "2025-12-01"}


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_register_login_and_profile(client):
    r = client.post("/api/auth/register", json={"name": "Test Farmer", "phone": "+213555000111", "password": "secret12"})
    assert r.status_code == 201 and r.json()["user"]["role"] == "farmer"
    assert client.post("/api/auth/register", json={"name": "X Y", "phone": "+213555000111", "password": "secret12"}).status_code == 409
    h = login(client, "+213555000111", "secret12")
    assert client.patch("/api/me", headers=h, json={"lang": "fr"}).json()["lang"] == "fr"
    bad = client.post("/api/auth/login", json={"phone": "+213555000111", "password": "wrong"})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_registration_rules(client):
    h = farmer(client)
    r = client.post("/api/fields", headers=h, json={k: v for k, v in NEW_FIELD.items() if k != "sowing_date"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "SOWING_DATE_REQUIRED"
    r = client.post("/api/fields", headers=h, json={**NEW_FIELD, "sowing_date": "2025-06-01"})
    assert r.json()["error"]["code"] == "SOWING_DATE_OUT_OF_SEASON"
    r = client.post("/api/fields", headers=h, json={**NEW_FIELD, "lon": 2.35, "lat": 48.85})      # Paris
    assert r.json()["error"]["code"] == "LOCATION_INVALID"
    r = client.post("/api/fields", headers=h, json=NEW_FIELD)
    assert r.status_code == 201 and r.json()["commune"] and r.json()["registered_at"]


def test_roles_are_enforced(client):
    assert client.get("/api/admin/combines").status_code == 401
    r = client.get("/api/admin/combines", headers=farmer(client))
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"


def test_request_gets_a_prediction_and_only_one_is_active(client):
    h = farmer(client)
    f = client.post("/api/fields", headers=h, json=NEW_FIELD).json()
    r = client.post("/api/requests", headers=h, json={"field_id": f["id"]})
    assert r.status_code == 201
    req = r.json()
    assert req["status"] == "predicted" and req["prediction"]["ready_from"]
    assert client.post("/api/requests", headers=h, json={"field_id": f["id"]}).status_code == 409
    assert client.post(f"/api/requests/{req['id']}/cancel", headers=h).json()["status"] == "cancelled"


def test_plan_publish_and_what_each_user_sees(client):
    a, h = admin(client), farmer(client)
    p = client.post("/api/admin/plans", headers=a, json={"mode": "baseline"}).json()
    for _ in range(120):
        plan = client.get(f"/api/admin/plans/{p['plan_id']}", headers=a).json()
        if plan["status"] in ("done", "failed"):
            break
        time.sleep(0.5)
    assert plan["status"] == "done", plan["error"]
    assert plan["kpis"]["fields_unscheduled"] == 0
    sched = client.get(f"/api/admin/plans/{p['plan_id']}/combine-schedule", headers=a).json()
    assert sched["combines"] and sched["combines"][0]["items"][0]["start"].endswith("+01:00")
    assert client.post(f"/api/admin/plans/{p['plan_id']}/publish", headers=a).json()["published"]
    req = client.get("/api/requests", headers=h, params={"status": "scheduled"}).json()["items"][0]
    assert req["assignment"]["combine_id"] and req["assignment"]["date"]
    assert client.get("/api/notifications", headers=h).json()["total"] >= 1
    # the combine operator of that combine sees the job on that day and can start it
    op = client.get(f"/api/admin/combines/{req['assignment']['combine_id']}", headers=a).json()["operator_user_id"]
    o = login(client, client.get(f"/api/admin/users/{op}", headers=a).json()["phone"])
    jobs = client.get("/api/my/jobs", headers=o, params={"date": req["assignment"]["date"]}).json()
    stop = next(s for s in jobs["stops"] if s["field_id"] == req["field_id"])
    r = client.post(f"/api/my/jobs/{stop['stop_id']}/status", headers=o, json={"status": "started"})
    assert r.json()["request_status"] == "in_progress"


def test_later_steps_answer_501_with_the_step(client):
    r = client.get("/api/admin/plans/pln_0001/truck-routes", headers=admin(client))
    assert r.status_code == 501 and "step 8" in r.json()["error"]["details"]["available_in"]


def test_events_settings_live_and_import(client):
    a = admin(client)
    r = client.post("/api/admin/events", headers=a, json={"type": "combine_breakdown", "payload": {"combine_id": "cmb_002"}})
    assert r.status_code == 201
    assert client.get("/api/admin/combines/cmb_002", headers=a).json()["status"] == "broken"
    assert client.put("/api/admin/settings", headers=a, json={"nope": 1}).status_code == 422
    assert client.put("/api/admin/settings", headers=a, json={"price_usd_per_t": 320}).json()["settings"]["price_usd_per_t"] == 320
    feats = client.get("/api/admin/live", headers=a).json()["features"]
    assert {f["properties"]["kind"] for f in feats} == {"combine", "truck", "centre"}
    csv_text = ("farmer_phone,farmer_name,field_name,lon,lat,area_ha,crop,variety,sowing_date,irrigated,submitted_at\n"
                "+213777000001,Imported One,P1,5.41,36.19,4.0,durum_wheat,Vitron,2025-12-10,no,\n"
                "+213777000002,Imported Two,P2,5.41,36.19,4.0,durum_wheat,Vitron,,no,\n")
    r = client.post("/api/admin/import/requests", headers=a, files={"file": ("export.csv", csv_text, "text/csv")}).json()
    assert r["created"]["requests"] == 1 and r["rejected"][0]["errors"][0].startswith("SOWING_DATE_REQUIRED")
