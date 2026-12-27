"""Pydantic models for the Privacy Proxy."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class RedactionAction(str, Enum):
    MASK = "mask"
    REDACT = "redact"
    HASH = "hash"
    BLOCK = "block"


class ErasureStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class RedactionRequest(BaseModel):
    """Prompt or text to inspect for PII and redact before egress."""

    model_config = ConfigDict(str_strip_whitespace=True)

    content: str = Field(..., min_length=1, max_length=50000)
    tenant_id: str = Field(..., min_length=1, max_length=128)
    trace_id: Optional[str] = None
    action: RedactionAction = RedactionAction.MASK


class RedactionResponse(BaseModel):
    """Redacted content with metadata on what was found."""

    model_config = ConfigDict(str_strip_whitespace=True)

    redacted_content: str
    pii_detected: bool
    pii_types: list[str] = Field(default_factory=list)
    redactions_applied: int = 0
    trace_id: Optional[str] = None


class ErasureRequest(BaseModel):
    """GDPR Right-to-Erasure request for a data subject."""

    model_config = ConfigDict(str_strip_whitespace=True)

    tenant_id: str = Field(..., min_length=1, max_length=128)
    subject_id: str = Field(..., min_length=1, max_length=128)
    reason: Optional[str] = None
    trace_id: Optional[str] = None


class ErasureResponse(BaseModel):
    """Deletion receipt with verifiable timestamp."""

    model_config = ConfigDict(str_strip_whitespace=True)

    erasure_id: str
    tenant_id: str
    subject_id: str
    status: ErasureStatus
    deleted_at: datetime
    components_cleared: list[str] = Field(default_factory=list)
    receipt_hash: str
    trace_id: Optional[str] = None


class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str = "privacy-proxy"
    version: str = "1.0.0"