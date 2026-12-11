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
| `infra/` | Person B | Docker Compose, OSRM, nginx |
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

## Build order (Person B)
1. Setup  <- done when `setup.ps1` passes
2. Scenario generator (`sim/scenario.py`)
3. Readiness model (`engine/readiness.py`)
4. Combine allocator + FCFS baseline + KPIs (`engine/allocator.py`, `sim/baseline.py`, `engine/kpis.py`)
5. FastAPI backend (`api/`)
6. Export `contract/openapi.yaml` + fixtures for Person A
7. Docker Compose (`infra/`)
8. Truck dispatcher, simulation, loss hunter
