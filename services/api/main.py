"""TrackFlow API for incident analysis."""

from contextlib import asynccontextmanager
import asyncio
import logging
import os
import re
import secrets
import time
import csv
import io
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from packages.incident_analyzer.metrics import Metrics, metric_rows
from packages.incident_analyzer.schema import COLUMNS
from services.api.routes.suppliers import router as suppliers_router
from services.api.routes.auth import router as auth_router
from services.api.routes.users import router as users_router
from services.api.routes.profiles import router as profiles_router
from services.api.routes.records import router as records_router
from services.api.routes.inventory import router as inventory_router
from services.api.routes.telemetry import router as telemetry_router
from services.reporting.routes import router as reporting_router
from services.api.routes.incidents import incident_auth_dependency, router as incident_manager_router
from services.api.routes.telemetry import publish_event
from services.api.routes.telemetry import opaque_hash
from services.api.auth import get_current_user
from services.api.database import engine
from sqlmodel import SQLModel
from celery.result import AsyncResult
from services.celery_app import app as celery_app
from services.tasks.incident_analysis import analyze_incident_file

# Register inventory tables before metadata.create_all is called.
from services.api import inventory_models as _inventory_models
from services.api import telemetry_models as _telemetry_models


def allowed_origins() -> list[str]:
    origins = [
        "http://localhost:3000", "http://127.0.0.1:3000",
        "http://localhost:5173", "http://127.0.0.1:5173",
    ]
    codespace_name = os.environ.get("CODESPACE_NAME")
    if codespace_name:
        domain = os.environ.get(
            "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
        origins.extend(
            f"https://{codespace_name}-{port}.{domain}"
            for port in ("3000", "3001", "4173")
        )
    origins.extend(
        origin.strip() for origin in os.environ.get("TRACKFLOW_CORS_ORIGINS", "").split(",")
        if origin.strip() and origin.strip() != "*"
    )
    return origins


def codespace_origin_regex() -> str | None:
    """Match forwarded frontend ports for this Codespace only."""
    codespace_name = os.environ.get("CODESPACE_NAME")
    if not codespace_name:
        return None
    domain = os.environ.get(
        "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    return rf"https://{re.escape(codespace_name)}-\d+\.{re.escape(domain)}"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if engine is not None:
        SQLModel.metadata.create_all(engine)
        from sqlalchemy import inspect, text
        if "client" not in inspect(engine).get_table_names():
            _inventory_models.Client.__table__.create(engine, checkfirst=True)
        columns = {column["name"]
                   for column in inspect(engine).get_columns("sku")}
        if "minimum_stock" not in columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE sku ADD COLUMN minimum_stock INTEGER NOT NULL DEFAULT 0"))
        # Older databases predate client records and the SKU -> client link.
        # Backfill deterministic IDs before SKU queries depend on the column.
        client_id_added = "client_id" not in columns
        if client_id_added:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE sku ADD COLUMN client_id VARCHAR"))
        with engine.begin() as connection:
            if client_id_added:
                connection.execute(text(
                    "UPDATE sku SET client_id = substr(md5(client_name), 1, 8) || '-' || "
                    "substr(md5(client_name), 9, 4) || '-5' || substr(md5(client_name), 14, 3) || "
                    "'-a' || substr(md5(client_name), 18, 3) || '-' || substr(md5(client_name), 21, 12) "
                    "WHERE client_id IS NULL OR client_id = ''"
                ))
            connection.execute(text(
                "INSERT INTO client (client_id, name) "
                "SELECT DISTINCT s.client_id, s.client_name FROM sku s "
                "WHERE NOT EXISTS (SELECT 1 FROM client c WHERE c.client_id = s.client_id)"
            ))
        outbox_columns = {column["name"]
                          for column in inspect(engine).get_columns("telemetryoutbox")}
        if "next_attempt_at" not in outbox_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE telemetryoutbox ADD COLUMN next_attempt_at TIMESTAMP"))
    if os.environ.get("CELERY_WARMUP_ON_STARTUP") == "1":
        try:
            await asyncio.wait_for(asyncio.to_thread(_warm_celery_producer), timeout=1.5)
        except Exception:
            logger.warning(
                "Celery producer warm-up failed; continuing startup")
    # Warm only when explicitly enabled. The broker may be unavailable in
    # isolated tests, so startup always remains bounded and non-fatal.
    yield


def _warm_celery_producer() -> None:
    """Best-effort broker warm-up; never required for isolated API startup."""
    connection = celery_app.connection_for_write(connect_timeout=0.25)
    try:
        connection.ensure_connection(max_retries=0)
    finally:
        connection.release()


app = FastAPI(title="TrackFlow API", lifespan=lifespan)
logger = logging.getLogger(__name__)
timing_logger = logging.getLogger("api.timing")
_celery_publish_executor = ThreadPoolExecutor(
    max_workers=8, thread_name_prefix="celery-publish"
)


def _publish_incident_task(file_path: str, upload_id: str):
    """Publish using Celery's process-local producer pool."""
    with celery_app.producer_pool.acquire(block=True) as producer:
        return analyze_incident_file.apply_async(
            kwargs={"file_path": file_path, "upload_id": upload_id},
            task_id=upload_id,
            producer=producer,
        )


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, _exc: RequestValidationError) -> JSONResponse:
    try:
        path = request.url.path
        if path.endswith("/orders/inbound") or path.endswith("/orders/outbound"):
            order_type = "inbound" if path.endswith(
                "/orders/inbound") else "outbound"
            publish_event(f"{order_type}_order_validation_failed", {
                "warehouse": None, "client_id": None, "product_id": None,
                "product_category": None, "quantity": None,
                "reason_code": "request_schema", "field_group": "request_schema",
            })
        publish_event("api_validation_rejected", {
            "route_family": _telemetry_route_family(request.url.path),
            "method": request.method,
            "reason_code": "schema_validation",
            "field_group": "request_schema",
        })
    except Exception:
        logger.warning("Validation telemetry publication failed")
    return JSONResponse(status_code=422, content={"detail": "Request validation failed"})


@app.middleware("http")
async def log_request_timing(request: Request, call_next):
    started = time.perf_counter()
    status_code = 500
    route_family = _telemetry_route_family(request.url.path)
    try:
        response = await call_next(request)
        status_code = response.status_code
        if status_code in (401, 403):
            try:
                publish_event("access_denied", {
                    "route_family": route_family,
                    "role": None,
                    "reason_code": "unauthenticated" if status_code == 401 else "forbidden",
                })
            except Exception:
                logger.warning("Access-denied telemetry publication failed")
        return response
    finally:
        elapsed_ms = (time.perf_counter() - started) * 1000
        if request.url.path != "/telemetry/events":
            try:
                if elapsed_ms >= 1000:
                    publish_event("api_request_slow", {
                        "route_family": route_family,
                        "method": request.method,
                        "status_code": status_code,
                        "duration_ms": int(elapsed_ms),
                        "threshold_ms": 1000,
                    })
                if status_code >= 500:
                    publish_event("api_request_failed", {
                        "route_family": route_family,
                        "method": request.method,
                        "status_code": status_code,
                        "failure_class": "server_error",
                    })
            except Exception:
                logger.warning("API telemetry publication failed")
        timing_logger.info(
            "%s %s -> %s | %.1fms",
            request.method,
            request.url.path,
            status_code,
            elapsed_ms,
        )


def _telemetry_route_family(path: str) -> str:
    if path.startswith("/inventory"):
        return "inventory_products" if "/products" in path else "inventory_orders"
    prefixes = {
        "/auth": "auth", "/profiles": "profiles", "/users": "users",
        "/suppliers": "suppliers", "/api/incidents": "incidents",
        "/incidents": "incidents", "/records": "records",
    }
    return next((family for prefix, family in prefixes.items() if path.startswith(prefix)), "backoffice_other")


app.include_router(suppliers_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(profiles_router)
app.include_router(records_router)
app.include_router(inventory_router)
app.include_router(telemetry_router)
app.include_router(reporting_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    logger.error("Unhandled API exception")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    # Codespaces forwarded-port hostnames vary by frontend tool/port; permit
    # only forwarded ports belonging to this Codespace.
    allow_origin_regex=codespace_origin_regex(),
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type",
                   "X-Analysis-ID", "Idempotency-Key", "X-Request-ID"],
    expose_headers=["Content-Disposition"],
)


@app.post("/api/incidents/analyze", status_code=status.HTTP_202_ACCEPTED)
def analyze_incidents(
    response: Response,
    file: UploadFile = File(...),
    _current_user: dict = Depends(get_current_user),
) -> dict[str, str]:
    request_started = time.perf_counter()
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400, detail="El archivo debe tener extensión .csv")

    upload_dir = Path(os.environ.get(
        "TRACKFLOW_INCIDENT_UPLOAD_DIR", "/tmp/trackflow-incident-uploads"
    )).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    upload_id = secrets.token_urlsafe(18)
    destination_path = upload_dir / f"{upload_id}.csv"
    has_content = False
    try:
        file_started = time.perf_counter()
        with destination_path.open("xb") as destination:
            while chunk := file.file.read(65536):
                has_content = has_content or bool(chunk.strip())
                destination.write(chunk)
        if not has_content:
            destination_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=400, detail="El archivo CSV está vacío")
        try:
            with destination_path.open("r", encoding="utf-8-sig", newline="") as source:
                header = next(csv.reader(source), None)
            if header != list(COLUMNS):
                raise ValueError(
                    "CSV header does not match the incident schema")
        except (UnicodeDecodeError, csv.Error, ValueError) as error:
            destination_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=400,
                detail="CSV inválido: revisa la codificación UTF-8 y la cabecera",
            ) from error
        file_elapsed_ms = (time.perf_counter() - file_started) * 1000
        enqueue_started = time.perf_counter()
        task = _celery_publish_executor.submit(
            _publish_incident_task, str(destination_path), upload_id
        ).result()
        enqueue_elapsed_ms = (time.perf_counter() - enqueue_started) * 1000
    except Exception:
        destination_path.unlink(missing_ok=True)
        raise
    total_elapsed_ms = (time.perf_counter() - request_started) * 1000
    response.headers["Server-Timing"] = (
        f"file;dur={file_elapsed_ms:.2f}, "
        f"enqueue;dur={enqueue_elapsed_ms:.2f}, route;dur={total_elapsed_ms:.2f}"
    )
    timing_logger.info(
        "incident_analysis_accept_timing file_ms=%.2f enqueue_ms=%.2f total_ms=%.2f",
        file_elapsed_ms,
        enqueue_elapsed_ms,
        total_elapsed_ms,
    )
    return {"task_id": task.id}


@app.get("/tasks/{task_id}")
def get_task_status(task_id: str, _current_user: dict = Depends(get_current_user)) -> dict:
    result = AsyncResult(task_id, app=celery_app)
    state = result.state.lower()
    if state == "pending":
        status_value = "pending"
    elif state == "started" or state == "retry":
        status_value = "started"
    elif state == "success":
        status_value = "success"
    elif state in {"failure", "revoked"}:
        status_value = "failure"
    else:
        status_value = "pending"
    return {
        "task_id": task_id,
        "status": status_value,
        "result": result.result if state == "success" else None,
    }


@app.get("/api/incidents/results/export", response_model=None)
def export_incidents(analysis_id: str | None = Header(default=None, alias="X-Analysis-ID"),
                     _current_user: dict = Depends(get_current_user)) -> Response:
    if not analysis_id:
        raise HTTPException(
            status_code=404, detail="No se encontró el análisis solicitado o ha caducado")
    result = AsyncResult(analysis_id, app=celery_app)
    if result.state != "SUCCESS" or not isinstance(result.result, dict):
        raise HTTPException(
            status_code=404, detail="No se encontró el análisis solicitado o ha caducado")
    metrics = result.result
    content_buffer = io.StringIO(newline="")
    writer = csv.writer(content_buffer)
    writer.writerow(("metric", "value"))
    average = metrics["closed_satisfaction_average"]
    shared_metrics = Metrics(
        valid_total=metrics["summary"]["valid"],
        invalid_total=metrics["summary"]["invalid"],
        errors=metrics["errors"],
        categories=metrics["categories"],
        statuses=metrics["statuses"],
        countries=metrics["countries"],
        satisfaction_scores={
            int(score): count
            for score, count in metrics["satisfaction_scores"].items()
        },
        closed_satisfaction_average=(
            Decimal(str(average)) if average is not None else None
        ),
    )
    writer.writerows(metric_rows(shared_metrics))
    content = content_buffer.getvalue().encode("utf-8")
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="results.csv"'},
    )


app.include_router(incident_manager_router)
