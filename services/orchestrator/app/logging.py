"""Structured JSON logging for observability and audit.

Every log record carries trace_id, tenant_id, and (where relevant)
prompt hash, tool called, approval state, token cost, and latency so
the stack is fully auditable end to end.
"""

from __future__ import annotations

import hashlib
import logging
import sys
from contextvars import ContextVar
from typing import Any

import structlog
from structlog.types import Processor

# Context variables propagated across the request lifecycle
trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
tenant_id_var: ContextVar[str | None] = ContextVar("tenant_id", default=None)


def _add_trace_tenant(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Inject trace_id and tenant_id from context into every log record."""
    trace_id = trace_id_var.get()
    tenant_id = tenant_id_var.get()
    if trace_id:
        event_dict["trace_id"] = trace_id
    if tenant_id:
        event_dict["tenant_id"] = tenant_id
    return event_dict


def _hash_prompt(prompt: str | None) -> str | None:
    """Hash a prompt so the raw text never appears in logs."""
    if not prompt:
        return None
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def _add_prompt_hash(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    if "prompt" in event_dict and event_dict["prompt"]:
        event_dict["prompt_hash"] = _hash_prompt(event_dict.pop("prompt"))
    return event_dict


def configure_logging(log_level: str = "INFO", json_format: bool = True) -> None:
    """Configure structlog with deterministic JSON output for audit."""

    shared_processors: list[Processor] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level_number,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _add_trace_tenant,
        _add_prompt_hash,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if json_format:
        shared_processors.append(structlog.processors.JSONRenderer())
    else:
        shared_processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=shared_processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper(), logging.INFO),
    )


def get_logger(name: str) -> Any:
    return structlog.get_logger(name)


def set_trace_context(trace_id: str | None, tenant_id: str | None) -> None:
    trace_id_var.set(trace_id)
    tenant_id_var.set(tenant_id)


def clear_trace_context() -> None:
    trace_id_var.set(None)
    tenant_id_var.set(None)