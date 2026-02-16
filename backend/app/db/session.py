from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """
    Lazily create the SQLAlchemy Engine from env-based settings.

    This avoids import-time crashes when DATABASE_URL isn't set yet.
    """

    global _engine
    if _engine is not None:
        return _engine

    if not settings.database_url:
        raise RuntimeError(
            "DATABASE_URL is not set. Provide it via environment or a .env file "
            "(supported: repo-root `.env` or `backend/.env`)."
        )

    _engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,
    )
    return _engine


def get_sessionmaker() -> sessionmaker[Session]:
    global _SessionLocal
    if _SessionLocal is not None:
        return _SessionLocal

    _SessionLocal = sessionmaker(
        bind=get_engine(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    return _SessionLocal

