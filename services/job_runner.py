"""Persistence and lifecycle helpers for scheduled TrackFlow jobs."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Callable, TypeVar
from uuid import uuid4
from threading import Lock

from sqlalchemy import Engine, text

JOB_NAME = "nightly_export"
T = TypeVar("T")
_SQLITE_LOCKS: dict[tuple[str, str], Lock] = {}


def _engine(engine: Engine | None = None) -> Engine:
    if engine is not None:
        return engine
    from services.api.database import engine as configured_engine

    if configured_engine is None:
        raise RuntimeError("DATABASE_URL is required to run scheduled jobs")
    return configured_engine


def _params(job_name: str, target_date: date) -> dict[str, str]:
    return {"name": job_name, "target": target_date.isoformat()}


def has_processing_lock(job_name: str, target_date: date, engine: Engine | None = None) -> bool:
    with _engine(engine).connect() as connection:
        return bool(connection.execute(text(
            "SELECT EXISTS (SELECT 1 FROM job_runs WHERE job_name=:name "
            "AND target_date=:target AND status='processing')"),
            _params(job_name, target_date)).scalar())


def has_completed_for_date(job_name: str, target_date: date, engine: Engine | None = None) -> bool:
    with _engine(engine).connect() as connection:
        return bool(connection.execute(text(
            "SELECT EXISTS (SELECT 1 FROM job_runs WHERE job_name=:name "
            "AND target_date=:target AND status='completed')"),
            _params(job_name, target_date)).scalar())


def _advisory_key(job_name: str, target_date: date) -> int:
    """Stable signed 64-bit key shared by job processes."""
    import hashlib

    digest = hashlib.sha256(
        f"{job_name}:{target_date.isoformat()}".encode()).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def _acquire(connection, job_name: str, target_date: date) -> bool:
    if connection.dialect.name == "postgresql":
        acquired = connection.execute(text(
            "SELECT pg_try_advisory_lock(:lock_key)"),
            {"lock_key": _advisory_key(job_name, target_date)}).scalar()
        return bool(acquired)
    # SQLite is a test/development fallback; serialize in-process callers while
    # keeping lifecycle rows visible to the operation and its observers.
    key = (job_name, target_date.isoformat())
    lock = _SQLITE_LOCKS.setdefault(key, Lock())
    acquired = lock.acquire(blocking=False)
    if acquired:
        connection.info["job_lock"] = (key, lock)
    return acquired


def _release(connection, job_name: str, target_date: date) -> None:
    if connection.dialect.name == "postgresql":
        connection.execute(text("SELECT pg_advisory_unlock(:lock_key)"),
                           {"lock_key": _advisory_key(job_name, target_date)})
    else:
        lock_data = connection.info.pop("job_lock", None)
        if lock_data:
            lock_data[1].release()


def _transition(connection, run_id: str, old_status: str, new_status: str,
                error_message: str | None = None) -> None:
    finished = datetime.now(timezone.utc).isoformat() if new_status in {
        "completed", "failed"} else None
    result = connection.execute(text(
        "UPDATE job_runs SET status=:new_status, started_at=COALESCE(:started, started_at), "
        "finished_at=:finished, error_message=:error "
        "WHERE id=:id AND status=:old_status"),
        {"new_status": new_status,
         "started": datetime.now(timezone.utc).isoformat() if new_status == "processing" else None,
         "finished": finished, "error": error_message, "id": run_id, "old_status": old_status})
    if result.rowcount != 1:
        raise RuntimeError(
            f"Job run {run_id} cannot transition {old_status} -> {new_status}")
    if connection.dialect.name == "postgresql":
        connection.commit()


def create_job_run(job_name: str, target_date: date, engine: Engine | None = None) -> str | None:
    """Atomically create a pending row for callers that manage lifecycle themselves."""
    run_id = str(uuid4())
    db = _engine(engine)
    with db.connect() as connection:
        if db.dialect.name == "sqlite":
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        elif db.dialect.name == "postgresql":
            connection.execute(text("SELECT pg_advisory_xact_lock(:lock_key)"),
                               {"lock_key": _advisory_key(job_name, target_date)})
        active = connection.execute(text(
            "SELECT EXISTS (SELECT 1 FROM job_runs WHERE job_name=:name AND target_date=:target "
            "AND status IN ('pending','processing'))"), _params(job_name, target_date)).scalar()
        completed = connection.execute(text(
            "SELECT EXISTS (SELECT 1 FROM job_runs WHERE job_name=:name AND target_date=:target "
            "AND status='completed')"), _params(job_name, target_date)).scalar()
        if active or completed:
            connection.rollback()
            return None
        try:
            connection.execute(text(
                "INSERT INTO job_runs (id, job_name, target_date, status, created_at) "
                "VALUES (:id,:name,:target,'pending',:created)"),
                {**_params(job_name, target_date), "id": run_id,
                 "created": datetime.now(timezone.utc).isoformat()})
            connection.commit()
        except Exception:
            connection.rollback()
            raise
    return run_id


def get_job_run(run_id: str, engine: Engine | None = None) -> dict[str, Any] | None:
    with _engine(engine).connect() as connection:
        row = connection.execute(text("SELECT * FROM job_runs WHERE id=:id"),
                                 {"id": run_id}).mappings().first()
        return dict(row) if row else None


def update_job_run(run_id: str, status: str, error_message: str | None = None,
                   engine: Engine | None = None) -> None:
    if status not in {"completed", "failed"}:
        raise ValueError(
            "A processing job can transition only to completed or failed")
    if status == "failed" and not error_message:
        error_message = "Job failed without an error message"
    with _engine(engine).begin() as connection:
        result = connection.execute(text(
            "UPDATE job_runs SET status=:status, finished_at=:finished, error_message=:error "
            "WHERE id=:id AND status='processing'"),
            {"status": status, "finished": datetime.now(timezone.utc).isoformat(),
             "error": error_message, "id": run_id})
        if result.rowcount != 1:
            raise RuntimeError(
                f"Job run {run_id} is missing or not processing")


def run_job(job_name: str, target_date: date, operation: Callable[[], T],
            engine: Engine | None = None) -> T | None:
    """Run once per key, keeping the database advisory lock for operation duration."""
    db = _engine(engine)
    connection = db.connect()
    run_id: str | None = None
    lock_acquired = False
    try:
        lock_acquired = _acquire(connection, job_name, target_date)
        if not lock_acquired:
            return None
        active = connection.execute(text(
            "SELECT EXISTS (SELECT 1 FROM job_runs WHERE job_name=:name AND target_date=:target "
            "AND status IN ('pending','processing'))"), _params(job_name, target_date)).scalar()
        completed = connection.execute(text(
            "SELECT EXISTS (SELECT 1 FROM job_runs WHERE job_name=:name AND target_date=:target "
            "AND status='completed')"), _params(job_name, target_date)).scalar()
        if active or completed:
            return None
        run_id = str(uuid4())
        connection.execute(text(
            "INSERT INTO job_runs (id,job_name,target_date,status,created_at) "
            "VALUES (:id,:name,:target,'pending',:created)"),
            {**_params(job_name, target_date), "id": run_id,
             "created": datetime.now(timezone.utc).isoformat()})
        if db.dialect.name == "sqlite":
            connection.commit()
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            connection.execute(text(
                "UPDATE job_runs SET status='processing',started_at=:started "
                "WHERE id=:id AND status='pending'"),
                {"started": datetime.now(timezone.utc).isoformat(), "id": run_id})
            connection.commit()
        else:
            _transition(connection, run_id, "pending", "processing")
        result = operation()
        if db.dialect.name == "sqlite":
            with db.begin() as state_connection:
                state_connection.execute(text(
                    "UPDATE job_runs SET status='completed',finished_at=:finished "
                    "WHERE id=:id AND status='processing'"),
                    {"finished": datetime.now(timezone.utc).isoformat(), "id": run_id})
        else:
            _transition(connection, run_id, "processing", "completed")
        return result
    except BaseException as exc:
        if run_id is not None:
            try:
                if db.dialect.name == "sqlite":
                    with db.begin() as state_connection:
                        state_connection.execute(text(
                            "UPDATE job_runs SET status='failed',finished_at=:finished,error_message=:error "
                            "WHERE id=:id AND status='processing'"),
                            {"id": run_id, "finished": datetime.now(timezone.utc).isoformat(),
                             "error": f"{type(exc).__name__}: {exc}"})
                else:
                    _transition(connection, run_id, "processing", "failed",
                                f"{type(exc).__name__}: {exc}")
            except BaseException as state_exc:
                raise RuntimeError(
                    f"Job failed and could not persist failed state: {state_exc}") from exc
        raise
    finally:
        if lock_acquired:
            try:
                _release(connection, job_name, target_date)
            finally:
                connection.close()
        else:
            connection.close()
