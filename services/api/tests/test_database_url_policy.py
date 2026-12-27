"""Connection URL validation for the SQLModel database engine."""

import importlib

import pytest


@pytest.mark.parametrize("url", [
    "postgresql://user:secret@db.example.test:5432/app",
    "postgresql://user:secret@region.pooler.supabase.com:5432/app",
])
def test_direct_or_session_urls_require_explicit_mode(monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("TRACKFLOW_DATABASE_URL_MODE", raising=False)
    with pytest.raises(ValueError, match="require TRACKFLOW_DATABASE_URL_MODE"):
        importlib.reload(importlib.import_module("services.api.database"))


@pytest.mark.parametrize("mode", ["direct", "session"])
def test_direct_and_session_modes_accept_non_transaction_postgres(
        monkeypatch, mode):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://user:secret@db.example.test:5432/app")
    monkeypatch.setenv("TRACKFLOW_DATABASE_URL_MODE", mode)
    module = importlib.reload(importlib.import_module("services.api.database"))
    try:
        assert module.engine is not None
        assert module.engine.url.drivername == "postgresql+psycopg2"
        assert module.engine.url.host == "db.example.test"
    finally:
        module.engine.dispose()


def test_transaction_pooler_remains_default(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://user:secret@region.pooler.supabase.com:6543/app")
    monkeypatch.delenv("TRACKFLOW_DATABASE_URL_MODE", raising=False)
    module = importlib.reload(importlib.import_module("services.api.database"))
    try:
        assert module.engine is not None
        assert module.engine.url.port == 6543
    finally:
        module.engine.dispose()


def test_direct_mode_rejects_transaction_pooler_port(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://user:secret@region.pooler.supabase.com:6543/app")
    monkeypatch.setenv("TRACKFLOW_DATABASE_URL_MODE", "direct")
    with pytest.raises(ValueError, match="cannot use transaction-pooler port"):
        importlib.reload(importlib.import_module("services.api.database"))


def test_malformed_or_non_postgres_url_is_rejected(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "not-a-postgres-url")
    monkeypatch.delenv("TRACKFLOW_DATABASE_URL_MODE", raising=False)
    with pytest.raises(ValueError, match="PostgreSQL driver"):
        importlib.reload(importlib.import_module("services.api.database"))
