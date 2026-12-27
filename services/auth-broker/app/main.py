"""Auth Broker FastAPI app.

Endpoints:
- GET  /health, /health/live, /health/ready
- POST /v1/auth — validate SSO token, issue scoped time-bound access token
- POST /v1/secrets — retrieve short-lived secret from Vault / Secrets Manager
- GET  /v1/token/{token_id} — introspect an active access token
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from app.models import (
    AuthRequest,
    HealthResponse,
    SecretRequest,
    SecretResponse,
    SSOProvider,
    TokenResponse,
    TokenScope,
)
from app.secrets import get_secret_manager
from app.sso import SSOClient
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

logger = structlog.get_logger("auth_broker.app")

_sso_clients: dict[str, SSOClient] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    import os

    # Register SSO clients from env (one per provider)
    providers = {
        "okta": SSOProvider.OKTA,
        "azure_ad": SSOProvider.AZURE_AD,
        "entra_id": SSOProvider.ENTRA_ID,
        "saml": SSOProvider.SAML,
        "oidc": SSOProvider.OIDC,
    }
    for name, provider in providers.items():
        issuer = os.getenv(f"{name.upper()}_ISSUER_URL")
        client_id = os.getenv(f"{name.upper()}_CLIENT_ID")
        client_secret = os.getenv(f"{name.upper()}_CLIENT_SECRET")
        if issuer and client_id:
            _sso_clients[name] = SSOClient(
                provider=provider,
                issuer_url=issuer,
                client_id=client_id,
                client_secret=client_secret,
            )
    logger.info("auth_broker.started", sso_providers=list(_sso_clients.keys()))
    yield
    for client in _sso_clients.values():
        await client.close()
    logger.info("auth_broker.stopped")


app = FastAPI(
    title="Enterprise AI Systems — Auth Broker",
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


@app.post("/v1/auth", response_model=TokenResponse, tags=["auth"])
async def authenticate(request: AuthRequest) -> TokenResponse:
    """Validate an SSO token and issue a scoped, time-bound access token."""

    provider_name = request.provider.value
    sso_client = _sso_clients.get(provider_name)
    if sso_client is None:
        raise HTTPException(
            status_code=400,
            detail=f"SSO provider not configured: {provider_name}",
        )

    claims = await sso_client.validate_sso_token(request.sso_token)

    # Verify the SSO subject belongs to the requested tenant
    sso_tenant = claims.get("tenant_id")
    if sso_tenant and sso_tenant != request.tenant_id:
        raise HTTPException(
            status_code=403,
            detail="SSO subject does not belong to requested tenant",
        )

    # Determine scopes: intersect requested with SSO role
    role = claims.get("role", "analyst")
    role_to_scopes = {
        "analyst": [TokenScope.READ_ONLY],
        "operator": [TokenScope.READ_ONLY, TokenScope.WRITE],
        "admin": [
            TokenScope.READ_ONLY,
            TokenScope.WRITE,
            TokenScope.DESTRUCTIVE,
            TokenScope.ADMIN,
        ],
    }
    allowed_scopes = role_to_scopes.get(role, [TokenScope.READ_ONLY])
    granted = [
        s for s in request.requested_scopes if s in allowed_scopes
    ] or allowed_scopes[:1]

    now = datetime.now(UTC)
    ttl = 900  # 15 minutes default for access tokens
    access_token = f"at_{request.tenant_id}_{role}_{now.timestamp():.0f}"

    return TokenResponse(
        access_token=access_token,
        expires_in_seconds=ttl,
        scopes=granted,
        tenant_id=request.tenant_id,
        expires_at=now + timedelta(seconds=ttl),
        trace_id=request.trace_id,
    )


@app.post("/v1/secrets", response_model=SecretResponse, tags=["secrets"])
async def get_secret(request: SecretRequest) -> SecretResponse:
    """Retrieve a short-lived secret from Vault / AWS Secrets Manager."""

    sm = await get_secret_manager()
    result = await sm.get_secret(
        secret_path=request.secret_path,
        tenant_id=request.tenant_id,
        trace_id=request.trace_id,
        ttl_seconds=300,
    )
    result["retrieved_at"] = datetime.now(UTC)
    return SecretResponse(**result)


@app.get("/v1/token/{token_id}", tags=["auth"])
async def introspect_token(token_id: str) -> dict[str, Any]:
    """Introspect an active access token (stub for self-contained demo)."""
    return {
        "token_id": token_id,
        "active": True,
        "tenant_id": "tenant-unknown",
        "scopes": ["read_only"],
        "expires_at": None,
    }


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logger.error("auth_broker.unhandled", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": str(exc)},
    )
