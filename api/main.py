"""Sanabil API.   Run:  python -m uvicorn api.main:app --reload
App: http://localhost:8000/    Docs: http://localhost:8000/docs"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db as dbm
from .core import ApiError, today
from .routers import admin, assistant, auth, contacts, driver, farmer, proofs

app = FastAPI(
    title="Sanabil API",
    version="0.4.0",
    description="Harvest decision engine for hassad.dz: field readiness, combine allocation (promise, loss, road), "
                "plans and notifications. Contract: HassadOpt_project_context.md section 7 + contract/CHANGES.md. "
                "Endpoints answering 501 NOT_IMPLEMENTED_YET arrive in a later step (the error says which).",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("HASSAD_CORS_ORIGINS", "http://localhost:5173").split(",")],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)


def _error(status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details or {}}})


@app.exception_handler(ApiError)
async def api_error(_: Request, exc: ApiError):
    return _error(exc.status, exc.code, exc.message, exc.details)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    return _error(422, "VALIDATION_ERROR", "Invalid request", {"errors": jsonable_encoder(exc.errors())})


@app.exception_handler(StarletteHTTPException)
async def http_error(_: Request, exc: StarletteHTTPException):
    code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
    return _error(exc.status_code, code, str(exc.detail))


@app.on_event("startup")
def startup() -> None:
    if dbm.engine is None:
        dbm.init_db()
    from .seed import apply_climate
    try:
        with dbm.SessionLocal() as db:
            apply_climate(db)
    except Exception:                    # empty or old database: the start script loads the demo data
        pass


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "today": today().isoformat(), "version": app.version}


for r in (auth.router, farmer.router, driver.router, admin.router, contacts.router, proofs.router, assistant.router):
    app.include_router(r)

# the plain web front end (web/), served by the API itself: http://localhost:8000/
WEB = Path(__file__).resolve().parents[1] / "web"


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/app/")


if WEB.is_dir():
    app.mount("/app", StaticFiles(directory=WEB, html=True), name="web")
