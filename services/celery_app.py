"""Celery application configuration for TrackFlow background jobs."""

import os

from celery import Celery

from services.api.config import load_local_env

load_local_env()

redis_url = os.environ.get("REDIS_URL", "redis://redis:6379/0")
broker_url = os.environ.get("CELERY_BROKER_URL", redis_url)
result_backend = os.environ.get("CELERY_RESULT_BACKEND", redis_url)

app = Celery("trackflow", broker=broker_url, backend=result_backend)
app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_time_limit=int(os.environ.get("CELERY_TASK_TIME_LIMIT", "900")),
    task_soft_time_limit=int(os.environ.get(
        "CELERY_TASK_SOFT_TIME_LIMIT", "840")),
    result_expires=int(os.environ.get("CELERY_RESULT_EXPIRES", "86400")),
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
)

import services.tasks.incident_analysis  # noqa: E402,F401
