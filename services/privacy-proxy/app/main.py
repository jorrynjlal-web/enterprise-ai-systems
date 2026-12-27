"""Privacy Proxy FastAPI app.

Endpoints:
- GET  /health, /health/live, /health/ready
- POST /v1/redact — inspect + redact PII/secrets from content (ingress/egress)
- DELETE /v1/tenants/{tenant_id}/subjects/{subject_id} — GDPR erasure with receipt
- GET  /v1/erasure/{erasure_id} — retrieve a deletion receipt
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse

from app.erasure import ErasureEngine
from app.models import (
    ErasureResponse,
    ErasureStatus,
    HealthResponse,
    RedactionRequest,
    RedactionResponse,
)
from app.redaction import RedactionEngine

logger = structlog.get_logger("privacy_proxy.app")

# In-memory erasure receipt store (production: PostgreSQL / immutable store)
_erasure_receipts: dict[str, dict[str, Any]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("privacy_proxy.started")
    yield
    logger.info("privacy_proxy.stopped")


app = FastAPI(
    title="Enterprise AI Systems — Privacy Proxy",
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


@app.post("/v1/redact", response_model=RedactionResponse, tags=["privacy"])
async def redact(request: RedactionRequest) -> RedactionResponse:
    """Inspect content for PII/secrets and redact before egress."""

    engine = RedactionEngine(action=request.action.value)
    result = engine.redact(request.content)

    return RedactionResponse(
        redacted_content=result["redacted_content"],
        pii_detected=result["pii_detected"],
        pii_types=result["pii_types"],
        redactions_applied=result["redactions_applied"],
        trace_id=request.trace_id,
    )


@app.delete(
    "/v1/tenants/{tenant_id}/subjects/{subject_id}",
    response_model=ErasureResponse,
    tags=["privacy"],
)
async def erase_subject(
    tenant_id: str,
    subject_id: str,
    trace_id: str | None = None,
) -> ErasureResponse:
    """GDPR Right-to-Erasure: cascade delete across all data stores."""

    engine = ErasureEngine()
    result = engine.erase(tenant_id=tenant_id, subject_id=subject_id, trace_id=trace_id)

    # Store receipt for retrieval
    _erasure_receipts[result["erasure_id"]] = result

    return ErasureResponse(**result)


@app.get("/v1/erasure/{erasure_id}", response_model=ErasureResponse, tags=["privacy"])
async def get_erasure_receipt(erasure_id: str) -> ErasureResponse:
    """Retrieve a previously issued erasure receipt for audit."""

    receipt = _erasure_receipts.get(erasure_id)
    if receipt is None:
        raise HTTPException(status_code=404, detail="Erasure receipt not found")
    return ErasureResponse(**receipt)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logger.error("privacy_proxy.unhandled", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": str(exc)},
    )