"""TinyDB supplier storage and per-request SQLModel sessions."""

import os
from collections.abc import Generator
from pathlib import Path
from urllib.parse import urlparse

from sqlmodel import Session, create_engine
from tinydb import TinyDB, Query, where
from .config import load_local_env

load_local_env()

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "suppliers.json"
DB_PATH = Path(os.environ.get("TRACKFLOW_SUPPLIERS_DB", DEFAULT_DB_PATH))

DATABASE_URL = os.environ.get("DATABASE_URL")
engine = None
if DATABASE_URL:
    parsed_url = urlparse(DATABASE_URL)
    if parsed_url.scheme not in {"postgresql", "postgres", "postgresql+psycopg2"}:
        raise ValueError("DATABASE_URL must use a PostgreSQL driver")
    if not parsed_url.hostname:
        raise ValueError("DATABASE_URL must include a PostgreSQL host")
    try:
        database_port = parsed_url.port
    except ValueError as exc:
        raise ValueError("DATABASE_URL has an invalid port") from exc

    host = parsed_url.hostname.lower()
    transaction_pooler = (
        host.endswith("pooler.supabase.com") and database_port == 6543)
    direct_or_session = os.environ.get(
        "TRACKFLOW_DATABASE_URL_MODE", "transaction").lower() in {
            "direct", "session"}
    if not transaction_pooler and not direct_or_session:
        raise ValueError(
            "Non-transaction PostgreSQL URLs require "
            "TRACKFLOW_DATABASE_URL_MODE=direct or session")
    if direct_or_session and database_port == 6543:
        raise ValueError(
            "TRACKFLOW_DATABASE_URL_MODE=direct/session cannot use transaction-pooler port 6543")

    # psycopg2 is the supported PostgreSQL driver throughout this service.
    if parsed_url.scheme in {"postgresql", "postgres"}:
        prefix = f"{parsed_url.scheme}://"
        DATABASE_URL = DATABASE_URL.replace(
            prefix, "postgresql+psycopg2://", 1)
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)


def get_tinydb() -> TinyDB:
    """Open the configured on-disk database without resetting its contents."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return TinyDB(DB_PATH, ensure_ascii=False, indent=2)


def get_db() -> Generator[Session, None, None]:
    """Yield one SQLModel session per request and always close it."""
    if engine is None:
        raise RuntimeError(
            "DATABASE_URL is not configured; set a PostgreSQL URL and the appropriate connection mode")
    with Session(engine) as session:
        yield session


get_session = get_db


def suppliers_table():
    """Return the persistent suppliers table."""
    return get_tinydb().table("suppliers")


def supplier_query() -> Query:
    return Query()


def close_db() -> None:
    """Compatibility hook for tests and application shutdown."""
    # TinyDB handles are short-lived; callers retain no open global handle.
    return None
