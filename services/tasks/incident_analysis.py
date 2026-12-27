"""Asynchronous incident CSV analysis task."""

import json
import logging
import os
import csv
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from packages.incident_analyzer.metrics import calculate_metrics
from packages.incident_analyzer.parser import parse_incidents
from services.api import database
from services.api.config import load_local_env
from services.celery_app import app

load_local_env()
logger = logging.getLogger("tasks.incident_analysis")


def retry_countdown(retries: int) -> int:
    """Return the exponential delay for a Celery retry number."""
    return 2 ** retries


def _json_safe_metrics(metrics) -> dict:
    return {
        "summary": {
            "total": metrics.valid_total + metrics.invalid_total,
            "valid": metrics.valid_total,
            "invalid": metrics.invalid_total,
        },
        "errors": metrics.errors,
        "categories": metrics.categories,
        "statuses": metrics.statuses,
        "countries": metrics.countries,
        "satisfaction_scores": {
            str(score): count
            for score, count in metrics.satisfaction_scores.items()
        },
        "closed_satisfaction_average": (
            round(float(metrics.closed_satisfaction_average), 2)
            if metrics.closed_satisfaction_average is not None else None
        ),
    }


def _store_dead_letter(task_id: str, attempt: int, error_message: str,
                       payload_ref: str) -> None:
    if database.engine is None:
        raise RuntimeError(
            "Database is unavailable for task dead-letter persistence")
    statement = text(
        "INSERT INTO public.task_dead_letter_queue "
        "(task_id, task_name, attempt, error_message, payload_ref, failed_at) "
        "VALUES (:task_id, :task_name, :attempt, :error_message, :payload_ref, :failed_at)"
    )
    with database.engine.begin() as connection:
        connection.execute(statement, {
            "task_id": task_id,
            "task_name": "services.tasks.incident_analysis.analyze_incident_file",
            "attempt": attempt,
            "error_message": error_message,
            "payload_ref": payload_ref,
            "failed_at": datetime.now(timezone.utc),
        })


@app.task(bind=True, max_retries=3, name="incident_analysis.analyze_file")
def analyze_incident_file(self, file_path: str, upload_id: str) -> dict:
    """Analyze a staged file, retry failures, and persist exhausted tasks to DLQ."""
    started = time.perf_counter()
    attempt = self.request.retries + 1
    status = "started"
    try:
        source = Path(file_path).resolve()
        allowed_dir = Path(os.environ.get(
            "TRACKFLOW_INCIDENT_UPLOAD_DIR", "/tmp/trackflow-incident-uploads"
        )).resolve()
        if not source.is_relative_to(allowed_dir) or not source.is_file():
            raise ValueError("Invalid or missing incident upload reference")

        with source.open("r", encoding="utf-8-sig", newline="") as csv_file:
            header = next(csv.reader(csv_file), None)
        from packages.incident_analyzer.schema import COLUMNS

        if header != list(COLUMNS):
            raise ValueError("Invalid incident CSV header")
        metrics = calculate_metrics(parse_incidents(source))
        result = _json_safe_metrics(metrics)
        try:
            source.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to remove completed incident upload")
        status = "success"
        try:
            from services.api.routes.telemetry import opaque_hash, publish_event

            publish_event("incident_analysis_completed", {
                "analysis_id_hash": opaque_hash(upload_id),
                "total_count": metrics.valid_total + metrics.invalid_total,
                "valid_count": metrics.valid_total,
                "invalid_count": metrics.invalid_total,
                "duration_ms": int((time.perf_counter() - started) * 1000),
            })
        except Exception:
            logger.warning("Incident analysis telemetry publication failed")
        logger.info(json.dumps({
            "task_id": self.request.id,
            "attempt": attempt,
            "status": status,
            "duration": time.perf_counter() - started,
            "upload_id": upload_id,
        }, separators=(",", ":")))
        return result
    except Exception as error:
        error_details = traceback.format_exc()
        status = "failure"
        duration = time.perf_counter() - started
        logger.error(json.dumps({
            "task_id": self.request.id,
            "attempt": attempt,
            "status": status,
            "duration": duration,
            "error": error_details,
            "upload_id": upload_id,
        }, separators=(",", ":")))
        if self.request.retries < self.max_retries:
            countdown = retry_countdown(self.request.retries)
            logger.warning(json.dumps({
                "task_id": self.request.id,
                "attempt": attempt,
                "status": "retry_scheduled",
                "duration": duration,
                "error": error_details,
                "countdown": countdown,
            }, separators=(",", ":")))
            raise self.retry(exc=error, countdown=countdown)

        try:
            _store_dead_letter(
                self.request.id, attempt, error_details, f"upload_id:{upload_id}"
            )
        except (SQLAlchemyError, RuntimeError):
            logger.exception(json.dumps({
                "task_id": self.request.id,
                "attempt": attempt,
                "status": "dlq_persistence_failure",
                "duration": time.perf_counter() - started,
                "error": traceback.format_exc(),
            }, separators=(",", ":")))
            raise
        try:
            source.unlink(missing_ok=True)
        except OSError:
            logger.warning(
                "Failed to remove exhausted incident upload reference")
        raise
