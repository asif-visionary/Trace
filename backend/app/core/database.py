"""SQLAlchemy 2.x database engine, session management, and security helpers."""

from __future__ import annotations

import logging
import re
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)

_DB_URL_PASSWORD_RE = re.compile(r"://([^:@]+):([^@]+)@")


class Base(DeclarativeBase):
    """Declarative base for all Trace ORM tables."""


def redact_database_url(url: str) -> str:
    """Mask database password before any logging or diagnostics output."""
    return _DB_URL_PASSWORD_RE.sub(r"://\1:***@", url)


def create_engine_for_url(database_url: str, *, echo: bool = False) -> Engine:
    """Build a hardened SQLAlchemy 2.x engine for PostgreSQL or local SQLite fallback."""
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_conn, _conn_record):  # type: ignore[no-untyped-def]
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Return singleton SQLAlchemy engine."""
    global _engine, _SessionLocal
    if _engine is None:
        url = settings.effective_database_url
        if not settings.DATABASE_URL:
            logger.info(
                "Using local persistent SQLite codebase storage at %s",
                settings.STORAGE_DIR / "trace_local.db",
            )
        else:
            logger.info("Configured primary database connection: %s", redact_database_url(url))
        _engine = create_engine_for_url(url, echo=settings.SQL_ECHO)
        _SessionLocal = sessionmaker(
            bind=_engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
    return _engine


def configure_database(database_url: str, *, echo: bool = False) -> Engine:
    """Reconfigure database engine dynamically (primarily for automated tests)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = create_engine_for_url(database_url, echo=echo)
    _SessionLocal = sessionmaker(
        bind=_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    init_db()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return active sessionmaker bound to singleton engine."""
    if _SessionLocal is None:
        get_engine()
    assert _SessionLocal is not None
    return _SessionLocal


@contextmanager
def session_scope() -> Iterator[Session]:
    """Provide a transactional SQLAlchemy session scope."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def init_db() -> None:
    """Create tables if missing (safe alongside Alembic migrations)."""
    import app.models.investigation_models  # noqa: F401

    Base.metadata.create_all(bind=get_engine())


def check_db_health() -> dict[str, object]:
    """Execute a lightweight connectivity probe without leaking credentials."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {
            "connected": True,
            "dialect": engine.dialect.name,
            "is_postgresql": engine.dialect.name == "postgresql",
            "mode": "postgresql" if engine.dialect.name == "postgresql" else "sqlite_fallback",
        }
    except Exception as exc:
        return {
            "connected": False,
            "dialect": "unknown",
            "is_postgresql": False,
            "mode": "error",
            "error": str(exc),
        }
