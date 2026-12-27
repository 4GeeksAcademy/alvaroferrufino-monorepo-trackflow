from datetime import date
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine, text

from scripts.nightly_export import export_telemetry
from scripts import nightly_export
from services.job_runner import (
    create_job_run,
    has_completed_for_date,
    has_processing_lock,
    run_job,
)


@pytest.fixture
def engine(tmp_path):
    database = create_engine(f"sqlite:///{tmp_path / 'jobs.sqlite'}")
    with database.begin() as connection:
        connection.execute(text("""CREATE TABLE job_runs (
            id TEXT PRIMARY KEY, job_name TEXT NOT NULL, target_date DATE NOT NULL,
            status TEXT NOT NULL, started_at TIMESTAMP, finished_at TIMESTAMP,
            error_message TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )"""))
        connection.execute(text("""CREATE UNIQUE INDEX uq_job_runs_active_or_completed
            ON job_runs(job_name, target_date)
            WHERE status IN ('pending','processing','completed')"""))
    yield database
    database.dispose()


def test_processing_lock_is_atomic_for_concurrent_callers(engine):
    target = date(2026, 12, 26)
    barrier = Barrier(2)

    def acquire():
        barrier.wait(timeout=5)
        return create_job_run("nightly_export", target, engine)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: acquire(), range(2)))
    assert sum(run_id is not None for run_id in outcomes) == 1
    assert not has_processing_lock("nightly_export", target, engine)
    with engine.connect() as connection:
        rows = connection.execute(text(
            "SELECT COUNT(*) FROM job_runs WHERE status='pending'")).scalar_one()
    assert rows == 1


def test_completed_run_is_idempotent_per_date(engine):
    target = date(2026, 12, 26)
    run_job("nightly_export", target, lambda: "done", engine)
    assert has_completed_for_date("nightly_export", target, engine)
    assert create_job_run("nightly_export", target, engine) is None
    assert not has_completed_for_date(
        "nightly_export", date(2026, 12, 25), engine)


def test_create_job_run_can_retry_failed_but_rejects_completed_duplicate(engine):
    target = date(2026, 12, 26)
    with pytest.raises(ValueError, match="retry me"):
        run_job("nightly_export", target,
                lambda: (_ for _ in ()).throw(ValueError("retry me")), engine)
    assert run_job("nightly_export", target,
                   lambda: "retried", engine) == "retried"
    assert run_job("nightly_export", target,
                   lambda: "duplicate", engine) is None


def test_uncaught_exception_marks_failed_without_processing_zombie(engine):
    target = date(2026, 12, 26)
    with pytest.raises(ValueError, match="pipeline failure"):
        run_job("nightly_export", target, lambda: (_ for _ in ()
                                                   ).throw(ValueError("pipeline failure")), engine)
    with engine.connect() as connection:
        row = connection.execute(text(
            "SELECT status,error_message,finished_at FROM job_runs")).one()
    assert row.status == "failed"
    assert "pipeline failure" in row.error_message
    assert row.finished_at is not None
    assert not has_processing_lock("nightly_export", target, engine)


def test_run_job_transitions_pending_processing_completed(engine):
    observed = []

    def operation():
        with engine.connect() as connection:
            observed.extend(connection.execute(text(
                "SELECT status FROM job_runs")).scalars().all())
        return "done"

    assert run_job("nightly_export", date(
        2026, 12, 29), operation, engine) == "done"
    with engine.connect() as connection:
        states = connection.execute(
            text("SELECT status FROM job_runs")).scalars().all()
    assert observed == ["processing"]
    assert states == ["completed"]


def test_failed_run_can_be_retried(engine):
    target = date(2026, 12, 30)
    with pytest.raises(RuntimeError, match="transient"):
        run_job("nightly_export", target,
                lambda: (_ for _ in ()).throw(RuntimeError("transient")), engine)
    assert run_job("nightly_export", target,
                   lambda: "retried", engine) == "retried"
    with engine.connect() as connection:
        statuses = connection.execute(text(
            "SELECT status FROM job_runs ORDER BY created_at")).scalars().all()
    assert statuses == ["failed", "completed"]


def test_existing_csv_is_never_overwritten(engine, tmp_path):
    destination = tmp_path / "telemetry.csv"
    destination.write_text("preserve,this\n", encoding="utf-8")
    output = export_telemetry(date(2026, 12, 26), engine, destination)
    assert output == destination
    assert destination.read_text(encoding="utf-8") == "preserve,this\n"


def test_run_pipeline_uses_weekly_cli_default(monkeypatch):
    calls = []
    monkeypatch.delenv("NIGHTLY_PIPELINE_COMMAND", raising=False)
    monkeypatch.setattr(nightly_export.subprocess, "run",
                        lambda *args, **kwargs: calls.append((args, kwargs)))
    target = date(2026, 12, 26)

    nightly_export.run_pipeline(target)

    args, kwargs = calls[0]
    assert args[0][1:4] == ["-m", "data.pipelines.pipeline"]
    assert kwargs["env"]["TARGET_DATE"] == target.isoformat()
    assert kwargs["env"]["TRIGGER_TYPE"] == "scheduled"
    assert kwargs["check"] is True


def test_run_pipeline_accepts_isolated_child_command(monkeypatch):
    calls = []
    monkeypatch.setenv("NIGHTLY_PIPELINE_COMMAND", "python -c pass")
    monkeypatch.setattr(nightly_export.subprocess, "run",
                        lambda *args, **kwargs: calls.append((args, kwargs)))
    target = date(2026, 12, 26)

    nightly_export.run_pipeline(target)

    args, kwargs = calls[0]
    assert args[0] == ["python", "-c", "pass"]
    assert kwargs["env"]["TARGET_DATE"] == target.isoformat()
    assert kwargs["check"] is True


def test_main_reports_success_when_pipeline_operation_returns(monkeypatch, engine, tmp_path):
    import services.api.database as database

    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(nightly_export, "EXPORT_DIRECTORY", tmp_path)
    monkeypatch.setattr(nightly_export, "run_pipeline", lambda target: None)
    monkeypatch.setenv("TARGET_DATE", "2026-12-31")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE telemetry_events (event_id TEXT, event_type TEXT, timestamp TEXT, service TEXT, schema_version TEXT, session_id TEXT, user_id TEXT, tags TEXT)"))

    assert nightly_export.main() == 0
    assert has_completed_for_date("nightly_export", date(2026, 12, 31), engine)


def test_logger_keeps_handler_and_formats_success_status():
    logger = nightly_export.configure_logging()
    record = __import__("logging").LogRecord(
        "nightly_export", __import__("logging").INFO, __file__, 1,
        "Completed target_date=%s", (date(2026, 12, 31),), None)
    record.status = "completed"
    output = next(handler for handler in logger.handlers
                  if getattr(handler, "_nightly_export", False)).formatter.format(record)
    assert "INFO job=nightly_export status=completed" in output
    assert "Completed target_date=2026-12-31" in output
