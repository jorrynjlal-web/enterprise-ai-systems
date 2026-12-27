"""Pytest fixtures for the eval harness."""

import asyncio
from typing import Any

import pytest

from app.models import AgentRequest, ToolCategory, VerificationResult
from app.verification import VerificationGate
from app.orchestrator import AgentOrchestrator


class FakeMCPClient:
    """Deterministic stand-in for the MCP server in tests."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def tool_category(self, tool_name: str) -> str:
        destructive = {"record_delete", "account_close"}
        write = {"erp_write", "crm_update", "email_send"}
        if tool_name in destructive:
            return "destructive"
        if tool_name in write:
            return "write"
        return "read_only"

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        tenant_id: str,
        trace_id: str | None = None,
        expected_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "tool": tool_name,
                "arguments": arguments,
                "tenant_id": tenant_id,
                "trace_id": trace_id,
            }
        )
        return {"tool": tool_name, "tenant_id": tenant_id, "ok": True}

    async def close(self) -> None:
        return None


class FakeGatewayClient:
    """Deterministic stand-in for the model gateway in tests."""

    def __init__(self, inject_failure: bool = False) -> None:
        self.calls: list[dict[str, Any]] = []
        self.inject_failure = inject_failure

    async def health(self) -> dict[str, Any]:
        return {"status": "healthy"}

    async def classify_intent(
        self,
        prompt: str,
        tenant_id: str,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append({"method": "classify_intent", "prompt": prompt})
        if self.inject_failure:
            raise RuntimeError("gateway down")
        tools = []
        lower = prompt.lower()
        if "delete" in lower or "remove" in lower:
            tools = ["record_delete"]
        elif "write" in lower or "update" in lower or "send" in lower:
            tools = ["erp_write", "email_send"]
        elif "read" in lower or "search" in lower or "query" in lower:
            tools = ["qdrant_search", "erp_read"]
        else:
            tools = ["qdrant_search"]
        return {"intent": {"tools": tools}, "tools": tools}

    async def propose_tool_arguments(
        self,
        tool_name: str,
        prompt: str,
        intent: dict[str, Any],
        tenant_id: str,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append({"method": "propose_tool_arguments", "tool": tool_name})
        if self.inject_failure:
            raise RuntimeError("gateway down")
        return {"tenant_id": tenant_id, "namespace": tenant_id}

    async def synthesize(
        self,
        prompt: str,
        tool_results: list[dict[str, Any]],
        tenant_id: str,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append({"method": "synthesize", "tool_count": len(tool_results)})
        if self.inject_failure:
            raise RuntimeError("gateway down")
        return {"output": "synthesized answer", "token_cost_usd": 0.001}

    async def close(self) -> None:
        return None


@pytest.fixture
def mcp_client():
    return FakeMCPClient()


@pytest.fixture
def gateway_client():
    return FakeGatewayClient()


@pytest.fixture
def verification_gate():
    return VerificationGate(
        default_spend_cap_usd=500.0,
        daily_spend_cap_usd=5000.0,
        enable_rbac=True,
        enable_business_rules=True,
    )


@pytest.fixture
def orchestrator(mcp_client, gateway_client, verification_gate):
    return AgentOrchestrator(
        mcp_client=mcp_client,
        gateway_client=gateway_client,
        verification_gate=verification_gate,
        default_spend_cap_usd=500.0,
    )