"""Pydantic models for the Telemetry service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class SpanEvent(BaseModel):
    """A single telemetry span event for an agent run or tool call."""

    model_config = ConfigDict(str_strip_whitespace=True)

    span_id: str = Field(default_factory=lambda: uuid4().hex[:16])
    trace_id: str
    tenant_id: str
    name: str  # e.g., "agent.run", "tool.call", "mcp.call"
    kind: str  # "server", "client", "producer", "consumer"
    start_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    status: str = "ok"  # ok, error, cancelled
    error_message: Optional[str] = None


class AuditRecord(BaseModel):
    """Immutable audit record for WORM storage (EU AI Act Art. 12)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    record_id: str = Field(default_factory=lambda: uuid4().hex)
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    actor_ssn: str  # who (SSO subject)
    action: str  # what (tool + payload hash)
    target_system: str  # where (system/model version)
    business_context: str  # why
    confidence_score: Optional[float] = Field(default=None, ge=0, le=1)
    human_override: Optional[str] = None  # human override action
    tenant_id: str
    trace_id: str
    span_id: str
    signature: str  # HMAC of record for tamper evidence


class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str = "telemetry"
    version: str = "1.0.0"