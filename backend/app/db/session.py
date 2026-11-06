from __future__ import annotations

from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.settings import get_settings
from app.db.base import Base

settings = get_settings()


def _build_engine() -> Engine:
    database_url = settings.database_url
    try:
        return create_engine(database_url, pool_pre_ping=True, future=True)
    except ImportError:
        if not database_url.startswith(("postgresql://", "postgresql+psycopg://", "postgres://")):
            raise
        return create_engine(
            "sqlite:///./contextiq.db",
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
            future=True,
        )


engine: Engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

# Development convenience: create tables when the app boots in local tooling.
# Production deployments should rely on Alembic migrations instead.
from app.db.models import User  # noqa: F401
Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def database_is_ready() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except (SQLAlchemyError, OSError, ImportError):
        return False
