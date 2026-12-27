"""LangGraph-based deterministic agent orchestrator.

Builds a state graph that routes user prompts through:
1. Intent classification (which tools are needed)
2. Verification gate (RBAC, business rules, spend caps, schema)
3. Tool execution via MCP server (read-only / write / destructive)
4. Model-agnostic LLM gateway for reasoning and extraction
5. Final output assembly with audit trail

All state transitions are logged with trace_id and tenant_id for
full auditability.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

from app.gateway_client import GatewayClient
from app.mcp_client import MCPClient
from app.models import (
    AgentRequest,
    AgentResponse,
    ApprovalState,
    VerificationDecision,
    VerificationResult,
)
from app.verification import VerificationGate
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field


class OrchestratorState(BaseModel):
    """LangGraph state — serializable, deterministic snapshot of a run."""

    model_config = {"extra": "forbid"}

    request: AgentRequest
    run_id: str = ""
    trace_id: str = ""
    tenant_id: str = ""
    prompt: str = ""
    intent: dict[str, Any] = Field(default_factory=dict)
    tools_selected: list[str] = Field(default_factory=list)
    tool_results: list[dict[str, Any]] = Field(default_factory=list)
    verification_decisions: list[VerificationDecision] = Field(default_factory=list)
    approvals: list[dict[str, Any]] = Field(default_factory=list)
    final_output: str | None = None
    status: str = "started"
    token_cost_usd: float = 0.0
    latency_ms: float = 0.0
    started_at: float = 0.0
    error: str | None = None


class AgentOrchestrator:
    """Builds and executes the LangGraph orchestration graph."""

    def __init__(
        self,
        mcp_client: MCPClient,
        gateway_client: GatewayClient,
        verification_gate: VerificationGate,
        default_spend_cap_usd: float = 500.0,
    ) -> None:
        self.mcp = mcp_client
        self.gateway = gateway_client
        self.gate = verification_gate
        self.default_spend_cap_usd = default_spend_cap_usd
        self.graph = self._build_graph()

    # ------------------------------------------------------------------
    # Graph construction
    # ------------------------------------------------------------------
    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(OrchestratorState)

        workflow.add_node("classify_intent", self._classify_intent)
        workflow.add_node("select_tools", self._select_tools)
        workflow.add_node("verify_tools", self._verify_tools)
        workflow.add_node("execute_tools", self._execute_tools)
        workflow.add_node("synthesize_output", self._synthesize_output)
        workflow.add_node("handle_error", self._handle_error)

        workflow.set_entry_point("classify_intent")
        workflow.add_edge("classify_intent", "select_tools")
        workflow.add_edge("select_tools", "verify_tools")

        # Conditional: if any tool requires HITL, pause for approval
        workflow.add_conditional_edges(
            "verify_tools",
            self._route_after_verification,
            {
                "execute": "execute_tools",
                "await_hitl": END,
                "error": "handle_error",
            },
        )
        workflow.add_edge("execute_tools", "synthesize_output")
        workflow.add_edge("synthesize_output", END)
        workflow.add_edge("handle_error", END)

        return workflow.compile()

    # ------------------------------------------------------------------
    # Node implementations
    # ------------------------------------------------------------------
    async def _classify_intent(self, state: OrchestratorState) -> OrchestratorState:
        """Classify the user prompt to determine required tools."""
        start = time.time()
        try:
            # Use the LLM gateway for lightweight intent classification
            classification = await self.gateway.classify_intent(
                prompt=state.prompt,
                tenant_id=state.tenant_id,
                trace_id=state.trace_id,
            )
            state.intent = classification.get("intent", {})
            state.tools_selected = classification.get("tools", [])
        except Exception as exc:  # noqa: BLE001
            state.error = f"intent_classification_failed: {exc}"
            state.status = "failed"
        state.latency_ms += (time.time() - start) * 1000
        return state

    async def _select_tools(self, state: OrchestratorState) -> OrchestratorState:
        """Filter selected tools against the tenant's allow-list."""
        allowed = set(state.request.tools_allowed or [])
        if allowed:
            state.tools_selected = [t for t in state.tools_selected if t in allowed]
        return state

    async def _verify_tools(self, state: OrchestratorState) -> OrchestratorState:
        """Run every selected tool through the deterministic verification gate."""
        spend_cap = (
            state.request.spend_cap_usd
            if state.request.spend_cap_usd is not None
            else self.default_spend_cap_usd
        )

        for tool_name in state.tools_selected:
            category = self.mcp.tool_category(tool_name)
            decision = await self.gate.verify(
                tool_name=tool_name,
                category=category,
                tenant_id=state.tenant_id,
                trace_id=state.trace_id,
                spend_cap_usd=spend_cap,
                require_hitl=state.request.require_hitl,
            )
            state.verification_decisions.append(decision)

            if decision.requires_hitl:
                state.approvals.append(
                    {
                        "tool": tool_name,
                        "state": ApprovalState.REQUIRES_HITL.value,
                        "reason": decision.reason,
                        "spend_capped_at_usd": decision.spend_capped_at_usd,
                    }
                )

        # Any failed verification blocks the run
        failed = [
            d
            for d in state.verification_decisions
            if d.result == VerificationResult.FAIL
        ]
        if failed:
            state.status = "blocked"
            state.error = "verification_failed: " + "; ".join(
                f"{d.tool_name}: {d.reason}" for d in failed
            )
        return state

    async def _route_after_verification(self, state: OrchestratorState) -> str:
        """Decide whether to execute, await HITL, or error."""
        if state.status == "blocked" or state.error:
            return "error"
        if any(
            a["state"] == ApprovalState.REQUIRES_HITL.value for a in state.approvals
        ):
            return "await_hitl"
        return "execute"

    async def _execute_tools(self, state: OrchestratorState) -> OrchestratorState:
        """Execute verified tools via the MCP server in order."""
        start = time.time()
        for tool_name in state.tools_selected:
            decision = next(
                (d for d in state.verification_decisions if d.tool_name == tool_name),
                None,
            )
            if decision is None or decision.result != VerificationResult.PASS:
                continue

            try:
                # Retrieve the arguments the LLM gateway proposed for this tool
                args = await self.gateway.propose_tool_arguments(
                    tool_name=tool_name,
                    prompt=state.prompt,
                    intent=state.intent,
                    tenant_id=state.tenant_id,
                    trace_id=state.trace_id,
                )

                result = await self.mcp.call_tool(
                    tool_name=tool_name,
                    arguments=args,
                    tenant_id=state.tenant_id,
                    trace_id=state.trace_id,
                    expected_schema=decision.__dict__.get("expected_schema"),
                )

                state.tool_results.append(
                    {
                        "tool": tool_name,
                        "result": result,
                        "latency_ms": (time.time() - start) * 1000,
                    }
                )
            except Exception as exc:  # noqa: BLE001
                state.tool_results.append(
                    {
                        "tool": tool_name,
                        "error": str(exc),
                    }
                )
                state.status = "partial_failure"

        state.latency_ms += (time.time() - start) * 1000
        return state

    async def _synthesize_output(self, state: OrchestratorState) -> OrchestratorState:
        """Ask the LLM gateway to synthesize tool results into a final answer."""
        start = time.time()
        try:
            synthesis = await self.gateway.synthesize(
                prompt=state.prompt,
                tool_results=state.tool_results,
                tenant_id=state.tenant_id,
                trace_id=state.trace_id,
            )
            state.final_output = synthesis.get("output", "")
            state.token_cost_usd = synthesis.get("token_cost_usd", 0.0)
            state.status = "completed"
        except Exception as exc:  # noqa: BLE001
            state.error = f"synthesis_failed: {exc}"
            state.status = "failed"
        state.latency_ms += (time.time() - start) * 1000
        return state

    async def _handle_error(self, state: OrchestratorState) -> OrchestratorState:
        """Terminal error node — record the error for audit."""
        state.status = state.status or "failed"
        return state

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    async def run(self, request: AgentRequest) -> AgentResponse:
        """Execute a full agent run deterministically."""

        request.trace_id = request.trace_id or self._new_trace_id()
        state = OrchestratorState(
            request=request,
            run_id=self._new_run_id(),
            trace_id=request.trace_id,
            tenant_id=request.tenant_id,
            prompt=request.prompt,
            started_at=time.time(),
        )

        final_state = await self.graph.ainvoke(state)

        # langgraph may return the state as a dict or as the Pydantic model;
        # handle both so the response is built regardless of return type.
        if isinstance(final_state, dict):
            fs = final_state
        else:
            fs = final_state.model_dump()

        def _field(name, default=None):
            return fs.get(name, getattr(state, name, default))

        verification_decisions = _field("verification_decisions", []) or []
        verification_results = []
        for d in verification_decisions:
            if isinstance(d, dict):
                result_val = d.get("result")
                result_str = (
                    result_val.value
                    if hasattr(result_val, "value")
                    else str(result_val)
                )
                verification_results.append(
                    {
                        "tool": d.get("tool_name"),
                        "result": result_str,
                        "requires_hitl": d.get("requires_hitl", False),
                        "reason": d.get("reason"),
                        "rbac_passed": d.get("rbac_passed", False),
                        "business_rules_passed": d.get("business_rules_passed", False),
                        "schema_valid": d.get("schema_valid", False),
                    }
                )
            else:
                verification_results.append(
                    {
                        "tool": d.tool_name,
                        "result": d.result.value,
                        "requires_hitl": d.requires_hitl,
                        "reason": d.reason,
                        "rbac_passed": d.rbac_passed,
                        "business_rules_passed": d.business_rules_passed,
                        "schema_valid": d.schema_valid,
                    }
                )

        return AgentResponse(
            run_id=_field("run_id"),
            tenant_id=_field("tenant_id"),
            trace_id=_field("trace_id"),
            status=_field("status"),
            final_output=_field("final_output"),
            tool_calls=_field("tool_results", []),
            approvals=_field("approvals", []),
            verification_results=verification_results,
            token_cost_usd=_field("token_cost_usd", 0.0),
            latency_ms=_field("latency_ms", 0.0),
            error=_field("error"),
        )

    @staticmethod
    def _new_trace_id() -> str:
        return hashlib.sha256(f"{time.time_ns()}".encode()).hexdigest()[:32]

    @staticmethod
    def _new_run_id() -> str:
        return hashlib.sha256(f"{time.time_ns()}-run".encode()).hexdigest()[:24]
