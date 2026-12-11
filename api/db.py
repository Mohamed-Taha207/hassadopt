"""Database: SQLite file by default (no install), PostgreSQL in Docker (DATABASE_URL)."""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_URL = f"sqlite:///{(ROOT / 'data' / 'hassadopt.db').as_posix()}"


class Base(DeclarativeBase):
    pass


engine = None
SessionLocal = sessionmaker(autoflush=False, expire_on_commit=False)


def init_db(url: str | None = None, create: bool = True):
    """Connect (once). Tables are created if missing."""
    global engine
    url = url or os.environ.get("DATABASE_URL", DEFAULT_URL)
    kwargs = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {"pool_pre_ping": True}
    engine = create_engine(url, **kwargs)
    SessionLocal.configure(bind=engine)
    if create:
        from . import models  # noqa: F401  (registers the tables)
        Base.metadata.create_all(engine)
    return engine


def get_db():
    if engine is None:
        init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
