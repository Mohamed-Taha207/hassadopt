# Sanabil

Decision engine for Algeria's cereal harvest: predicts when each field is ready,
assigns combines, routes trucks, plans collection-centre slots, and flags combines
that are probably losing grain. Full spec: `HassadOpt_project_context.md`.

## Who owns what
| Folder | Owner | Content |
|---|---|---|
| `web/` | Person A | Website (admin + normal user) |
| `engine/` | Person B | Readiness, allocator, dispatcher, slots, re-planner, simulator, KPIs |
| `sim/` | Person B | Scenario generator, simulator, baseline policy |
| `api/` | Person B | FastAPI backend implementing the contract |
| `Dockerfile`, `docker-compose.yml`, `start-docker.bat` | Person B | Everything in Docker (PostgreSQL + backend + web app) |
| `tests/` | Person B | pytest |
| `contract/` | **Shared** | `openapi.yaml`, `fixtures/*.json`, `CHANGES.md` |
| `data/` | Person B | Generated demo scenarios |

## First-time setup (Windows)
From this folder, in PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```
It checks Git/Python, creates `.venv`, installs `requirements.txt`, tests OR-Tools,
makes the first commit and (optionally) creates the private GitHub repo.

## Daily workflow
```powershell
.\.venv\Scripts\Activate.ps1          # or select .venv as interpreter in VS Code
git checkout main; git pull
git checkout -b b/<feature>           # Person B branches: b/...   Person A: a/...
# ... work, then
git add -A; git commit -m "feat: ..."; git push -u origin b/<feature>
# open a Pull Request on GitHub into main
```

## Merge rules
- The API contract (Section 7 of the spec) is the only link between `web/` and the backend.
- Contract changes: add a row in `contract/CHANGES.md`, agree, then update both sides.
- Person B exports real engine outputs to `contract/fixtures/` so Person A's mock data matches reality.
- Merge day: the website is added to Docker Compose; nginx proxies `/api` to the FastAPI server.

## Roadmap
1. Setup  <- done
2. Readiness guesser + demo data (`engine/readiness.py`, `sim/scenario.py`)  <- done
3. Combine allocator: promise, then grain, then km (`engine/allocator.py`)  <- done
4-6. API, contract for the website, Docker  <- done
7. Plain web front end (`web/`)  <- done
8. Collection-centre slots: each truckload gets a centre and an unloading time (`engine/slots.py`)  <- done
8b. Real queue: farmers claim their date; much earlier than the guess -> proof (GPS video/photo, report, visit)  <- done
    + farmer notifications (first slot, changed, urgent, removed) + contacts page  <- done
9. Season simulator against a hidden truth (`engine/simulator.py`)  <- done
10. Re-planner: events re-plan the published plan, few changes, "what changed", overrides  <- done
11. Front end identity (Sanabil, wheat menu, AR/FR/EN)  <- done
12. Demo polish  <- next

Dropped as out of scope: readiness v2 (satellite), loss hunter (mis-set combines + technician tours; kept as future work).

## Run everything
**With Docker (recommended, nothing else to install):** start Docker Desktop, then in this folder
```powershell
docker compose up --build        # or double-click start-docker.bat
```
It starts PostgreSQL and the backend, loads the demo data the first time and serves the web app.
Open **http://localhost:8000** (web app) or http://localhost:8000/docs (API). Ctrl+C stops it.
- `docker compose up -d --build` runs it in the background, `docker compose down` stops it.
- `docker compose down -v` also deletes the database: the next start reloads the demo data.
- No configuration needed: a login secret is created once and kept. Optional settings: copy `.env.example` to `.env`.

**Without Docker (SQLite file `data/hassadopt.db`):**
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt     # once (new packages)
.\.venv\Scripts\python.exe -m api.start                           # loads the demo data if needed, serves on :8000
```
`python -m api.seed` reloads the demo data at any time (wipes the database).

Demo logins (password `demo1234`): dispatcher `+213000000001`, farmer `+213000000002`, combine operator `+213000000152`.
Refresh the contract for the website: `python -m api.export_contract` (about 2 min).

What each plan contains: the combine timetable, each field's combine and day, the collection centre and unloading
time of every truckload (enough trucks assumed), and a scorecard (promise, grain lost, km, centre queue hours).
A season plan takes 2-3 minutes (6 s per 7-day window; `solver_seconds_per_window` in Settings). Below ~5 s per
window the plans get clearly worse, so keep it on slow machines. Events (storm, breakdown, repair) start a re-plan
of the published plan automatically: it keeps tomorrow's jobs, changes as few slots as possible, and the
dispatcher reviews "What changed" before publishing (farmers then get "changed" / "urgent" notifications).

## Run the engine alone
```powershell
.\.venv\Scripts\python.exe -m engine.calibrate            # 1x, needs internet: real Setif weather -> targets + climate normals
.\.venv\Scripts\python.exe -m sim.scenario --seed 42       # demo data (5 crops, weather following real Setif normals)
.\.venv\Scripts\python.exe -m engine.readiness             # list: farmers + expected ripe day -> data/predictions/*.csv
.\.venv\Scripts\python.exe -m engine.readiness --as-of 2026-05-15   # a guess made on 15 May
.\.venv\Scripts\python.exe -m engine.plan                  # combine plan: FCFS vs optimizer -> data/plans/*.json
.\.venv\Scripts\python.exe -m pytest -q                    # unit tests
```
Combine plan, goals in strict priority order (each one locked before the next):
1. keep the promise: small farms (<= 10 ha) harvested within 5 days of ripe, others within 10
   (fields registered after 31 March have no promise), 2. lose the least grain, 3. drive the fewest km.

Inputs per field (given once): location, crop (durum, soft wheat, barley, triticale, oats), sowing date,
area, irrigated. Everything else is automatic (weather). Output per field: ripe window, ripe day,
harvestable days, expected yield and tonnes, confidence, and the drivers (rain, heat days, drought days).
