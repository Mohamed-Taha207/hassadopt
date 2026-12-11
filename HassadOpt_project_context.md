# HassadOpt: Project Context (for an AI or developer joining the team)

> **How to use this document**
> You are joining a 2-person team building a hackathon project. The work is split into two workstreams:
> - **Workstream A: Website** (admin side + normal-user side)
> - **Workstream B: Engine + API + DevOps** (prediction, optimization, routing, simulation, backend, infrastructure)
>
> Read the whole document, then **state which workstream you are taking** before writing code.
> The two workstreams are built separately and merged at the end through the **API contract in Section 7**.
> **Do not change the contract on your own.** If you need a change, write it in the "Contract change requests" section at the end and wait for agreement.
> Code, identifiers and comments are in English. The UI must support Arabic (RTL), French and English.
> "HassadOpt" is a working name and can be renamed.

---

## 1. Hackathon context

- **Event:** computer science hackathon in Algeria.
- **Theme:** *"How can technology help Algeria use its resources more sustainably and build a greener future?"*
- **Organizer guidance:** the best projects help Algeria's economy by using a resource sustainably (preferably a green/renewable one).
- **Lesson from a previous attempt:** an earlier idea (bottle-collection machines + a map app) was rejected by judges for **"no added value"**. The judges want a **real computing contribution** (algorithms that make decisions), not just a data-collection platform with forms and a map.
- **So the core of this project is a decision engine.** The website exists to feed it and to *show its decisions and their impact*.

---

## 2. The problem (real, documented, current)

Algeria's cereal harvest (wheat and barley) loses a large share of the grain in the field, and the national harvest logistics (combines, trucks, collection centres) are coordinated mostly by hand.

### 2.1 Facts from the 2026 campaign

| Fact | Source |
|---|---|
| FAO estimates Algeria's 2026 cereal crop at **5 million tonnes**, about 30% above the 5-year average and the highest since 2019. | TSA (FAO) [S1] |
| The press reported an **unprecedented shortage of combine harvesters** in 2026; more than 1,100 deployed machines were not enough. | TSA [S2] |
| The ministry launched **hassad.dz** (29 June 2026) so farmers can **request** a combine, with **1,300+ combines** mobilised by OAIC and AgroDrive. | Ennahar, Radio Algérie, TSA [S3][S4] |
| Each wilaya has **committees** gathering the agencies involved, which handle the distribution of machines. | TSA [S2] |
| Harvest starts in the **south** (late April) and machines are **redistributed northward** as southern harvests finish. On 27 Apr 2026, 332 combines and 765 trucks were deployed in southern wilayas. | TSA, Radio Algérie [S5][S6] |
| **1,200+ trucks** were requisitioned and **307 local storage centres** opened in 2026. | TSA [S7] |
| In past seasons, combines often **dumped grain on tarps on the bare ground for lack of trucks**; storage centres can be **~100 km** from fields. | TSA [S7] |
| Farmers used to wait **up to 48 hours in queues** to unload at collection centres. | TSA [S8] |
| Bag-type combines rented by cooperatives at 4,000 DA/ha sometimes **sit unused** in cooperative yards, while other areas lack machines (an allocation inefficiency). | TSA [S5] |
| Ripe grain left waiting loses yield: **shattering**, plus **fire and storm** risk; machines can only harvest when grain moisture is low. | TSA [S5] |
| **OAIC already receives intake figures electronically** from the new collection centres, so data pipelines exist. | TSA [S9] |

### 2.2 Losses

| Fact | Source |
|---|---|
| Field measurements (trays placed under passing combines) show harvest losses **up to 20%** of production, against **1–2%** in international norms. | TSA (ITGC Sétif) [S10] |
| ITGC Sétif's breakdown of causes: badly set threshing drum **5–6%**, straw-clogged grates **3–4%**, dull cutter bar / badly placed reel **2–3%**. Main cause cited: operators' lack of technical mastery. | TSA [S10] |
| In M'sila wilaya alone, grain lost at harvest is estimated at **300,000–400,000 quintals**. A typical wheat import ship holds ~**100,000 quintals** (10,000 t). | TSA [S10] |
| Harvest **delay** after maturity costs **0.2–0.5% of wheat yield per day** and **~0.5% per day for barley** (field trials, Western Australia). | DPIRD WA [S11] |

### 2.3 Prices (to value the losses)

| Fact | Source |
|---|---|
| 2026 OAIC import tenders: soft wheat **$268–321/t**, durum **$315–327/t** (cost and freight). | TSA [S12][S13][S14] |
| FAO: Algeria still needs ~**8.5 Mt** of imported wheat in 2026/27, so every tonne saved in the field is a tonne not imported. | FAO GIEWS [S15] |
| OAIC producer purchase prices (since 2022): durum **6,000 DA/q**, soft wheat **5,000 DA/q**, barley **3,400 DA/q**. | TSA [S16] |

### 2.4 Computed impact (our own calculation; assumptions stated)

Grain lost is valued at import replacement cost ($270–330/t) on a 5 Mt crop.

| Loss rate | Grain lost | Import ships (10 kt) | Replacement cost |
|---|---|---|---|
| 2% (international norm) | 0.10 Mt | 10 | $28–34M |
| 10% | 0.56 Mt | 56 | $150–183M |
| 20% (worst measured) | 1.25 Mt | 125 | $338–412M |

- **Rule of thumb:** each percentage point of loss avoided = **50,000 t ≈ 5 ships ≈ $13.5–16.5M per year**.
- **Scheduling/routing alone** (assumption: cut the average wait after ripeness by 2–4 days, at 0.2–0.5%/day) recovers **0.4–2% of the crop = 20–100 kt = $5–33M/year**.
- **Loss hunter** (Section 5, module 5), recovering 1–3 points of the machine-setting losses: **50–150 kt = $13–50M/year**.
- **Defensible pitch:** roughly **$20–80M/year** of grain kept in Algeria (upper bound $340–410M if losses fell from 20% to the 2% norm).
- **Green framing:** saved grain means the land, water, fertilizer and diesel already spent are not wasted, fewer import ships are needed, and trucks and combines idle less (fuel).

---

## 3. What already exists vs our added value

**Already exists (cite it, don't claim to have invented it):**
- **Monsanto/Bayer patent** US12141880: mixed-integer model routing a fleet of combines between farms, re-solved when data changes [S17].
- **Academic work:** integer programming for harvester routing across multiple fields for farm groups sharing machinery (Plessen, arXiv:1703.08999) [S18].
- **In-field sync:** John Deere Machine Sync, Case IH Cart Automation coordinate a combine with a grain cart inside one field [S19].
- **Algeria:**
  - **hassad.dz** collects combine requests [S3].
  - The **national agricultural information system** (June 2026) tracks seed/fertilizer stock [S20].
  - A Guelma master's project (**AGRICO.DZ**, 2025) built an equipment/transport booking platform [S21].
  - **None of these optimizes who gets which machine, when, and how trucks and centres synchronize.**

**Our added value:**
1. A decision engine for a **shared public fleet at national scale** (OAIC + AgroDrive + cooperatives + private owners), not a single private farm.
2. It handles the **south-to-north harvest wave** (multi-wilaya fleet migration).
3. It **synchronizes combines, trucks and collection-centre unloading slots**, killing idle combines and 48-hour queues.
4. The **loss hunter** finds probably mis-set combines from delivery data and routes technicians to them, attacking the biggest loss slice.
5. A **simulation benchmark** proves the gain against today's first-come-first-served practice.

---

## 4. Product overview

**One sentence:** a decision engine that sits behind hassad.dz. Every evening it publishes tomorrow's plan (which combine goes to which field, which truck serves which combine, which centre and unloading slot each truck uses). It re-plans during the day when events happen, and it flags combines that are probably losing grain.

### 4.1 User roles

| Role | Side | What they do |
|---|---|---|
| `farmer` | Normal user | Registers fields, requests harvest, sees predicted ready window, assigned combine/date, delivery result |
| `combine_operator` | Normal user (driver mode) | Sees today's jobs, marks start/done/issue/breakdown |
| `truck_driver` | Normal user (driver mode) | Sees pickup/unload stops and centre slots, marks status |
| `technician` | Normal user (driver mode) | Sees the tour of combines to check, records findings |
| `admin` (dispatcher: OAIC / wilaya committee / cooperative) | Admin | Manages fleet and centres, runs and publishes plans, handles events, watches KPIs and alerts, runs simulations |
| `superadmin` | Admin | Users, roles, parameters |

### 4.2 Architecture

```
            ┌─────────────────────────── Workstream A ───────────────────────────┐
            │  Web app (React + TS)                                              │
            │  ├─ Normal-user side (mobile-first): farmer + driver modes         │
            │  └─ Admin side (desktop): map, Gantt, KPIs, events, simulation     │
            └───────────────▲────────────────────────────────────────────────────┘
                            │  REST JSON (+ optional WebSocket)  ← CONTRACT (Section 7)
            ┌───────────────┴──────────── Workstream B ──────────────────────────┐
            │  API server (FastAPI)  ── auth (JWT), CRUD, plans, events, sims    │
            │       │                                                            │
            │       ├─ Job queue (Redis + RQ) ── Worker: runs engine jobs        │
            │       │                                                            │
            │  Engine (Python package)                                           │
            │   1 readiness  2 allocator  3 dispatcher  4 centre slots           │
            │   5 loss hunter  6 re-planner  + scenario generator + simulator    │
            │       │                                                            │
            │  PostgreSQL + PostGIS     OSRM (road times, Algeria OSM)           │
            │  Open-Meteo API (weather forecast + history)                       │
            └────────────────────────────────────────────────────────────────────┘
```

---

## 5. The engine (Workstream B core): modules in detail

The judges care most about this. Every module must be explainable in one slide: input, method, output.

### Module 1: Readiness estimator (operation: *predict*)

- **Input:**
  - field (location, area, crop, variety, sowing date, irrigated yes/no)
  - weather: daily Tmax/Tmin/precip, history since sowing + 16-day forecast (Open-Meteo)
- **Method (simple, explainable, no deep learning):**
  - Growing degree days: `GDD(t) = Σ max(0, (Tmax+Tmin)/2 − Tbase)` from sowing, with `Tbase = 0 °C` for wheat and barley.
  - Maturity is reached when `GDD ≥ G_crop`. `G_crop` is a **config parameter that must be calibrated with ITGC data**. Placeholder defaults: barley 1,600, soft wheat 1,900, durum wheat 2,000 °C·day. Mark these clearly as placeholders.
  - Uncertainty: compute with `G_crop × (1 ± 5%)` → **ready window** `[ready_from, ready_to]`.
  - Harvestable days: days without significant rain (placeholder: < 2 mm in the previous 24 h); config thresholds.
  - Yield: `expected_tonnes = area_ha × base_yield(crop, wilaya, irrigated)`. Base yields come from the scenario/config. An optional NDVI factor is a stretch goal; don't add ML for show.
  - Loss rate per day of delay `r_crop`: wheat 0.002–0.005 (default 0.003), barley 0.005; optional multiplier on storm-forecast days.
- **Output per field:** `ready_from`, `ready_to`, `harvestable_days[]`, `expected_tonnes`, `loss_rate_per_day`, `confidence`.

### Module 2: Combine allocator (operation: *schedule / assign*)

- **Input:** field windows (module 1), combines (position, capacity in ha/day, grain tank in t, availability, home wilaya), road travel times (OSRM), rain days.
- **Decision:** which combine harvests which field, in which order, on which days.
- **Model (CP-SAT, OR-Tools):**
  - For each (combine `c`, field `f`), an **optional interval** with duration `area_f / cap_c` (in working hours, spread over days with daily working-hour limits).
  - Each field is covered by exactly one interval (MVP); splitting a field across several combines is a stretch goal.
  - Per combine: **NoOverlap with sequence-dependent transition times** = road travel time between fields. Long moves between wilayas use a "transfer" duration (combine moved by lowbed truck).
  - A field cannot start before `ready_from`. Rain days are blocked (zero capacity).
  - Breakdowns: combine unavailable intervals.
  - Lateness: `L_f = max(0, end_f − ready_from_f)` in days.
- **Objective:**
  ```
  minimize  Σ_f expected_tonnes_f × r_f × L_f        (expected grain lost)
          + α × Σ travel_time                       (fuel / time)
          + β × max_{f ∈ small farms} wait_f        (fairness)
  ```
  α and β are configurable weights.
- **Scale:**
  - Demo scale (~200 fields, ~30 combines, 7-day horizon) is solved directly with a time limit of 60 s.
  - National scale: decompose by region/commune clusters, use large neighbourhood search (LNS), and a rolling horizon.
- **Output:** per combine, an ordered list of `{field_id, date, start, end, travel_in_minutes, ha, expected_tonnes}` (a Gantt).

### Module 3: Truck dispatcher (operation: *route + synchronize*)

- **Input:** combine plan (module 2), trucks (position, capacity in t), centres (position, bays, unload time, hours), travel times.
- **Load generation:**
  - Combine productivity `p_c [t/h] = (cap_ha_day / working_hours) × yield_t_per_ha`.
  - A **full tank event** happens every `tank_t / p_c` hours.
  - A truck must arrive before the *next* tank is full, otherwise the combine idles; record idle minutes.
- **Model:**
  - **Pickup-and-delivery VRP with time windows and multiple trips** (OR-Tools routing: pickup/delivery pairs, capacity, time windows; centres as delivery nodes).
  - Real-time mode: an **insertion heuristic** re-run every 15–30 min (simulated clock), warm-started from the last plan.
- **Objective:** minimize combine idle time + truck km + queue time.
- **Output:** per truck, an ordered list of stops `{seq, type: pickup|unload, combine_id|centre_id, eta, load_t, slot_id}` + route geometry.

### Module 4: Centre slot planner (operation: *queue / appointment scheduling*)

- **Input:** truck arrival estimates, centre bays `k`, unload service time `s`, opening hours, storage capacity.
- **Decision:** which centre each truck unloads at (not always the nearest), and which time slot.
- **Method:** slot grid (10–15 min), assignment ILP or greedy that minimizes travel + waiting, with bay capacity per slot.
- **Output:** slot board per centre `{slot_id, centre_id, bay, start, end, truck_id}`; expected queue length per centre per hour.
- **MVP:** this can be folded into module 3 by choosing the centre during routing; a separate slot board is a stretch goal.

### Module 5: Loss hunter (operation: *detect anomaly + route technicians*)

- **Input:** for each combine, per day: hectares harvested (from plan/status) and tonnes delivered (centre intake data); expected yield of those fields; peers = combines harvesting the same crop in the same commune/zone the same days.
- **Detection (plain statistics):**
  - `ratio_c = delivered_t / (ha_harvested × expected_yield)`.
  - Robust z-score versus peers: `z = (ratio_c − median_peers) / (1.4826 × MAD_peers)`.
  - Flag if `z < −2` and `ratio_c < 0.9 × median_peers`.
  - Estimated recoverable loss per day = `(median_peers − ratio_c) × planned_ha_next_days × yield`.
  - Suspected causes (static checklist from ITGC): drum speed, clogged grates, cutter bar / reel.
- **Technician routing:** prize-collecting VRP / team orienteering (OR-Tools routing with disjunction penalties = prize = recoverable tonnes), with technician working hours.
- **Output:** loss alerts + technician tours.

### Module 6: Re-planner (operation: *control loop*)

- **Events:** `combine_breakdown`, `combine_repaired`, `storm_forecast`, `centre_closed`, `new_request`, `truck_unavailable`.
- **Behaviour:** freeze what is already done or in progress, re-solve the remaining horizon, warm-start from the current plan, time limit ≤ 10 s, produce a new plan version + a diff (what changed).

### Supporting components

**Scenario generator (synthetic but realistic data):**
- Demo wilaya: Sétif (major cereal wilaya). Stretch: add a southern wilaya (e.g. Adrar) for the south→north migration.
- About 200 fields:
  - areas lognormal, mostly small farms + a few large ones
  - crop mix durum / soft wheat / barley
  - sowing dates Nov–Jan
  - positions sampled inside cropland (optional ESA WorldCover cropland mask; otherwise random inside commune polygons)
- About 30 combines (mix of OAIC, AgroDrive, cooperative, private), about 40 trucks, 5 centres. Scale proportions from the national counts (1,300+ combines, 1,200+ trucks, 307 centres).
- Default parameters (all configurable, labelled as assumptions):
  - combine 10–20 ha/day
  - grain tank 4–6 t
  - truck 10–30 t
  - unload 10–15 min
  - 2 bays per centre
  - breakdown probability 3% per combine-day, repair 6–48 h
- Weather: real Open-Meteo history for a past season (e.g. June 2026), or a scripted storm for the demo.

**Simulator (SimPy, discrete-event):**
- Fields ripen; combines travel, harvest and fill tanks; trucks travel (OSRM times ±15% noise), queue and unload; breakdowns and rain happen; delayed fields lose grain at `r_crop` per day.
- **Policies compared on the same scenario and random seed:**
  - `baseline` = today's practice:
    - requests served first-come-first-served by submission time, nearest available combine
    - trucks answer combine calls FIFO from the nearest idle truck
    - nearest centre, FIFO queue
  - `optimized` = modules 1–4 (+5 optional).
- Exports a timeline (frames) for replay in the admin UI.

**KPIs (computed for plans and simulations):**
- `expected_loss_t`, `expected_loss_usd` (× $300/t default, configurable 270–330)
- `avg_days_late`, `p95_days_late`
- `combine_idle_hours` (waiting for trucks), `truck_queue_hours`, `truck_km`
- `max_wait_small_farm_days` (fairness)
- `fields_scheduled`, `fields_unscheduled`
- `loss_hunter_recovered_t` (simulation)

---

## 6. Data model (owned by Workstream B; shown so A understands the objects)

PostgreSQL + PostGIS tables (simplified):

- `users(id, name, phone, email, password_hash, role, wilaya_code, lang)`
- `wilayas(code, name_ar, name_fr, geom)`, `communes(id, wilaya_code, name, geom)`
- `fields(id, owner_id, name, wilaya_code, commune, geom POLYGON, centroid POINT, area_ha, crop, variety, sowing_date, irrigated)`
- `harvest_requests(id, field_id, farmer_id, submitted_at, status, notes)`
- `predictions(request_id, ready_from, ready_to, harvestable_days JSONB, expected_tonnes, loss_rate_per_day, confidence, computed_at)`
- `combines(id, label, owner_type, owner_name, home_wilaya_code, position POINT, capacity_ha_per_day, grain_tank_t, status, operator_user_id)`
- `trucks(id, plate, owner_type, capacity_t, position POINT, status, driver_user_id)`
- `centres(id, name, wilaya_code, position POINT, bays, unload_minutes, open_time, close_time, storage_capacity_t)`
- `technicians(id, user_id, base POINT, work_start, work_end)`
- `plans(id, created_at, created_by, mode, horizon_from, horizon_to, scope JSONB, status, solver JSONB, kpis JSONB, published, parent_plan_id)`
- `combine_assignments(plan_id, combine_id, seq, field_id, date, start_ts, end_ts, travel_in_minutes, ha, expected_tonnes)`
- `truck_stops(plan_id, truck_id, seq, type, combine_id, field_id, centre_id, eta, load_t, slot_id)`
- `centre_slots(plan_id, id, centre_id, bay, start_ts, end_ts, truck_id)`
- `events(id, type, at, payload JSONB, created_by, replan_id)`
- `deliveries(id, truck_id, combine_id, field_id, centre_id, tonnes, at)`
- `loss_alerts(id, combine_id, date, ratio_vs_peers, z_score, est_loss_t_per_day, suspected_causes JSONB, status)`
- `technician_tours(id, technician_id, date, stops JSONB)`
- `scenarios(id, name, params JSONB)`, `simulations(id, scenario_id, policy, seed, status, kpis JSONB, timeline_path)`
- `settings(key, value JSONB)` (loss rates, GDD thresholds, weights α/β, price per tonne)

---

## 7. API CONTRACT (shared, the merge point between A and B)

**Conventions:**
- Base URL `/api`. JSON in `snake_case`. IDs are strings with prefixes (`fld_`, `req_`, `cmb_`, `trk_`, `ctr_`, `pln_`, `evt_`, `usr_`, `sim_`).
- Datetimes are ISO 8601 with offset (`Africa/Algiers`, +01:00); dates are `YYYY-MM-DD`.
- Geometry is GeoJSON, coordinates `[lon, lat]`.
- Auth: `Authorization: Bearer <JWT>`. Role checks are done server-side.
- Lists: `?page=1&page_size=50` → `{ "items": [...], "total": 123 }`.
- Errors: `{ "error": { "code": "VALIDATION_ERROR", "message": "...", "details": {} } }` with proper HTTP status.
- Enums:
  - `crop`: `durum_wheat | soft_wheat | barley | oats`
  - `request.status`: `submitted | predicted | scheduled | in_progress | harvested | delivered | cancelled`
  - `combine.status`: `available | travelling | harvesting | idle_waiting_truck | broken`
  - `truck.status`: `idle | to_pickup | loading | to_centre | queueing | unloading`
  - `plan.status`: `queued | running | done | failed`; `plan.mode`: `optimized | baseline`
  - `event.type`: `combine_breakdown | combine_repaired | storm_forecast | centre_closed | new_request | truck_unavailable`

### 7.1 Auth & profile
| Method | Path | Body / Query | Response |
|---|---|---|---|
| POST | `/api/auth/register` | `{name, phone, password, wilaya_code, lang}` (role = farmer) | `{token, user}` |
| POST | `/api/auth/login` | `{phone, password}` | `{token, user}` |
| GET | `/api/me` | | `user` |
| PATCH | `/api/me` | `{name?, lang?}` | `user` |

`user` = `{ "id":"usr_0003", "name":"Ahmed B.", "phone":"+2135...", "role":"farmer", "wilaya_code":19, "lang":"ar" }`

### 7.2 Farmer (normal user)
| Method | Path | Notes |
|---|---|---|
| GET/POST | `/api/fields` | list my fields / create |
| GET/PATCH/DELETE | `/api/fields/{id}` | |
| GET | `/api/fields/{id}/forecast` | prediction + 7-day weather summary |
| POST | `/api/requests` | `{field_id, notes?}` → request |
| GET | `/api/requests` | my requests (admin: all, with filters) |
| GET | `/api/requests/{id}` | full request with prediction, assignment, timeline |
| POST | `/api/requests/{id}/cancel` | |
| GET | `/api/notifications` | `[{id, at, type, title, body, read}]` |
| POST | `/api/notifications/{id}/read` | |

**Field example**
```json
{
  "id": "fld_0012",
  "owner_id": "usr_0003",
  "name": "Parcelle Ain Arnat 3",
  "wilaya_code": 19,
  "commune": "Ain Arnat",
  "geometry": {"type": "Polygon", "coordinates": [[[5.300,36.180],[5.312,36.180],[5.312,36.189],[5.300,36.189],[5.300,36.180]]]},
  "centroid": {"type": "Point", "coordinates": [5.306, 36.1845]},
  "area_ha": 12.5,
  "crop": "durum_wheat",
  "variety": "Vitron",
  "sowing_date": "2025-12-05",
  "irrigated": false
}
```

**Request example (GET /api/requests/{id})**
```json
{
  "id": "req_0451",
  "field_id": "fld_0012",
  "farmer_id": "usr_0003",
  "submitted_at": "2026-06-02T09:14:00+01:00",
  "status": "scheduled",
  "prediction": {
    "ready_from": "2026-06-10",
    "ready_to": "2026-06-18",
    "harvestable_days": ["2026-06-10","2026-06-11","2026-06-13"],
    "expected_tonnes": 31.2,
    "loss_rate_per_day": 0.003,
    "confidence": 0.7
  },
  "assignment": {
    "plan_id": "pln_0007",
    "combine_id": "cmb_014",
    "combine_label": "Sampo #14",
    "date": "2026-06-11",
    "start": "2026-06-11T08:00:00+01:00",
    "end": "2026-06-11T14:30:00+01:00",
    "centre_id": "ctr_02",
    "centre_name": "Centre de proximité El Eulma"
  },
  "delivery": null,
  "timeline": [
    {"status": "submitted", "at": "2026-06-02T09:14:00+01:00"},
    {"status": "predicted", "at": "2026-06-02T09:15:10+01:00"},
    {"status": "scheduled", "at": "2026-06-09T21:00:00+01:00"}
  ]
}
```

### 7.3 Driver mode (combine_operator, truck_driver, technician)
| Method | Path | Notes |
|---|---|---|
| GET | `/api/my/jobs?date=YYYY-MM-DD` | ordered stops for my machine/tour |
| POST | `/api/my/jobs/{stop_id}/status` | `{status: "started"|"done"|"issue", note?, tonnes?}` |
| POST | `/api/my/breakdown` | `{expected_repair_hours?, note?}` → creates event + replan |
| POST | `/api/my/position` | `{lon, lat}` (optional live tracking) |

**Jobs example (truck driver)**
```json
{
  "date": "2026-06-11",
  "vehicle": {"type": "truck", "id": "trk_031", "capacity_t": 25},
  "stops": [
    {"stop_id": "stp_9001", "seq": 1, "type": "pickup", "combine_id": "cmb_014", "field_id": "fld_0012",
     "location": {"type":"Point","coordinates":[5.306,36.1845]}, "eta": "2026-06-11T09:10:00+01:00", "load_t": 5.0, "status": "pending"},
    {"stop_id": "stp_9002", "seq": 2, "type": "unload", "centre_id": "ctr_02", "slot_id": "slt_331",
     "location": {"type":"Point","coordinates":[5.41,36.15]}, "eta": "2026-06-11T10:05:00+01:00", "status": "pending"}
  ]
}
```

### 7.4 Admin: fleet & reference data
| Method | Path |
|---|---|
| GET/POST, GET/PATCH/DELETE `{id}` | `/api/admin/combines`, `/api/admin/trucks`, `/api/admin/centres`, `/api/admin/technicians`, `/api/admin/users` |
| GET | `/api/admin/requests?wilaya_code=&status=&crop=&date_from=&date_to=` |
| POST | `/api/admin/import/requests` (CSV upload, mock of a hassad.dz export) |
| GET/PUT | `/api/admin/settings` (loss rates, GDD thresholds, α, β, price per tonne) |

**Combine example**
```json
{"id":"cmb_014","label":"Sampo #14","owner_type":"agrodrive","owner_name":"AgroDrive","home_wilaya_code":19,
 "position":{"type":"Point","coordinates":[5.31,36.19]},"capacity_ha_per_day":14,"grain_tank_t":5.0,
 "status":"harvesting","operator_user_id":"usr_0101"}
```
**Truck example**
```json
{"id":"trk_031","plate":"12345-119-19","owner_type":"oaic","capacity_t":25,
 "position":{"type":"Point","coordinates":[5.35,36.17]},"status":"to_pickup","driver_user_id":"usr_0201"}
```
**Centre example**
```json
{"id":"ctr_02","name":"Centre de proximité El Eulma","wilaya_code":19,"position":{"type":"Point","coordinates":[5.41,36.15]},
 "bays":2,"unload_minutes":12,"open_time":"07:00","close_time":"20:00","storage_capacity_t":20000,"current_queue":3}
```

### 7.5 Admin: planning
| Method | Path | Body / Response |
|---|---|---|
| POST | `/api/admin/plans` | `{date_from, date_to, wilaya_codes:[19], mode:"optimized"|"baseline", time_limit_s?:60}` → `{plan_id, status:"queued"}` |
| GET | `/api/admin/plans` | list of plan versions |
| GET | `/api/admin/plans/{id}` | plan header + status + KPIs |
| GET | `/api/admin/plans/{id}/combine-schedule` | Gantt data |
| GET | `/api/admin/plans/{id}/truck-routes` | routes + geometries |
| GET | `/api/admin/plans/{id}/centre-slots` | slot board |
| GET | `/api/admin/plans/{id}/diff?against={other_id}` | what changed |
| POST | `/api/admin/plans/{id}/publish` | makes it visible to farmers/drivers, triggers notifications |
| POST | `/api/admin/plans/{id}/override` | `{moves:[{field_id, combine_id, date}]}` → re-solve with fixed moves → new plan |

**Plan example**
```json
{
  "id": "pln_0007", "created_at": "2026-06-09T20:58:00+01:00", "mode": "optimized",
  "horizon": {"from": "2026-06-10", "to": "2026-06-16"}, "scope": {"wilaya_codes": [19]},
  "status": "done", "solver": {"name": "cp-sat", "time_s": 41.2, "gap": 0.03},
  "published": false, "parent_plan_id": null,
  "kpis": {"expected_loss_t": 812.4, "expected_loss_usd": 243720, "avg_days_late": 1.8, "p95_days_late": 4,
           "combine_idle_hours": 37.5, "truck_queue_hours": 22.0, "truck_km": 18240,
           "max_wait_small_farm_days": 5, "fields_scheduled": 198, "fields_unscheduled": 2}
}
```
**Combine schedule example**
```json
{"plan_id":"pln_0007","combines":[
  {"combine_id":"cmb_014","label":"Sampo #14","items":[
    {"field_id":"fld_0012","date":"2026-06-11","start":"2026-06-11T08:00:00+01:00","end":"2026-06-11T14:30:00+01:00",
     "travel_in_minutes":25,"ha":12.5,"expected_tonnes":31.2,"days_late":1}
  ]}
]}
```
**Truck routes example**
```json
{"plan_id":"pln_0007","date":"2026-06-11","routes":[
  {"truck_id":"trk_031","stops":[ /* same stop objects as 7.3 */ ],
   "geometry":{"type":"LineString","coordinates":[[5.35,36.17],[5.306,36.1845],[5.41,36.15]]}}
]}
```
**Centre slots example**
```json
{"plan_id":"pln_0007","centres":[{"centre_id":"ctr_02","slots":[
  {"slot_id":"slt_331","bay":1,"start":"2026-06-11T10:00:00+01:00","end":"2026-06-11T10:15:00+01:00","truck_id":"trk_031"}
]}]}
```

### 7.6 Admin: events, live map, loss hunter
| Method | Path | Notes |
|---|---|---|
| POST | `/api/admin/events` | `{type, payload}` → `{event_id, replan_id}` |
| GET | `/api/admin/events` | list |
| GET | `/api/admin/live` | GeoJSON FeatureCollection of combines, trucks, centres (with `status`, `queue`) |
| WS | `/ws/live` | optional push of the same features; the frontend can fall back to polling `/api/admin/live` every 10 s |
| GET | `/api/admin/loss-alerts?date=` | list of alerts |
| PATCH | `/api/admin/loss-alerts/{id}` | `{status:"open"|"assigned"|"fixed"|"dismissed", finding?}` |
| GET | `/api/admin/technician-tours?date=` | tours |

**Event example**
```json
{"type":"storm_forecast","payload":{"wilaya_codes":[19],"date":"2026-06-13","severity":"high"}}
```
**Loss alert example**
```json
{"id":"lal_0042","combine_id":"cmb_022","date":"2026-06-11","ratio_vs_peers":0.82,"z_score":-2.6,
 "est_loss_t_per_day":3.1,"suspected_causes":["drum_speed","grates_clogged","cutter_bar_reel"],"status":"open"}
```

### 7.7 Admin: simulation & benchmark
| Method | Path | Notes |
|---|---|---|
| GET | `/api/admin/scenarios` | `[{id, name, params}]` |
| POST | `/api/admin/simulations` | `{scenario_id, policy:"baseline"|"optimized", seed, days}` → `{sim_id, status}` |
| GET | `/api/admin/simulations/{id}` | `{status, kpis}` |
| GET | `/api/admin/simulations/{id}/timeline` | `{frames:[{t, combines:[{id, coords, status}], trucks:[...], centres:[{id, queue}], fields:[{id, status}]}]}` (e.g. one frame per 10 simulated minutes) |
| GET | `/api/admin/compare?sim_a=&sim_b=` | side-by-side KPIs + deltas |

---

## 8. WORKSTREAM A: Website (admin + normal user)

### 8.1 Goal
A polished web app that **shows the engine's decisions and impact**. It must not look like a plain form platform: the map, Gantt, before/after KPIs and replay are the stars.

### 8.2 Stack (suggested)
- React 18 + TypeScript + Vite, React Router, TanStack Query.
- Tailwind CSS + shadcn/ui components.
- Map: MapLibre GL JS (OSM raster or vector tiles) or react-leaflet.
- Gantt/timeline: vis-timeline or frappe-gantt. Charts: Recharts.
- i18n: i18next with `ar` (RTL), `fr`, `en`; direction switching (`dir="rtl"`).
- Auth: JWT from `/api/auth/login`, stored in memory + refresh on reload (or localStorage for the hackathon).
- **Mocks:** MSW (Mock Service Worker) serving the exact JSON shapes of Section 7, so A can work before B's API is live. Keep fixtures in `contract/fixtures/`.
- `VITE_API_BASE_URL` env var to switch from mocks to the real API at merge time.

### 8.3 Normal-user side (mobile-first, light, works on slow networks)
**Farmer:**
1. Login / register (phone + password), language picker.
2. **My fields:** list + map; add field by dropping a pin or drawing a polygon (area auto-computed, editable), crop, variety, sowing date, irrigated.
3. **Request harvest:** pick a field → confirm → show predicted ready window + expected tonnes.
4. **Request tracker:** status timeline (submitted → predicted → scheduled → in progress → harvested → delivered); assigned combine, date/time, centre; delivered tonnes.
5. Notifications list (plan published, schedule changed after storm or breakdown, delivery recorded).

**Driver mode** (same app, role-based):
- Combine operator / truck driver / technician: **today's jobs** as an ordered list with ETA.
- Each stop has an "Open in maps" link (OSM / Google Maps URL), buttons **Start / Done / Issue**, and a tonnes input at unload.
- A big **"Breakdown"** button.

### 8.4 Admin side (desktop)
1. **Dashboard:** KPI cards (expected loss in t and $, avg days late, combine idle hours, truck queue hours, fairness), alerts feed, small charts.
2. **Live map:** layers for fields (coloured by readiness/status), combines, trucks, centres (queue badge); click for a detail drawer; polling or WebSocket.
3. **Requests:** table with filters (wilaya, status, crop, dates), CSV import (mock of a hassad.dz export).
4. **Fleet & centres:** CRUD tables for combines, trucks, technicians, centres.
5. **Planning:**
   - "Run plan" form (dates, wilayas, mode) and a progress indicator.
   - Results tabs: **Gantt per combine**, **truck routes on map**, **centre slot board**, KPIs.
   - **Publish** button.
   - Stretch: drag a field to another combine on the Gantt → calls `/override`.
6. **Events:** declare breakdown / storm / centre closure → shows the re-plan and a **diff view** (fields moved, KPIs before/after).
7. **Loss hunter:** flagged combines table (ratio, z-score, estimated t/day), technician tours on the map, status updates.
8. **Simulation & benchmark (the demo page):** pick scenario + seed → run `baseline` and `optimized` → side-by-side KPI comparison (bar charts) + a **replay** (time slider animating combines, trucks, queues).
9. **Settings:** parameters (loss rates, GDD thresholds, α, β, price per tonne).

### 8.5 Definition of done (A)
- All pages work against MSW mocks with contract-exact fixtures.
- Role-based routing (farmer / driver roles / admin).
- RTL Arabic layout correct; FR/EN switch.
- Responsive: farmer and driver pages usable on a phone; admin on a laptop.
- Switching `VITE_API_BASE_URL` to the real API works without code changes.

---

## 9. WORKSTREAM B: Engine + API + DevOps

### 9.1 Stack
- Python 3.11+.
- Engine: Google OR-Tools (CP-SAT + routing), HiGHS (via `highspy`) if LP is needed, NumPy/pandas, GeoPandas/Shapely, SimPy.
- API: FastAPI + Pydantic v2, SQLAlchemy 2 + GeoAlchemy2, Alembic migrations, JWT (python-jose) + passlib.
- Jobs: Redis + RQ worker (plans and simulations run async; the API returns `queued` then status).
- DB: PostgreSQL 16 + PostGIS 3.4.
- Routing: **OSRM** (Docker `osrm/osrm-backend`) on the Geofabrik `algeria-latest.osm.pbf`:
  - `osrm-extract -p /opt/car.lua`
  - `osrm-partition`
  - `osrm-customize`
  - `osrm-routed --algorithm mld`
  - Use the `/table` service for travel-time matrices and `/route` for geometries.
- Weather: **Open-Meteo**: forecast API (daily `temperature_2m_max`, `temperature_2m_min`, `precipitation_sum`) and archive API for GDD since sowing. Cache responses in the DB.

### 9.2 Repo layout (monorepo)
```
/contract/            openapi.yaml + fixtures/*.json   (shared, frozen after agreement)
/web/                 Workstream A
/api/                 FastAPI app (routers mirror Section 7)
/engine/              python package: readiness/ allocator/ dispatcher/ slots/ loss_hunter/ replanner/ kpis/
/sim/                 scenario generator + SimPy simulator + baseline policies
/infra/               docker-compose.yml, osrm/, nginx/, .env.example, Makefile
/data/                scenarios (seeded), cached weather
/docs/                pitch numbers, sources, architecture diagram
```

### 9.3 DevOps
- `docker-compose` services:
  - `db` (postgis, 5432)
  - `redis` (6379)
  - `osrm` (5000)
  - `api` (8000)
  - `worker` (RQ)
  - `web` (nginx serving the built frontend, 80; proxies `/api` and `/ws` to `api`)
- `make seed SCENARIO=setif_2026_demo` generates and loads the demo data (users for every role with known demo passwords, fields, fleet, centres, requests).
- CI (GitHub Actions): ruff + pytest (engine & API), eslint + vitest + build (web), docker build.
- Performance targets: daily plan ≤ 60 s at demo scale; re-plan ≤ 10 s; API p95 < 300 ms for reads.
- Tests:
  - unit tests on tiny instances with known optimum
  - feasibility checks: no combine in two places at once, capacities respected, no harvest before `ready_from`, no work on rain days
  - simulation reproducible with a fixed seed

### 9.4 Definition of done (B)
- `docker compose up` + `make seed` gives a working API matching Section 7 (OpenAPI served at `/docs`).
- Plans run end-to-end: readiness → allocation → truck dispatch (→ slots) with KPIs.
- Events trigger a re-plan and a diff.
- Simulation runs `baseline` and `optimized` on the same seed and returns KPIs + timeline frames.
- Loss hunter produces alerts and technician tours on the demo scenario (inject 2–3 "mis-set" combines in the scenario).
- **Early deliverable for A:** export real engine outputs as JSON fixtures into `contract/fixtures/` as soon as possible so A's mocks match reality.

---

## 10. Merge plan & milestones

1. **M0, contract freeze:** both agree on Section 7 → write `contract/openapi.yaml` + fixtures.
2. **M1, skeletons:** A has routing, layout, i18n, MSW; B has docker-compose, DB schema, auth, seed, OSRM running.
3. **M2, core:** A builds the farmer pages + admin dashboard/map/Gantt on mocks. B builds the scenario generator, readiness and allocator (CLI first, then the `/plans` endpoints).
4. **M3, first merge:** A points to the real API; fix contract mismatches (log them in the change section).
5. **M4, depth:** B adds the truck dispatcher, simulation + compare, events/re-plan. A adds the simulation page + replay, events + diff, driver mode.
6. **M5, stretch:** centre slots board, loss hunter + technician tours, multi-wilaya migration (Adrar → Sétif), override drag-and-drop.
7. **M6, demo polish:** seeded demo accounts, scripted storm + breakdown, final numbers.

---

## 11. Demo script (about 3 minutes)

1. **Problem (30 s):**
   - record harvest of 5 Mt, unprecedented combine shortage
   - up to 20% field losses vs a 1–2% norm
   - grain dumped on tarps, 48-hour queues
   - each 1% of losses = 5 import ships
2. **Farmer (20 s):** on a phone, register a field and request harvest → the predicted ready window appears.
3. **Dispatcher (40 s):** run tomorrow's plan → Gantt of combines, truck routes on the map, centre slots, KPIs → publish → the farmer gets a notification.
4. **Event (30 s):** a storm is forecast for day 3 + a combine breaks down → re-plan in seconds → diff view (fields pulled earlier before the storm).
5. **Proof (40 s):** simulation page → baseline vs optimized on the same week: tonnes saved, idle hours, queue hours, fairness → replay animation.
6. **Loss hunter (20 s):** 3 combines flagged → technician tour → estimated tonnes recovered.
7. **Close (20 s):**
   - "$20–80M/year of grain kept in Algeria"
   - "hassad.dz collects requests; we decide"
   - the same engine extends to milk collection and seed distribution

---

## 12. Assumptions, limits, open questions

- All operational data in the demo is **synthetic**; road times and weather are **real** (OSRM, Open-Meteo).
- GDD thresholds, yields, combine/truck capacities and breakdown rates are **placeholders** to calibrate with ITGC / OAIC data.
- Delay loss rates come from Australian trials; Saharan heat may differ, so show ranges.
- There is no public hassad.dz API; integration is mocked with CSV import.
- Not in scope: payments, real SMS (log notifications or use a sandbox), real GPS hardware.
- Open questions for organizers/OAIC: do internal OAIC planning tools exist? Can we get anonymised 2026 intake data per centre/day?

---

## 13. Backup ideas with the same "predict → decide → route" shape
- **Raw milk collection:** less than half of Algeria's raw milk reaches dairies, mainly because farms are remote or hard to reach (Algérie360 [S22]). Forecast volumes → place collection centres → route cooled trucks.
- **Seeds & fertilizer before the rains:** late certified-seed deliveries left farmers waiting at their cooperative in Frenda, Tiaret (TSA [S23]). Forecast sowing windows → allocate stock → route deliveries.

---

## 14. Sources
- [S1] TSA: FAO, 2026 harvest 5 Mt. https://www.tsa-algerie.com/algerie-une-recolte-cerealiere-au-plus-haut-depuis-2019-selon-la-fao/
- [S2] TSA: unprecedented combine shortage, wilaya committees. https://www.tsa-algerie.com/algerie-recolte-abondante-de-cereales-manque-inedit-de-moissonneuse/
- [S3] Ennahar: hassad.dz and 1,300+ combines. https://www.ennaharonline.com/fr/le-gouvernement-prend-des-mesures-pour-faciliter-la-campagne-de-moisson-battage/
- [S4] Radio Algérie: harvest measures, hassad.dz. https://news.radioalgerie.dz/fr/node/89256
- [S5] TSA: record 5 Mt expected, northward redistribution, idle bag combines, losses risk. https://www.tsa-algerie.com/cereales-lalgerie-sattend-a-une-recolte-record-de-5-millions-de-tonnes/
- [S6] Radio Algérie: 332 combines and 765 trucks in the south (27 Apr 2026). https://news.radioalgerie.dz/fr/node/84800
- [S7] TSA: 1,100 combines, 1,200 trucks, 307 centres, tarps, ~100 km. https://www.tsa-algerie.com/recolte-des-cereales-lalgerie-deploie-1-100-moissonneuses-batteuses/
- [S8] TSA: 48-hour unloading queues. https://www.tsa-algerie.com/lalgerie-deploie-un-plan-special-pour-la-collecte-de-lorge/
- [S9] TSA: OAIC digital intake from new centres. https://www.tsa-algerie.com/cereales-pourquoi-lalgerie-continue-dimporter-du-ble-malgre-une-recolte-exceptionnelle/
- [S10] TSA: losses up to 20%, ITGC breakdown, M'sila. https://www.tsa-algerie.com/moissons-des-bateaux-de-ble-perdus-dans-les-champs-algeriens/
- [S11] DPIRD Western Australia: time of harvesting barley and wheat. https://library.dpird.wa.gov.au/tech_bull/79
- [S12] TSA: durum purchase at $327/t. https://www.tsa-algerie.com/lalgerie-achete-une-nouvelle-quantite-de-ble-dur/
- [S13] TSA: 670,000 t soft wheat at $268–270/t. https://www.tsa-algerie.com/?p=293668
- [S14] TSA: 500,000 t soft wheat at $319–321/t. https://www.tsa-algerie.com/?p=301293
- [S15] FAO GIEWS country brief, Algeria. https://www.fao.org/giews/countrybrief/country.jsp?code=DZ
- [S16] TSA: producer prices 6,000 / 5,000 / 3,400 DA per quintal. https://www.tsa-algerie.com/relevement-du-prix-des-cereales-decision-salutaire-mais-insuffisante/
- [S17] US Patent 12,141,880: Systems and methods for combine routing. https://patents.google.com/patent/US12141880
- [S18] Plessen, multi-field harvest planning with shared machinery. https://arxiv.org/abs/1703.08999v3
- [S19] John Deere Machine Sync. https://www.oemoffhighway.com/electronics/smart-systems/automated-systems/news/10449207/john-deere-ag-and-turf-division-john-deere-introduces-new-machine-sync-technology-to-optimize-harvesting-in-the-field
- [S20] AllAfrica / APS: national agricultural information system. https://fr.allafrica.com/stories/202606300615.html
- [S21] Univ. Guelma: AGRICO.DZ master's project. https://dspace.univ-guelma.dz/jspui/handle/123456789/18284
- [S22] Algérie360: more than half of raw milk not collected. https://www.algerie360.com/elle-est-estimee-a-800-millions-de-litresan-la-moitie-de-la-production-laitiere-nest-pas-collectee/
- [S23] TSA: Tiaret farmers lacking certified seed. https://www.tsa-algerie.com/cereales-a-tiaret-des-agriculteurs-se-plaignent-du-manque-de-semences/

---

## 15. Contract change requests (append here, don't edit Section 7 directly)
| Date | Requested by (A/B) | Endpoint | Change | Reason | Agreed? |
|---|---|---|---|---|---|
| | | | | | |
