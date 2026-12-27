"""MCP Tool Isolation Server.

Separates read-only tools from write/destructive tools. Every call is
validated against a strict JSON schema before execution. Read-only
tools return data directly. Write/destructive tools return an
acknowledgement that MUST be confirmed by a human-in-the-loop (HITL)
approval before the side effect is committed.

Endpoints:
- GET  /health
- GET  /tools/capabilities        — manifest of tools, categories, schemas
- POST /tools/call                — execute a tool (read-only immediate; write/destructive returns pending)
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

logger = structlog.get_logger("mcp.server")

# ---------------------------------------------------------------------------
# Tool registry: name -> {category, schema, handler, hitl_required}
# ---------------------------------------------------------------------------
TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "qdrant_search": {
        "category": "read_only",
        "hitl_required": False,
        "schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string"},
                "query": {"type": "string", "minLength": 1, "maxLength": 2000},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
                "namespace": {"type": "string"},
            },
            "required": ["tenant_id", "query", "namespace"],
            "additionalProperties": False,
        },
    },
    "document_retrieve": {
        "category": "read_only",
        "hitl_required": False,
        "schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string"},
                "document_id": {"type": "string"},
                "namespace": {"type": "string"},
            },
            "required": ["tenant_id", "document_id", "namespace"],
            "additionalProperties": False,
        },
    },
    "erp_read": {
        "category": "read_only",
        "hitl_required": False,
        "schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string"},
                "endpoint": {"type": "string", "pattern": "^/erp/.*$"},
                "params": {"type": "object"},
            },
            "required": ["tenant_id", "endpoint"],
            "additionalProperties": False,
        },
    },
    "erp_write": {
        "category": "write",
        "hitl_required": True,
        "schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string"},
                "endpoint": {"type": "string", "pattern": "^/erp/.*$"},
                "payload": {"type": "object"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["tenant_id", "endpoint", "payload", "idempotency_key"],
            "additionalProperties": False,
        },
    },
    "crm_update": {
        "category": "write",
        "hitl_required": True,
        "schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string"},
                "record_id": {"type": "string"},
                "fields": {"type": "object"},
            },
            "required": ["tenant_id", "record_id", "fields"],
            "additionalProperties": False,
        },
    },
    "email_send": {
        "category": "write",
        "hitl_required": True,
        "schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string"},
                "to": {"type": "string", "format": "email"},
                "subject": {"type": "string", "maxLength": 200},
                "body": {"type": "string", "maxLength": 10000},
            },
            "required": ["tenant_id", "to", "subject", "body"],
            "additionalProperties": False,
        },
    },
    "record_delete": {
        "category": "destructive",
        "hitl_required": True,
        "schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string"},
                "record_id": {"type": "string"},
                "confirm_delete": {"type": "boolean", "const": True},
            },
            "required": ["tenant_id", "record_id", "confirm_delete"],
            "additionalProperties": False,
        },
    },
    "account_close": {
        "category": "destructive",
        "hitl_required": True,
        "schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string"},
                "account_id": {"type": "string"},
                "confirm_close": {"type": "boolean", "const": True},
            },
            "required": ["tenant_id", "account_id", "confirm_close"],
            "additionalProperties": False,
        },
    },
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("mcp.server.started", tool_count=len(TOOL_REGISTRY))
    yield
    logger.info("mcp.server.stopped")


app = FastAPI(
    title="Enterprise AI Systems — MCP Tool Isolation",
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
        response = await call_next(request)
        return response
    finally:
        structlog.contextvars.clear_contextvars()


@app.get("/health", tags=["system"])
@app.get("/health/live", tags=["system"])
@app.get("/health/ready", tags=["system"])
async def health():
    return {"status": "healthy", "service": "mcp-server", "version": "1.0.0"}


@app.get("/tools/capabilities", tags=["tools"])
async def capabilities():
    """Return the tool manifest with categories and JSON schemas."""
    manifest = []
    for name, spec in TOOL_REGISTRY.items():
        manifest.append(
            {
                "name": name,
                "category": spec["category"],
                "hitl_required": spec["hitl_required"],
                "input_schema": spec["schema"],
            }
        )
    return {"tools": manifest}


@app.post("/tools/call", tags=["tools"])
async def call_tool(request: Request):
    """Execute a tool.

    Read-only tools execute immediately and return data.
    Write/destructive tools return {status: "pending_hitl", approval_id}
    and must be confirmed through the verification gate / HITL flow.
    """
    body = await request.json()
    tool_name = body.get("tool")
    arguments = body.get("arguments", {})
    tenant_id = body.get("tenant_id")
    expected_schema = body.get("expected_schema")
    trace_id = request.headers.get("X-Trace-ID")

    if tool_name not in TOOL_REGISTRY:
        raise HTTPException(status_code=404, detail=f"unknown tool: {tool_name}")

    spec = TOOL_REGISTRY[tool_name]

    # Strict JSON schema validation
    import jsonschema

    try:
        jsonschema.validate(instance=arguments, schema=spec["schema"])
    except jsonschema.ValidationError as exc:
        logger.warning(
            "mcp.schema_invalid",
            tool=tool_name,
            error=exc.message,
            tenant_id=tenant_id,
            trace_id=trace_id,
        )
        raise HTTPException(
            status_code=400,
            detail={"error": "schema_invalid", "message": exc.message},
        )

    # Optional caller-provided schema (defence in depth)
    if expected_schema:
        try:
            jsonschema.validate(instance=arguments, schema=expected_schema)
        except jsonschema.ValidationError as exc:
            raise HTTPException(
                status_code=400,
                detail={"error": "expected_schema_invalid", "message": exc.message},
            )

    category = spec["category"]
    hitl_required = spec["hitl_required"]

    logger.info(
        "mcp.tool_validated",
        tool=tool_name,
        category=category,
        hitl_required=hitl_required,
        tenant_id=tenant_id,
        trace_id=trace_id,
    )

    # Read-only: execute immediately
    if category == "read_only":
        result = await _execute_read_only(tool_name, arguments, tenant_id)
        return {
            "status": "ok",
            "tool": tool_name,
            "category": category,
            "result": result,
        }

    # Write / destructive: return pending HITL
    import hashlib
    import time

    approval_id = hashlib.sha256(
        f"{tenant_id}:{tool_name}:{time.time_ns()}".encode()
    ).hexdigest()[:24]

    return {
        "status": "pending_hitl",
        "tool": tool_name,
        "category": category,
        "approval_id": approval_id,
        "reason": f"{category} tool requires human-in-the-loop approval before execution",
        "arguments": arguments,
    }


async def _execute_read_only(
    tool_name: str, arguments: dict[str, Any], tenant_id: str
) -> dict[str, Any]:
    """Simulate a read-only call. In production this queries Qdrant, ERP, etc."""
    # Deterministic stub so the module is self-contained and testable
    return {
        "tool": tool_name,
        "tenant_id": tenant_id,
        "data": {
            "records": [
                {
                    "id": "rec-001",
                    "summary": f"Mock read-only result for {tool_name}",
                    "confidence": 0.97,
                }
            ],
            "count": 1,
        },
        "cached": False,
    }


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logger.error("mcp.unhandled", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": str(exc)},
    )
