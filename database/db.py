"""Database engine, session factory and automatic initialization."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from config.settings import settings
from database.models import Base, ExchangeRate
from utils.helpers import utc_now_iso
from utils.logger import get_logger

logger = get_logger("database")

engine = create_engine(settings.db_url, future=True, pool_pre_ping=True)
_initialized = False


def init_db() -> None:
    """Create tables on first use; safe to call on every startup."""
    global _initialized
    Path(settings.data_dir).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)
    _initialized = True
    logger.info("Database initialized at %s", settings.db_url)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


@contextmanager
def get_session() -> Session:
    if not _initialized:
        init_db()
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def record_exchange_rate(base: str, quote: str, rate: float, source: str, is_estimate: bool) -> None:
    with get_session() as session:
        session.add(ExchangeRate(
            base_currency=base, quote_currency=quote, rate=rate,
            source=source, is_estimate=is_estimate,
        ))


def get_latest_rate(base: str, quote: str) -> ExchangeRate | None:
    with get_session() as session:
        return session.execute(
            select(ExchangeRate)
            .where(ExchangeRate.base_currency == base, ExchangeRate.quote_currency == quote)
            .order_by(ExchangeRate.fetched_at.desc())
            .limit(1)
        ).scalar_one_or_none()


def db_healthcheck() -> bool:
    try:
        with get_session() as session:
            session.execute(select(ExchangeRate).limit(1))
        return True
    except Exception as exc:
        logger.error("Database healthcheck failed: %s", type(exc).__name__)
        return False
