"""SQLAlchemy 2.0 database engine, session factory, and schema initialization."""

from collections.abc import Iterator
import logging

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

BOUNDED_CONTEXT_SCHEMAS: tuple[str, ...] = ("telemetry", "evals")


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base; each context sets its own `__table_args__ = {'schema': ...}`."""


settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> tuple[bool, str | None]:
    """Verify PostgreSQL connectivity and return (ok, server_version_or_error)."""
    try:
        with engine.connect() as conn:
            version = conn.execute(text("SELECT version()")).scalar_one()
        return True, str(version)
    except Exception as exc:
        return False, str(exc)


def init_db() -> bool:
    """Create bounded-context schemas and tables idempotently.

    Imports context ORM models so SQLAlchemy registers their metadata before
    calling `create_all`. Safe to call on startup even if Postgres is temporarily down.
    """
    # Register ORM tables from each bounded context
    from app.contexts.evals.infra import models as _evals_models  # noqa: F401
    from app.contexts.telemetry.infra import models as _telemetry_models  # noqa: F401

    try:
        with engine.begin() as conn:
            for schema in BOUNDED_CONTEXT_SCHEMAS:
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
            Base.metadata.create_all(bind=conn)
        logger.info(
            "Database schemas and tables verified (%s).",
            ", ".join(BOUNDED_CONTEXT_SCHEMAS),
        )
        return True
    except Exception:
        logger.exception("Failed to initialize database schemas/tables.")
        return False
