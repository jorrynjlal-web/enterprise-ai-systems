"""Autonomous-Level Policy Engine & Exception Queue.

Separates interpretation (LLM reads unstructured input) from decision
(deterministic policy/SOP rules execute governed write-backs).

Supports 4 configurable autonomy levels per workflow so enterprise buyers
can ramp safely:

  Level 1 (Assisted):    Assembles case file, recommends action; human executes.
  Level 2 (Supervised):  Executes in-policy drafts, queues write-back for approval.
  Level 3 (Autonomous):  Auto-commits in-policy writes; routes low-confidence
                         or out-of-policy cases to HITL queue.
  Level 4 (Exception ownership): Handles majority autonomously and gathers
                         missing evidence before escalating.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any

import structlog
from pydantic import BaseModel, ConfigDict, Field

logger = structlog.get_logger("policy_engine")


class AutonomyLevel(str, Enum):
    LEVEL_1_ASSISTED = "level_1_assisted"
    LEVEL_2_SUPERVISED = "level_2_supervised"
    LEVEL_3_AUTONOMOUS = "level_3_autonomous"
    LEVEL_4_EXCEPTION_OWNERSHIP = "level_4_exception_ownership"


class ExceptionStatus(str, Enum):
    PENDING = "pending"
    IN_REVIEW = "in_review"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class PolicyDecision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    DEFER_HITL = "defer_hitl"
    QUEUE_EXCEPTION = "queue_exception"


class PolicyRule(BaseModel):
    """A single deterministic policy rule."""

    model_config = ConfigDict(str_strip_whitespace=True)

    rule_id: str
    name: str
    condition: str  # human-readable condition description
    action: PolicyDecision
    applies_to_tools: list[str] = Field(default_factory=list)
    min_autonomy_level: AutonomyLevel = AutonomyLevel.LEVEL_1_ASSISTED
    max_spend_usd: float | None = None
    enabled: bool = True


class ExceptionCase(BaseModel):
    """An exception routed to the HITL / exception queue."""

    model_config = ConfigDict(str_strip_whitespace=True)

    exception_id: str
    tenant_id: str
    trace_id: str
    tool_name: str
    reason: str
    status: ExceptionStatus = ExceptionStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    resolved_at: datetime | None = None
    resolution: str | None = None
    resolved_by: str | None = None


class PolicyEvaluation(BaseModel):
    """Result of evaluating a proposed action against the policy engine."""

    model_config = ConfigDict(str_strip_whitespace=True)

    tool_name: str
    decision: PolicyDecision
    autonomy_level: AutonomyLevel
    rules_applied: list[str] = Field(default_factory=list)
    reason: str | None = None
    exception_id: str | None = None
    spend_capped_at_usd: float | None = None


class PolicyEngine:
    """Deterministic policy engine with 4 autonomy levels and exception queue."""

    def __init__(self) -> None:
        self._rules: dict[str, PolicyRule] = {}
        self._exceptions: dict[str, ExceptionCase] = {}
        self._autonomy_levels: dict[str, AutonomyLevel] = {}  # tenant_id -> level
        self._default_level = AutonomyLevel.LEVEL_2_SUPERVISED

        # Seed default rules
        self._seed_default_rules()

    def _seed_default_rules(self) -> None:
        self.add_rule(
            PolicyRule(
                rule_id="deny_destructive_without_admin",
                name="Destructive tools require admin role",
                condition="tool is destructive and caller role is not admin",
                action=PolicyDecision.DENY,
                applies_to_tools=["record_delete", "account_close", "data_purge"],
                min_autonomy_level=AutonomyLevel.LEVEL_3_AUTONOMOUS,
            )
        )
        self.add_rule(
            PolicyRule(
                rule_id="spend_cap_write_tools",
                name="Write tools capped at $500 per run",
                condition="tool is write and estimated spend exceeds $500",
                action=PolicyDecision.DEFER_HITL,
                applies_to_tools=["erp_write", "crm_update", "email_send"],
                min_autonomy_level=AutonomyLevel.LEVEL_2_SUPERVISED,
                max_spend_usd=500.0,
            )
        )
        self.add_rule(
            PolicyRule(
                rule_id="tenant_isolation_enforced",
                name="Cross-tenant access always denied",
                condition="requested tenant_id differs from caller tenant_id",
                action=PolicyDecision.DENY,
                min_autonomy_level=AutonomyLevel.LEVEL_1_ASSISTED,
            )
        )

    def add_rule(self, rule: PolicyRule) -> None:
        self._rules[rule.rule_id] = rule
        logger.info("policy.rule_added", rule_id=rule.rule_id, name=rule.name)

    def set_autonomy_level(self, tenant_id: str, level: AutonomyLevel) -> None:
        self._autonomy_levels[tenant_id] = level
        logger.info("policy.autonomy_set", tenant_id=tenant_id, level=level.value)

    def get_autonomy_level(self, tenant_id: str) -> AutonomyLevel:
        return self._autonomy_levels.get(tenant_id, self._default_level)

    def evaluate(
        self,
        tool_name: str,
        tenant_id: str,
        arguments: dict[str, Any],
        caller_role: str = "analyst",
        caller_tenant_id: str | None = None,
        confidence_score: float | None = None,
    ) -> PolicyEvaluation:
        """Evaluate a proposed tool call against policy rules.

        Returns a PolicyEvaluation with decision + autonomy level.
        Level 4 may auto-resolve low-confidence exceptions before escalating.
        """
        level = self.get_autonomy_level(tenant_id)
        rules_applied: list[str] = []
        decision = PolicyDecision.ALLOW
        reason: str | None = None
        exception_id: str | None = None

        # Check tenant isolation first (always enforced)
        if caller_tenant_id and caller_tenant_id != tenant_id:
            decision = PolicyDecision.DENY
            reason = "cross_tenant_access_denied"
            logger.warning(
                "policy.denied_cross_tenant", tool=tool_name, tenant_id=tenant_id
            )
            return PolicyEvaluation(
                tool_name=tool_name,
                decision=decision,
                autonomy_level=level,
                rules_applied=["tenant_isolation_enforced"],
                reason=reason,
            )

        # Evaluate applicable rules
        for rule in self._rules.values():
            if not rule.enabled:
                continue
            if tool_name not in rule.applies_to_tools and rule.applies_to_tools:
                continue
            if level.value < rule.min_autonomy_level.value:
                # Rule requires higher autonomy than tenant has
                continue

            rules_applied.append(rule.rule_id)

            # Apply rule logic (simplified deterministic matching)
            if rule.rule_id == "deny_destructive_without_admin":
                if caller_role != "admin":
                    decision = PolicyDecision.DENY
                    reason = f"destructive_tool_{tool_name}_requires_admin"
                    break
            elif rule.rule_id == "spend_cap_write_tools":
                est_spend = arguments.get("spend_estimate_usd", 0.0)
                if (
                    isinstance(est_spend, (int, float))
                    and est_spend > rule.max_spend_usd
                ):
                    if level == AutonomyLevel.LEVEL_3_AUTONOMOUS:
                        # Auto-commit under cap, defer over cap
                        decision = PolicyDecision.DEFER_HITL
                        reason = (
                            f"spend_cap_exceeded_{est_spend}_over_{rule.max_spend_usd}"
                        )
                        break
                    else:
                        decision = PolicyDecision.DEFER_HITL
                        reason = f"write_tool_{tool_name}_requires_approval"
                        break

        # Handle exceptions for deferred/denied decisions
        if decision in (PolicyDecision.DEFER_HITL, PolicyDecision.DENY):
            exception = ExceptionCase(
                tenant_id=tenant_id,
                trace_id=arguments.get("trace_id", "unknown"),
                tool_name=tool_name,
                reason=reason or "policy_deferral",
            )
            self._exceptions[exception.exception_id] = exception
            exception_id = exception.exception_id

            if level == AutonomyLevel.LEVEL_4_EXCEPTION_OWNERSHIP:
                # Level 4: attempt autonomous evidence gathering before escalating
                if confidence_score and confidence_score > 0.8:
                    decision = PolicyDecision.ALLOW
                    reason = "level_4_auto_resolved_high_confidence"
                    exception.status = ExceptionStatus.RESOLVED
                    exception.resolution = "auto_resolved_high_confidence"
                else:
                    decision = PolicyDecision.QUEUE_EXCEPTION
                    reason = "level_4_queued_for_evidence_gathering"

        logger.info(
            "policy.evaluated",
            tool=tool_name,
            tenant_id=tenant_id,
            decision=decision.value,
            autonomy_level=level.value,
            exception_id=exception_id,
        )

        return PolicyEvaluation(
            tool_name=tool_name,
            decision=decision,
            autonomy_level=level,
            rules_applied=rules_applied,
            reason=reason,
            exception_id=exception_id,
        )

    def list_exceptions(self, tenant_id: str) -> list[ExceptionCase]:
        """List all exception cases for a tenant."""
        return [e for e in self._exceptions.values() if e.tenant_id == tenant_id]

    def resolve_exception(
        self,
        exception_id: str,
        resolution: str,
        resolved_by: str,
    ) -> bool:
        """Resolve an exception case (human override)."""
        exception = self._exceptions.get(exception_id)
        if exception is None:
            return False
        exception.status = ExceptionStatus.RESOLVED
        exception.resolution = resolution
        exception.resolved_by = resolved_by
        exception.resolved_at = datetime.now(UTC)
        logger.info(
            "policy.exception_resolved",
            exception_id=exception_id,
            resolution=resolution,
            resolved_by=resolved_by,
        )
        return True


# Module-level singleton
_policy_engine: PolicyEngine | None = None


def get_policy_engine() -> PolicyEngine:
    global _policy_engine
    if _policy_engine is None:
        _policy_engine = PolicyEngine()
    return _policy_engine
