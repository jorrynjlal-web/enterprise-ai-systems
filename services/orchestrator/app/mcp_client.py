"""Client for the MCP Tool Isolation Layer.

Read-only tools can be invoked directly. Write and destructive tools
are always routed through the verification gate first (see
app/verification.py). This client never performs side effects on its
own — it is a thin transport wrapper over HTTP to the MCP server.
"""

from __future__ import annotations

from typing import Any

import httpx
from app.logging import get_logger

logger = get_logger("mcp_client")


class MCPClient:
    def __init__(self, base_url: str, timeout_seconds: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url, timeout=timeout_seconds
        )

    async def health(self) -> dict[str, Any]:
        resp = await self._client.get("/health")
        resp.raise_for_status()
        return resp.json()

    def tool_category(self, tool_name: str) -> str:
        """Return the MCP category for a tool (read_only / write / destructive).

        In production this is loaded from the MCP server's capability
        manifest. Here we map known enterprise tools conservatively.
        """
        destructive = {"record_delete", "account_close", "data_purge"}
        write = {"erp_write", "crm_update", "email_send", "invoice_issue"}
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
        """Invoke a tool on the MCP server with tenant isolation headers."""

        headers = {
            "X-Tenant-ID": tenant_id,
            "X-Tool-Name": tool_name,
        }
        if trace_id:
            headers["X-Trace-ID"] = trace_id

        payload = {
            "tool": tool_name,
            "arguments": arguments,
            "tenant_id": tenant_id,
            "expected_schema": expected_schema,
        }

        logger.info(
            "mcp.call_tool",
            tool=tool_name,
            tenant_id=tenant_id,
            trace_id=trace_id,
            prompt=arguments.get("prompt") if isinstance(arguments, dict) else None,
        )

        resp = await self._client.post("/tools/call", json=payload, headers=headers)
        if resp.status_code >= 400:
            logger.error(
                "mcp.call_tool_failed",
                tool=tool_name,
                status_code=resp.status_code,
                tenant_id=tenant_id,
                trace_id=trace_id,
            )
            resp.raise_for_status()

        result = resp.json()
        logger.info(
            "mcp.call_tool_ok",
            tool=tool_name,
            tenant_id=tenant_id,
            trace_id=trace_id,
        )
        return result

    async def close(self) -> None:
        await self._client.aclose()
