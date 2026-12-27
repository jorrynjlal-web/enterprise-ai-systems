"""Telemetry FastAPI app.

Endpoints:
- GET  /health, /health/live, /health/ready
- POST /v1/spans — submit a telemetry span event (emitted by orchestrator/gateway)
- POST /v1/audit — write an immutable audit record to WORM store
- GET  /v1/audit/{record_id} — retrieve an audit record (read-only)
- GET  /v1/audit — list audit records for a tenant
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import structlog
from app.models import AuditRecord, HealthResponse, SpanEvent
from app.tracer import GenAITracer
from app.worm_store import get_worm_store
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

logger = structlog.get_logger("telemetry.app")

_tracer: Any = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _tracer
    _tracer = GenAITracer()
    logger.info("telemetry.started")
    yield
    logger.info("telemetry.stopped")


app = FastAPI(
    title="Enterprise AI Systems — Telemetry",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def trace_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID")
    tenant_id = request.headers.get("X-Tenant-ID")
    if trace_id:
        structlog.contextvars.bind_contextvars(trace_id=trace_id)
    if tenant_id:
        structlog.contextvars.bind_contextvars(tenant_id=tenant_id)
    try:
        return await call_next(request)
    finally:
        structlog.contextvars.clear_contextvars()


@app.get("/health", tags=["system"])
@app.get("/health/live", tags=["system"])
@app.get("/health/ready", tags=["system"])
async def health() -> HealthResponse:
    return HealthResponse()


@app.post("/v1/spans", tags=["telemetry"])
async def submit_span(event: SpanEvent) -> dict[str, Any]:
    """Submit a telemetry span event (agent run, tool call, MCP call)."""

    if _tracer is None:
        raise HTTPException(status_code=503, detail="tracer not initialized")

    span = _tracer.start_span(event)
    # In production, the span would be ended when the operation completes.
    # Here we end it immediately for the self-contained demo.
    _tracer.end_span(span, event)

    logger.info(
        "telemetry.span_submitted",
        span_id=event.span_id,
        trace_id=event.trace_id,
        tenant_id=event.tenant_id,
        name=event.name,
        kind=event.kind,
        status=event.status,
    )

    return {
        "span_id": event.span_id,
        "trace_id": event.trace_id,
        "status": "recorded",
    }


@app.post("/v1/audit", tags=["audit"])
async def write_audit(record: AuditRecord) -> dict[str, Any]:
    """Write an immutable audit record to the WORM store."""

    store = get_worm_store()
    record_id = store.write(record.model_dump())

    return {
        "record_id": record_id,
        "status": "immutable",
        "retention_months": 6,
        "tamper_evident": True,
    }


@app.get("/v1/audit/{record_id}", tags=["audit"])
async def read_audit(record_id: str) -> dict[str, Any]:
    """Retrieve an audit record by ID (read-only)."""

    store = get_worm_store()
    record = store.read(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Audit record not found")

    # Verify tamper evidence
    valid = store.verify(record)
    record["signature_valid"] = valid
    return record


@app.get("/v1/audit", tags=["audit"])
async def list_audit(tenant_id: str, limit: int = 100) -> dict[str, Any]:
    """List audit records for a tenant (most recent first)."""

    store = get_worm_store()
    records = store.list_by_tenant(tenant_id=tenant_id, limit=limit)
    return {
        "tenant_id": tenant_id,
        "count": len(records),
        "records": records,
    }


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logger.error("telemetry.unhandled", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": str(exc)},
    )
