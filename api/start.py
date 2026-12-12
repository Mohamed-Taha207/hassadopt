"""Start everything with one command (used by Docker, works without Docker too):

    python -m api.start            # waits for the database, loads the demo data if empty, serves on port 8000

- HASSAD_JWT_SECRET not set -> a random secret is created once and kept in the data folder.
- Empty database -> the demo scenario is loaded (with the scripted storm and breakdown).
- Database from an older version (missing tables or columns) -> reloaded with the demo data when
  HASSAD_RESET_ON_SCHEMA_CHANGE=1 (the Docker default), otherwise the start stops with a clear message.
- HASSAD_RESET=1 -> always reload the demo data at start.
Then open http://localhost:8000 (the web app) or http://localhost:8000/docs (the API).
"""
from __future__ import annotations

import os
import secrets
import sys
import time
from pathlib import Path

from sqlalchemy import inspect, text

ROOT = Path(__file__).resolve().parents[1]


def _secret() -> None:
    if os.environ.get("HASSAD_JWT_SECRET"):
        return
    folder = Path(os.environ.get("HASSAD_DATA_DIR", ROOT / "data" / "runtime"))
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / "jwt_secret"
    if not f.exists():
        f.write_text(secrets.token_urlsafe(48), encoding="utf-8")
        print("created a login secret in", f)
    os.environ["HASSAD_JWT_SECRET"] = f.read_text(encoding="utf-8").strip()


def _wait_for_db(seconds: int = 90):
    from . import db as dbm
    start, last = time.time(), None
    while time.time() - start < seconds:
        try:
            engine = dbm.init_db(create=False)
            with engine.connect() as c:
                c.execute(text("select 1"))
            return engine
        except Exception as exc:           # database still starting
            last = exc
            time.sleep(2)
    sys.exit(f"database not reachable after {seconds} s: {last}")


def _schema_ok(engine) -> bool:
    from . import models  # noqa: F401
    from .db import Base
    have = inspect(engine)
    tables = set(have.get_table_names())
    for t in Base.metadata.sorted_tables:
        if t.name not in tables:
            return False
        cols = {c["name"] for c in have.get_columns(t.name)}
        if any(c.name not in cols for c in t.columns):
            return False
    return True


def _load_env_file() -> None:
    """Local runs read .env too (Docker passes it already). Values already set win."""
    f = ROOT / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main() -> None:
    _load_env_file()
    _secret()
    engine = _wait_for_db()
    from . import db as dbm
    from .seed import seed
    from sqlalchemy import func, select
    from .models import User

    reset = os.environ.get("HASSAD_RESET") == "1"
    if not reset and not _schema_ok(engine):
        tables = inspect(engine).get_table_names()
        if not tables:
            reset = True
        elif os.environ.get("HASSAD_RESET_ON_SCHEMA_CHANGE", "1") == "1":
            print("the database comes from an older version: reloading the demo data")
            reset = True
        else:
            sys.exit("the database comes from an older version: run `python -m api.seed` (wipes it) and start again")
    if not reset:
        dbm.init_db()
        with dbm.SessionLocal() as db:
            reset = not db.scalar(select(func.count()).select_from(User))
    if reset:
        counts = seed(os.environ.get("HASSAD_SCENARIO", "setif_2026_demo"))
        print("demo data loaded:", ", ".join(f"{k} {v}" for k, v in counts.items()))
        print("demo logins (password demo1234 unless HASSAD_DEMO_PASSWORD is set): dispatcher +213000000001, "
              "farmer +213000000002, combine operator +213000000152")
    port = int(os.environ.get("PORT", "8000"))
    print(f"Sanabil is starting: open http://localhost:{port}  (API docs: http://localhost:{port}/docs)")
    import uvicorn
    uvicorn.run("api.main:app", host=os.environ.get("HOST", "0.0.0.0"), port=port, proxy_headers=True)


if __name__ == "__main__":
    main()
