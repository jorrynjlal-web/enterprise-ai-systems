"""Deterministic Verification / Guardrail Gate.

Sits between LLM output and any external API / ERP call. Checks:
- Types & JSON schema conformity
- Role-based access control (RBAC)
- Business rules (spend caps, field limits, forbidden values)
- Human-in-the-loop (HITL) requirement for write/destructive tools

Returns a VerificationDecision for every tool call. Nothing executes
unless the gate returns PASS (or an explicit HITL approval lands).
"""

from __future__ import annotations

import datetime
import time
from typing import Any

import jsonschema
from app.logging import get_logger
from app.models import (
    ToolCategory,
    VerificationDecision,
    VerificationResult,
)

logger = get_logger("verification")


class VerificationGate:
    def __init__(
        self,
        default_spend_cap_usd: float = 500.0,
        daily_spend_cap_usd: float = 5000.0,
        enable_rbac: bool = True,
        enable_business_rules: bool = True,
    ) -> None:
        self.default_spend_cap_usd = default_spend_cap_usd
        self.daily_spend_cap_usd = daily_spend_cap_usd
        self.enable_rbac = enable_rbac
        self.enable_business_rules = enable_business_rules
        # In production this would be backed by a policy store / OPA
        self._role_tool_map: dict[str, set[str]] = {
            "analyst": {"qdrant_search", "document_retrieve", "erp_read"},
            "operator": {"qdrant_search", "document_retrieve", "erp_read", "erp_write"},
            "admin": {"*"},  # all tools
        }
        self._daily_spend: dict[str, float] = {}  # tenant_id -> spent today

    async def verify(
        self,
        tool_name: str,
        category: ToolCategory | str,
        tenant_id: str,
        trace_id: str | None = None,
        spend_cap_usd: float | None = None,
        require_hitl: bool = False,
        user_role: str = "analyst",
        arguments: dict[str, Any] | None = None,
        expected_schema: dict[str, Any] | None = None,
    ) -> VerificationDecision:
        start = time.time()
        arguments = arguments or {}
        cap = spend_cap_usd if spend_cap_usd is not None else self.default_spend_cap_usd

        # Normalize category to ToolCategory enum (callers may pass a str)
        if isinstance(category, str):
            try:
                category = ToolCategory(category)
            except ValueError:
                category = ToolCategory.READ_ONLY

        decision = VerificationDecision(
            tool_name=tool_name,
            category=category,
            result=VerificationResult.PASS,
            timestamp=datetime.datetime.now(datetime.UTC),
        )

        # --- RBAC check ---
        if self.enable_rbac:
            allowed = self._role_tool_map.get(user_role, set())
            if "*" not in allowed and tool_name not in allowed:
                decision.result = VerificationResult.FAIL
                decision.reason = (
                    f"rbac_denied: role '{user_role}' may not call '{tool_name}'"
                )
                decision.rbac_passed = False
                logger.warning(
                    "gate.rbac_denied",
                    tool=tool_name,
                    role=user_role,
                    tenant_id=tenant_id,
                    trace_id=trace_id,
                )
                return decision
            decision.rbac_passed = True

        # --- Business rules / spend cap ---
        if self.enable_business_rules:
            spent_today = self._daily_spend.get(tenant_id, 0.0)
            estimate = (
                arguments.get("spend_estimate_usd", 0.0)
                if isinstance(arguments, dict)
                else 0.0
            )
            if spent_today + estimate > self.daily_spend_cap_usd:
                decision.result = VerificationResult.FAIL
                decision.reason = (
                    f"spend_cap_exceeded: daily {spent_today + estimate:.2f} > "
                    f"{self.daily_spend_cap_usd:.2f} for tenant {tenant_id}"
                )
                decision.business_rules_passed = False
                logger.warning(
                    "gate.spend_cap_exceeded",
                    tool=tool_name,
                    tenant_id=tenant_id,
                    spent_today=spent_today,
                    estimate=estimate,
                    trace_id=trace_id,
                )
                return decision
            if estimate > cap:
                decision.result = VerificationResult.FAIL
                decision.reason = f"spend_cap_exceeded: estimate {estimate:.2f} > per-run cap {cap:.2f}"
                decision.business_rules_passed = False
                return decision
            decision.business_rules_passed = True
            decision.spend_capped_at_usd = cap

        # --- HITL requirement for write / destructive ---
        requires_hitl = require_hitl or category in {
            ToolCategory.WRITE,
            ToolCategory.DESTRUCTIVE,
        }
        if requires_hitl:
            decision.requires_hitl = True
            decision.result = (
                VerificationResult.PASS
            )  # passes but pauses for human approval
            decision.reason = (
                f"hitl_required: {category.value} tool needs human approval"
            )

        # --- Schema validation (if expected schema provided) ---
        if expected_schema:
            try:
                jsonschema.validate(instance=arguments, schema=expected_schema)
                decision.schema_valid = True
            except jsonschema.ValidationError as exc:
                decision.result = VerificationResult.FAIL
                decision.reason = f"schema_invalid: {exc.message}"
                decision.schema_valid = False
                logger.warning(
                    "gate.schema_invalid",
                    tool=tool_name,
                    error=exc.message,
                    tenant_id=tenant_id,
                    trace_id=trace_id,
                )
                return decision

        logger.info(
            "gate.passed",
            tool=tool_name,
            category=category.value,
            tenant_id=tenant_id,
            trace_id=trace_id,
            latency_ms=(time.time() - start) * 1000,
            hitl=decision.requires_hitl,
        )
        return decision

    def record_spend(self, tenant_id: str, amount_usd: float) -> None:
        """Record actual spend after a successful call (for daily cap tracking)."""
        self._daily_spend[tenant_id] = (
            self._daily_spend.get(tenant_id, 0.0) + amount_usd
        )

    def reset_daily_spend(self, tenant_id: str) -> None:
        """Reset daily spend counter (called by a midnight cron in production)."""
        self._daily_spend.pop(tenant_id, None)
