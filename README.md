# HassadOpt

Decision engine for Algeria's cereal harvest: predicts when each field is ready,
assigns combines, routes trucks, plans collection-centre slots, and flags combines
that are probably losing grain. Full spec: `HassadOpt_project_context.md`.

## Who owns what
| Folder | Owner | Content |
|---|---|---|
| `web/` | Person A | Website (admin + normal user) |
| `engine/` | Person B | Readiness, allocator, dispatcher, slots, loss hunter, re-planner, KPIs |
| `sim/` | Person B | Scenario generator, simulator, baseline policy |
| `api/` | Person B | FastAPI backend implementing the contract |
| `Dockerfile`, `docker-compose.yml` | Person B | Backend in Docker (API + PostgreSQL) |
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
Phase 1 - core system + first merge
1. Setup  <- done
2. Readiness guesser + demo data (`engine/readiness.py`, `sim/scenario.py`)  <- done
3. Combine allocator + FCFS baseline + KPIs (`engine/allocator.py`, `engine/baseline.py`, `engine/planning.py`)  <- done
4. API backend (`api/`)  <- done
5. Contract for the website (`contract/openapi.yaml`, `contract/fixtures/`)  <- done
6. Docker setup (`Dockerfile`, `docker-compose.yml`)  <- done
7. First merge with the website: see `docs/MERGE.md`  <- ready, needs Person A

Phase 2 - depth + demo
8. Truck dispatcher + centre slots, 9. season simulator, 10. re-planner, 11. loss hunter,
12. readiness v2 (satellite), 13. demo polish

## Run the API
Without Docker (SQLite file `data/hassadopt.db`):
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt     # once (new packages)
.\.venv\Scripts\python.exe -m api.seed                            # load the demo data (wipes the database)
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload       # http://localhost:8000/docs
```
With Docker (PostgreSQL):
```powershell
copy .env.example .env        # once, then put a long random HASSAD_JWT_SECRET in .env
docker compose up --build     # http://localhost:8000/docs
```
Demo logins (password `demo1234`): dispatcher `+213000000001`, farmer `+213000000002`.
Refresh the contract for the website: `python -m api.export_contract` (about 2 min).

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
