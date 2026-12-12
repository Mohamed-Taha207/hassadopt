"""API tests on a temporary SQLite database seeded with the demo scenario."""
import json
import os
import tempfile
import time
import warnings
from datetime import datetime, timezone

import pytest

os.environ.setdefault("HASSAD_JWT_SECRET", "test-secret-" + "x" * 32)
os.environ.setdefault("HASSAD_UPLOAD_DIR", tempfile.mkdtemp())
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


def test_dropped_parts_are_not_served(client):
    assert client.get("/api/admin/loss-alerts", headers=admin(client)).status_code == 404
    assert client.get("/api/admin/plans/pln_0001/truck-routes", headers=admin(client)).json()["error"]["code"] == "NOT_PLANNED"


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


def wait_plan(c, a, pid):
    for _ in range(400):
        plan = c.get(f"/api/admin/plans/{pid}", headers=a).json()
        if plan["status"] in ("done", "failed"):
            return plan
        time.sleep(0.5)
    raise AssertionError("plan did not finish")


def test_centre_slots_and_contacts(client):
    a, h = admin(client), farmer(client)
    plan = client.get("/api/admin/plans", headers=a).json()["items"][-1]          # the published baseline plan
    assert plan["kpis"]["truck_loads"] > 0 and plan["kpis"]["truck_queue_hours"] is not None
    board = client.get(f"/api/admin/plans/{plan['id']}/centre-slots", headers=a).json()
    slots = [x for c in board["centres"] for x in c["slots"]]
    assert slots and all(x["bay"] >= 1 and x["wait_minutes"] >= 0 for x in slots)
    req = next(r for r in client.get("/api/requests", headers=h).json()["items"] if r["assignment"])
    assert req["assignment"]["centre_name"] and req["assignment"]["operator_phone"]
    contacts = client.get("/api/contacts").json()                                   # public, no login
    assert contacts["office"]["phone"] and len(contacts["centres"]) == 5
    r = client.put("/api/admin/contacts", headers=a, json={"phone": "+213 36 11 22 33"})
    assert r.json()["office"]["phone"] == "+213 36 11 22 33"


def test_claimed_date_needs_proof_and_gps_is_checked(client):
    a, h = admin(client), farmer(client)
    f = client.post("/api/fields", headers=h, json=NEW_FIELD).json()
    guess = client.get(f"/api/fields/{f['id']}/forecast", headers=h).json()["prediction"]["ready_from"]
    near = client.post("/api/requests", headers=h, json={"field_id": f["id"], "claimed_date": guess}).json()
    assert near["proof_status"] == "auto_accepted" and near["ripe_date_used"] == guess
    client.post(f"/api/requests/{near['id']}/cancel", headers=h)
    r = client.post("/api/requests", headers=h, json={"field_id": f["id"], "claimed_date": "2026-06-11"}).json()
    assert r["proof_status"] == "required" and r["proof_deadline"]
    now = datetime.now(timezone.utc).isoformat()
    far = json.dumps([{"lat": 35.0, "lon": 3.0, "t": now}] * 5)
    bad = client.post(f"/api/requests/{r['id']}/proofs", headers=h, data={"kind": "video", "gps_track": far, "captured_at": now},
                      files={"file": ("v.mp4", b"0" * 100, "video/mp4")})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "PROOF_CHECK_FAILED"
    on_field = json.dumps([{"lat": NEW_FIELD["lat"] + 0.0002 * i, "lon": NEW_FIELD["lon"], "t": now} for i in range(5)])
    ok = client.post(f"/api/requests/{r['id']}/proofs", headers=h, data={"kind": "video", "gps_track": on_field, "captured_at": now},
                     files={"file": ("v.mp4", b"0" * 100, "video/mp4")})
    assert ok.status_code == 201 and ok.json()["checks"]["gps_ok"]
    assert client.get(f"/api/admin/proofs/{ok.json()['id']}/file", headers=a).status_code == 200
    d = client.post(f"/api/admin/proofs/{ok.json()['id']}/decision", headers=a, json={"decision": "accept"}).json()
    assert d["status"] == "accepted"
    after = client.get(f"/api/requests/{r['id']}", headers=h).json()
    assert after["proof_status"] == "verified" and after["ripe_date_used"] == "2026-06-11"


def test_event_starts_a_replan_and_publishing_tells_farmers(client):
    a, h = admin(client), farmer(client)
    client.put("/api/admin/settings", headers=a, json={"solver_seconds_per_window": 1.0, "solver_min_stage_s": 0.2})
    ev = client.post("/api/admin/events", headers=a, json={"type": "combine_breakdown",
                                                           "payload": {"combine_id": "cmb_004", "date": "2026-06-12", "repair_days": 3}}).json()
    assert ev["replan_id"]
    plan = wait_plan(client, a, ev["replan_id"])
    assert plan["status"] == "done", plan["error"]
    assert plan["parent_plan_id"] and plan["diff_summary"] is not None
    sched = client.get(f"/api/admin/plans/{plan['id']}/combine-schedule", headers=a).json()["combines"]
    broken = [i for c in sched if c["combine_id"] == "cmb_004" for i in c["items"] if "2026-06-12" <= i["date"] <= "2026-06-14"]
    assert broken == []                                                            # the broken combine does nothing
    assert sum(client.get(f"/api/admin/plans/{plan['id']}/diff", headers=a).json()["summary"].values()) > 0
    pub = client.post(f"/api/admin/plans/{plan['id']}/publish", headers=a).json()
    n = pub["notifications"]
    assert n["changed"] + n["urgent"] + n["unchanged"] > n["first"]                # most farmers already had a slot
    kinds = {n["type"] for n in client.get("/api/notifications", headers=h).json()["items"]}
    assert "harvest_scheduled" in kinds


def test_simulation_baseline_replays_the_season(client):
    a = admin(client)
    sim = client.post("/api/admin/simulations", headers=a, json={"policy": "baseline", "seed": 3}).json()
    for _ in range(200):
        x = client.get(f"/api/admin/simulations/{sim['sim_id']}", headers=a).json()
        if x["status"] in ("done", "failed"):
            break
        time.sleep(0.5)
    assert x["status"] == "done", x["error"]
    assert x["kpis"]["expected_loss_t"] > 0 and x["kpis"]["guess_mean_error_days"] > 0
    frames = client.get(f"/api/admin/simulations/{sim['sim_id']}/timeline", headers=a).json()["frames"]
    assert frames and frames[-1]["harvested_t"] >= frames[0]["harvested_t"]
    cmp_ = client.get("/api/admin/compare", headers=a, params={"sim_a": sim["sim_id"], "sim_b": sim["sim_id"]}).json()
    assert cmp_["delta"]["expected_loss_t"] == 0
