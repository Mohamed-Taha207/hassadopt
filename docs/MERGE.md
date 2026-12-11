# First merge: website (Person A) + backend (Person B)

The backend is ready for the website. This page is everything Person A needs.

## 1. Start the backend
Option A, Docker (nothing else to install):
```powershell
copy .env.example .env          # once; put a long random HASSAD_JWT_SECRET in it
docker compose up --build
```
Option B, Python (after `setup.ps1`):
```powershell
.\.venv\Scripts\python.exe -m api.seed
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload
```
Check: http://localhost:8000/api/health   Interactive docs (try every endpoint): http://localhost:8000/docs

## 2. Point the website at it
- Base URL: `http://localhost:8000` (all paths start with `/api`).
- CORS already allows the Vite dev server `http://localhost:5173`. Another origin: set `HASSAD_CORS_ORIGINS`.
- Or proxy in `vite.config.ts`: `server: { proxy: { "/api": "http://localhost:8000" } }`.
- Auth: `POST /api/auth/login {phone, password}` returns `{token, user}`; send `Authorization: Bearer <token>`.

## 3. Demo accounts (password `demo1234`)
| Role | Phone |
|---|---|
| Dispatcher / admin | `+213000000001` |
| Farmer | `+213000000002` (any farmer: see `GET /api/admin/users`) |
| Combine operator | `GET /api/admin/combines` -> `operator_user_id` -> `GET /api/admin/users/{id}` -> phone |

## 4. What the backend answers today
| Area | Endpoints | State |
|---|---|---|
| Auth, profile | `/api/auth/*`, `/api/me` | ready |
| Farmer | fields, forecast, requests, cancel, notifications | ready |
| Driver | `/api/my/jobs` (combine operators), job status, breakdown, position | ready (trucks/technicians: empty stops until steps 8/11) |
| Admin fleet | combines, trucks, centres, technicians, users (CRUD), requests + filters, CSV import, settings | ready |
| Planning | create (background, poll status), list, detail, combine-schedule, field-assignments, combine-locations, publish | ready |
| Events, live map | `/api/admin/events`, `/api/admin/live` | ready (automatic re-plan: step 10) |
| Truck routes, centre slots | `/plans/{id}/truck-routes`, `/centre-slots` | 501 until step 8 |
| Plan diff, override | `/plans/{id}/diff`, `/override` | 501 until step 10 |
| Loss alerts, technician tours | `/api/admin/loss-alerts`, `/technician-tours` | 501 until step 11 |
| Simulation, compare | `/api/admin/simulations*`, `/compare` | 501 until step 9 |

A 501 answer is `{"error": {"code": "NOT_IMPLEMENTED_YET", ..., "details": {"available_in": "step 8 ..."}}}`:
keep your mocks for those screens until the step lands.

## 5. Typical flows
- Farmer: register -> `POST /api/fields` (422 with a code if the sowing date etc. is missing) -> `POST /api/requests`
  (prediction included) -> after the dispatcher publishes: `GET /api/requests/{id}` has `assignment`, and a notification.
- Dispatcher: `POST /api/admin/plans {mode: "optimized"}` -> poll `GET /api/admin/plans/{id}` (about 1.5 min) ->
  `GET .../combine-schedule` (Gantt) -> `POST .../publish`.
- Combine operator: `GET /api/my/jobs?date=YYYY-MM-DD` -> `POST /api/my/jobs/{stop_id}/status {status: "started"|"done"}`.

## 6. Mocks and mismatches
- `contract/openapi.yaml`: every endpoint, body and parameter (you can generate TypeScript types from it,
  e.g. `npx openapi-typescript contract/openapi.yaml -o src/api/types.ts`).
- `contract/fixtures/*.json`: real answers on the demo data (`request`, `status`, `body`). Use them in MSW.
- Anything that does not match what you built: add a row in `contract/CHANGES.md`, we agree, both sides update.
