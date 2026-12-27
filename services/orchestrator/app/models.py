"""Pydantic models for the orchestration layer.

Defines request/response schemas for agent runs, tool calls, and
verification gate decisions. All models are strict by default to
prevent schema drift between the LLM output and external systems.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class ToolCategory(str, Enum):
    READ_ONLY = "read_only"
    WRITE = "write"
    DESTRUCTIVE = "destructive"


class ApprovalState(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REQUIRES_HITL = "requires_hitl"


class VerificationResult(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    BLOCKED = "blocked"


class AgentRequest(BaseModel):
    """Incoming request to run an agent."""

    model_config = ConfigDict(str_strip_whitespace=True)

    tenant_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Tenant namespace for data isolation",
    )
    trace_id: str | None = Field(
        default=None, description="Client-provided trace ID for distributed tracing"
    )
    prompt: str = Field(
        ..., min_length=1, max_length=12000, description="User prompt / task"
    )
    tools_allowed: list[str] = Field(
        default_factory=list, description="Explicitly permitted tool names for this run"
    )
    spend_cap_usd: float | None = Field(
        default=None, ge=0, le=10000, description="Per-run spending cap override"
    )
    require_hitl: bool = Field(
        default=False, description="Force human-in-the-loop approval before any write"
    )
    metadata: dict[str, Any] = Field(default_factory=dict)


class ToolCallRequest(BaseModel):
    """Request to execute a single tool through the verification gate."""

    model_config = ConfigDict(str_strip_whitespace=True)

    tenant_id: str = Field(..., min_length=1, max_length=128)
    trace_id: str | None = None
    tool_name: str = Field(..., min_length=1, max_length=128)
    category: ToolCategory
    arguments: dict[str, Any] = Field(default_factory=dict)
    expected_return_schema: dict[str, Any] | None = Field(
        default=None, description="JSON schema the tool output must validate against"
    )
    spend_estimate_usd: float | None = Field(default=None, ge=0)


class AgentResponse(BaseModel):
    """Response from an agent run."""

    model_config = ConfigDict(str_strip_whitespace=True)

    run_id: str = Field(default_factory=lambda: str(uuid4()))
    tenant_id: str
    trace_id: str | None = None
    status: str = Field(default="completed")  # completed, blocked, failed
    final_output: str | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    approvals: list[dict[str, Any]] = Field(default_factory=list)
    verification_results: list[dict[str, Any]] = Field(default_factory=list)
    token_cost_usd: float = Field(default=0.0, ge=0)
    latency_ms: float = Field(default=0.0, ge=0)
    error: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class VerificationDecision(BaseModel):
    """Output of the deterministic verification gate."""

    model_config = ConfigDict(str_strip_whitespace=True)

    tool_name: str
    category: ToolCategory
    result: VerificationResult
    reason: str | None = None
    requires_hitl: bool = False
    hitl_approval_id: str | None = None
    spend_capped_at_usd: float | None = None
    rbac_passed: bool = False
    business_rules_passed: bool = False
    schema_valid: bool = False
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str = "orchestrator"
    version: str = "1.0.0"
