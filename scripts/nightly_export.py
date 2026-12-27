#!/usr/bin/env python3
"""Export one UTC day of telemetry and run the weekly reporting flow."""

from __future__ import annotations

import csv
import logging
import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
EXPORT_DIRECTORY = Path(
    os.getenv("NIGHTLY_EXPORT_DIRECTORY", ROOT / "data" / "raw"))
JOB_NAME = "nightly_export"
COLUMNS = ("event_id", "event_type", "timestamp", "service", "schema_version",
           "session_id", "user_id", "tags")


class JobLogFormatter(logging.Formatter):
    def __init__(self):
        super().__init__("%(asctime)s %(levelname)s job=%(job)s status=%(status)s %(message)s",
                         datefmt="%Y-%m-%dT%H:%M:%SZ")

    def format(self, record: logging.LogRecord) -> str:
        record.job = getattr(record, "job", JOB_NAME)
        record.status = getattr(record, "status", "pending")
        return super().format(record)


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("nightly_export")
    if not any(getattr(handler, "_nightly_export", False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JobLogFormatter())
        handler._nightly_export = True
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


def resolve_target_date(value: str | None = None, now: datetime | None = None) -> date:
    raw = value if value is not None else os.getenv("TARGET_DATE")
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError as exc:
            raise ValueError("TARGET_DATE must use YYYY-MM-DD") from exc
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None:
        raise ValueError("now must include a timezone")
    return instant.astimezone(timezone.utc).date() - timedelta(days=1)


def export_telemetry(target_date: date, engine, destination: Path | None = None) -> Path:
    path = destination or EXPORT_DIRECTORY / \
        f"telemetry_{target_date.isoformat()}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return path
    with engine.connect() as connection:
        telemetry_table = ("telemetry_events" if engine.dialect.name == "sqlite"
                           else "public.telemetry_events")
        rows = connection.execute(text(
            "SELECT event_id,event_type,timestamp,service,schema_version,session_id,user_id,tags "
            "FROM " + telemetry_table + " WHERE timestamp >= :start "
            "AND timestamp < :end ORDER BY timestamp"),
            {"start": datetime.combine(target_date, datetime.min.time(), timezone.utc),
             "end": datetime.combine(target_date + timedelta(days=1), datetime.min.time(), timezone.utc)},
        ).mappings()
        # Exclusive create avoids replacing an export if two non-locking callers race.
        try:
            with path.open("x", newline="", encoding="utf-8") as output:
                writer = csv.DictWriter(output, fieldnames=COLUMNS)
                writer.writeheader()
                for row in rows:
                    writer.writerow(
                        {key: str(row[key]) if row[key] is not None else "" for key in COLUMNS})
        except FileExistsError:
            pass
    return path


def run_pipeline(target_date: date) -> None:
    """Invoke the repository's real CLI entrypoint; its flow reads source data from PostgreSQL."""
    configured = os.getenv("NIGHTLY_PIPELINE_COMMAND")
    if configured:
        import shlex

        command = shlex.split(configured)
        if not command:
            raise ValueError("NIGHTLY_PIPELINE_COMMAND must not be empty")
    else:
        command = [sys.executable, "-m", "data.pipelines.pipeline"]
    subprocess.run(
        command,
        cwd=ROOT,
        check=True,
        env={**os.environ, "TARGET_DATE": target_date.isoformat(),
             "TRIGGER_TYPE": "scheduled"},
    )


def main() -> int:
    logger = configure_logging()
    target_date = None
    try:
        from services import job_runner
        from services.api.database import engine

        if engine is None:
            raise RuntimeError("DATABASE_URL is required")
        target_date = resolve_target_date()
        logger.info("Starting target_date=%s", target_date,
                    extra={"status": "processing"})
        if job_runner.has_completed_for_date(JOB_NAME, target_date, engine):
            logger.info("Already completed for target_date=%s", target_date,
                        extra={"status": "completed"})
            return 0
        if job_runner.has_processing_lock(JOB_NAME, target_date, engine):
            logger.info("Cancelled: active run exists target_date=%s", target_date,
                        extra={"status": "cancelled"})
            return 0

        def operation() -> bool:
            export_telemetry(target_date, engine)
            run_pipeline(target_date)
            return True

        result = job_runner.run_job(JOB_NAME, target_date, operation, engine)
        if result is None:
            logger.info("Cancelled: run lock unavailable target_date=%s", target_date,
                        extra={"status": "cancelled"})
            return 0
        logger.info("Completed target_date=%s", target_date,
                    extra={"status": "completed"})
        return 0
    except Exception:
        logger.exception("Nightly export failed target_date=%s", target_date,
                         extra={"status": "failed"})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
