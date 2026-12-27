"""Pydantic models for the Auth Broker."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class SSOProvider(str, Enum):
    OKTA = "okta"
    AZURE_AD = "azure_ad"
    ENTRA_ID = "entra_id"
    SAML = "saml"
    OIDC = "oidc"


class TokenScope(str, Enum):
    READ_ONLY = "read_only"
    WRITE = "write"
    DESTRUCTIVE = "destructive"
    ADMIN = "admin"


class AuthRequest(BaseModel):
    """Incoming SSO authentication request."""

    model_config = ConfigDict(str_strip_whitespace=True)

    provider: SSOProvider
    sso_token: str = Field(..., description="Opaque SSO token from client IdP")
    tenant_id: str = Field(..., min_length=1, max_length=128)
    requested_scopes: list[TokenScope] = Field(default_factory=list)
    trace_id: Optional[str] = None


class TokenResponse(BaseModel):
    """Scoped, time-bound access token issued to an authenticated agent."""

    model_config = ConfigDict(str_strip_whitespace=True)

    access_token: str
    token_type: str = "Bearer"
    expires_in_seconds: int = Field(..., ge=60, le=86400)
    scopes: list[TokenScope]
    tenant_id: str
    issued_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime
    trace_id: Optional[str] = None


class SecretRequest(BaseModel):
    """Request to retrieve a short-lived secret from Vault / Secrets Manager."""

    model_config = ConfigDict(str_strip_whitespace=True)

    secret_path: str = Field(..., description="Vault path or Secrets Manager secret ID")
    tenant_id: str
    trace_id: Optional[str] = None


class SecretResponse(BaseModel):
    """Decrypted secret value with TTL metadata."""

    model_config = ConfigDict(str_strip_whitespace=True)

    secret_path: str
    value: str
    ttl_seconds: int
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    trace_id: Optional[str] = None


class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str = "auth-broker"
    version: str = "1.0.0"