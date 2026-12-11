"""Export the contract for the website (Person A):

    python -m api.export_contract            # ~2 min (runs a real optimized plan)

writes  contract/openapi.yaml     every endpoint, body and parameter (also live at /docs)
        contract/fixtures/*.json  real answers of this API on the demo data, to use as mocks
"""
from __future__ import annotations

import json
import os
import tempfile
import time
import warnings
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "contract"


def main(time_limit_s: float = 100) -> None:
    warnings.filterwarnings("ignore")
    os.environ.setdefault("HASSAD_JWT_SECRET", "export-only-" + "x" * 32)
    from fastapi.testclient import TestClient

    from . import db as dbm
    from .main import app
    from .seed import seed

    dbm.init_db(f"sqlite:///{tempfile.mkdtemp()}/export.db")
    seed()
    (OUT / "fixtures").mkdir(parents=True, exist_ok=True)
    (OUT / "openapi.yaml").write_text(yaml.safe_dump(app.openapi(), sort_keys=False, allow_unicode=True), encoding="utf-8")

    c = TestClient(app)
    saved = []

    def save(name: str, r):
        body = r.json() if r.content else None
        (OUT / "fixtures" / f"{name}.json").write_text(
            json.dumps({"request": f"{r.request.method} {r.request.url.path}"
                        + (f"?{r.request.url.query.decode()}" if r.request.url.query else ""),
                        "status": r.status_code, "body": body}, indent=2, ensure_ascii=False), encoding="utf-8")
        saved.append(name)
        return body

    def auth(phone):
        body = save(f"auth_login_{phone[-4:]}", c.post("/api/auth/login", json={"phone": phone, "password": "demo1234"}))
        return {"Authorization": "Bearer " + body["token"]}

    A, F = auth("+213000000001"), auth("+213000000002")
    save("me_farmer", c.get("/api/me", headers=F))
    fields = save("fields_list_farmer", c.get("/api/fields", headers=F))
    fid = fields["items"][0]["id"]
    save("field_detail", c.get(f"/api/fields/{fid}", headers=F))
    save("field_forecast", c.get(f"/api/fields/{fid}/forecast", headers=F))
    save("field_create_rejected_no_sowing_date", c.post("/api/fields", headers=F, json={
        "crop": "barley", "area_ha": 5, "lon": 5.4, "lat": 36.2, "irrigated": False}))
    new = save("field_create_ok", c.post("/api/fields", headers=F, json={
        "name": "Parcelle test", "crop": "durum_wheat", "variety": "Vitron", "area_ha": 7.5, "irrigated": False,
        "sowing_date": "2025-12-05", "geometry": {"type": "Polygon", "coordinates": [[[5.40, 36.19], [5.41, 36.19],
                                                                                      [5.41, 36.20], [5.40, 36.20], [5.40, 36.19]]]}}))
    save("request_create", c.post("/api/requests", headers=F, json={"field_id": new["id"], "notes": "Accès par la piste nord"}))
    for name, path in [("admin_combines", "/api/admin/combines"), ("admin_trucks", "/api/admin/trucks?page_size=5"),
                       ("admin_centres", "/api/admin/centres"), ("admin_technicians", "/api/admin/technicians"),
                       ("admin_users", "/api/admin/users?page_size=5"), ("admin_settings", "/api/admin/settings"),
                       ("admin_requests_barley", "/api/admin/requests?crop=barley&page_size=3"),
                       ("admin_events", "/api/admin/events"), ("admin_live", "/api/admin/live"),
                       ("admin_scenarios", "/api/admin/scenarios"),
                       ("not_implemented_yet_example", "/api/admin/plans/pln_0001/truck-routes")]:
        save(name, c.get(path, headers=A))

    print(f"running an optimized plan ({time_limit_s:.0f} s)...")
    p = save("plan_create", c.post("/api/admin/plans", headers=A, json={"mode": "optimized", "time_limit_s": time_limit_s}))
    while True:
        plan = c.get(f"/api/admin/plans/{p['plan_id']}", headers=A).json()
        if plan["status"] in ("done", "failed"):
            break
        time.sleep(2)
    if plan["status"] != "done":
        raise SystemExit(f"plan failed: {plan['error']}")
    pid = p["plan_id"]
    save("plan_detail", c.get(f"/api/admin/plans/{pid}", headers=A))
    save("plans_list", c.get("/api/admin/plans", headers=A))
    save("plan_combine_schedule", c.get(f"/api/admin/plans/{pid}/combine-schedule", headers=A))
    save("plan_field_assignments", c.get(f"/api/admin/plans/{pid}/field-assignments", headers=A))
    save("plan_combine_locations", c.get(f"/api/admin/plans/{pid}/combine-locations", headers=A))
    save("plan_publish", c.post(f"/api/admin/plans/{pid}/publish", headers=A))
    reqs = save("requests_list_farmer", c.get("/api/requests", headers=F))
    save("request_detail_scheduled", c.get(f"/api/requests/{reqs['items'][0]['id']}", headers=F))
    save("notifications_farmer", c.get("/api/notifications", headers=F))

    first = next(x for x in save("plan_combine_schedule", c.get(f"/api/admin/plans/{pid}/combine-schedule", headers=A))
                 ["combines"] if x["items"])
    op = c.get(f"/api/admin/combines/{first['combine_id']}", headers=A).json()["operator_user_id"]
    O = auth(c.get(f"/api/admin/users/{op}", headers=A).json()["phone"])
    save("my_jobs_combine_operator", c.get("/api/my/jobs", headers=O, params={"date": first["items"][0]["date"]}))
    save("event_create_storm", c.post("/api/admin/events", headers=A, json={
        "type": "storm_forecast", "payload": {"wilaya_codes": [19], "date": "2026-06-25", "severity": "high"}}))
    print(f"wrote contract/openapi.yaml and {len(set(saved))} fixtures in contract/fixtures/")


if __name__ == "__main__":
    main()
