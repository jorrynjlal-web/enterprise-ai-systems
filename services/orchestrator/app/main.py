"""FastAPI application — Core Orchestration Layer.

Endpoints:
- GET  /health                      — liveness / readiness
- POST /v1/agent/run                — run a deterministic agent orchestration
- POST /v1/verify                   — run a single tool through the verification gate
- GET  /v1/audit                    — placeholder audit trail (backed by structured logs)
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from app.gateway_client import GatewayClient
from app.logging import (
    clear_trace_context,
    configure_logging,
    get_logger,
    set_trace_context,
)
from app.mcp_client import MCPClient
from app.models import AgentRequest, AgentResponse, HealthResponse, VerificationDecision
from app.orchestrator import AgentOrchestrator
from app.verification import VerificationGate
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

logger = get_logger("orchestrator.app")

# Module-level singletons (wired in lifespan)
_mcp_client: MCPClient | None = None
_gateway_client: GatewayClient | None = None
_verification_gate: VerificationGate | None = None
_orchestrator: AgentOrchestrator | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _mcp_client, _gateway_client, _verification_gate, _orchestrator

    import os

    configure_logging(
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        json_format=os.getenv("LOG_FORMAT", "json") == "json",
    )

    _mcp_client = MCPClient(
        base_url=os.getenv("MCP_SERVER_URL", "http://mcp-server:8001"),
    )
    _gateway_client = GatewayClient(
        base_url=os.getenv("GATEWAY_URL", "http://gateway:8002"),
    )
    _verification_gate = VerificationGate(
        default_spend_cap_usd=float(os.getenv("DEFAULT_SPEND_CAP_USD", "500.0")),
        daily_spend_cap_usd=float(os.getenv("DAILY_SPEND_CAP_USD", "5000.0")),
        enable_rbac=os.getenv("ENABLE_RBAC_CHECKS", "true").lower() == "true",
        enable_business_rules=os.getenv("ENABLE_BUSINESS_RULE_CHECKS", "true").lower()
        == "true",
    )
    _orchestrator = AgentOrchestrator(
        mcp_client=_mcp_client,
        gateway_client=_gateway_client,
        verification_gate=_verification_gate,
        default_spend_cap_usd=float(os.getenv("DEFAULT_SPEND_CAP_USD", "500.0")),
    )

    logger.info("orchestrator.started", version="1.0.0")
    yield

    await _mcp_client.close()
    await _gateway_client.close()
    logger.info("orchestrator.stopped")


app = FastAPI(
    title="Enterprise AI Systems — Orchestrator",
    description="Deterministic LangGraph agent orchestration with verification gates",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def trace_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID")
    tenant_id = request.headers.get("X-Tenant-ID")
    set_trace_context(trace_id, tenant_id)
    try:
        response = await call_next(request)
        if trace_id:
            response.headers["X-Trace-ID"] = trace_id
        if tenant_id:
            response.headers["X-Tenant-ID"] = tenant_id
        return response
    finally:
        clear_trace_context()


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(
        "unhandled_exception",
        error=str(exc),
        path=request.url.path,
        method=request.method,
    )
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": str(exc)},
    )


@app.get("/health", response_model=HealthResponse, tags=["system"])
@app.get("/health/live", response_model=HealthResponse, tags=["system"])
@app.get("/health/ready", response_model=HealthResponse, tags=["system"])
async def health() -> HealthResponse:
    return HealthResponse()


@app.post("/v1/agent/run", response_model=AgentResponse, tags=["agent"])
async def run_agent(request: AgentRequest) -> AgentResponse:
    """Run a deterministic agent orchestration.

    The request flows through: intent classification -> tool selection ->
    verification gate -> (optional HITL pause) -> tool execution -> output
    synthesis. Every step is logged with trace_id + tenant_id.
    """
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="orchestrator not initialized")

    try:
        response = await _orchestrator.run(request)
        logger.info(
            "agent.run.completed",
            run_id=response.run_id,
            tenant_id=response.tenant_id,
            trace_id=response.trace_id,
            status=response.status,
            token_cost_usd=response.token_cost_usd,
            latency_ms=response.latency_ms,
        )
        return response
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("agent.run.failed", error=str(exc), tenant_id=request.tenant_id)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/verify", response_model=VerificationDecision, tags=["verification"])
async def verify_tool(
    tool_name: str,
    category: str,
    tenant_id: str,
    user_role: str = "analyst",
    spend_cap_usd: float | None = None,
    require_hitl: bool = False,
) -> VerificationDecision:
    """Run a single tool name through the deterministic verification gate."""
    if _verification_gate is None:
        raise HTTPException(status_code=503, detail="gate not initialized")

    try:
        from app.models import ToolCategory as _TC

        cat = _TC(category)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"invalid category: {category}")

    decision = await _verification_gate.verify(
        tool_name=tool_name,
        category=cat,
        tenant_id=tenant_id,
        spend_cap_usd=spend_cap_usd,
        require_hitl=require_hitl,
        user_role=user_role,
    )
    return decision


@app.get("/v1/audit", tags=["observability"])
async def audit() -> dict[str, Any]:
    """Audit trail placeholder.

    In production this is backed by the structured JSON log sink
    (e.g. Loki / Elasticsearch / Splunk) queried by trace_id and tenant_id.
    """
    return {
        "note": "Audit events are emitted as structured JSON logs with trace_id, tenant_id, prompt_hash, tool_called, approval_state, token_cost_usd, and latency_ms. Query your log sink by trace_id / tenant_id.",
        "log_format": "json",
    }
