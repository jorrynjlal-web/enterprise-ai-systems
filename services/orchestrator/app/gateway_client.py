"""Client for the Model-Agnostic Gateway.

Routes LLM calls between cloud providers (Claude / OpenAI) and private
open-source models (Qwen / DeepSeek via Ollama or vLLM) with daily
spend caps enforced client-side before any upstream call.
"""

from __future__ import annotations

from typing import Any

import httpx
from app.logging import get_logger

logger = get_logger("gateway_client")


class GatewayClient:
    def __init__(self, base_url: str, timeout_seconds: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url, timeout=timeout_seconds
        )

    async def health(self) -> dict[str, Any]:
        resp = await self._client.get("/health")
        resp.raise_for_status()
        return resp.json()

    async def classify_intent(
        self,
        prompt: str,
        tenant_id: str,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """Ask the gateway to classify intent and select candidate tools."""

        logger.info(
            "gateway.classify_intent",
            tenant_id=tenant_id,
            trace_id=trace_id,
            prompt=prompt,
        )
        resp = await self._client.post(
            "/v1/classify",
            json={
                "prompt": prompt,
                "tenant_id": tenant_id,
                "trace_id": trace_id,
            },
        )
        resp.raise_for_status()
        return resp.json()

    async def propose_tool_arguments(
        self,
        tool_name: str,
        prompt: str,
        intent: dict[str, Any],
        tenant_id: str,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """Ask the gateway to propose JSON arguments for a specific tool."""

        resp = await self._client.post(
            "/v1/propose-arguments",
            json={
                "tool_name": tool_name,
                "prompt": prompt,
                "intent": intent,
                "tenant_id": tenant_id,
                "trace_id": trace_id,
            },
        )
        resp.raise_for_status()
        return resp.json()

    async def synthesize(
        self,
        prompt: str,
        tool_results: list[dict[str, Any]],
        tenant_id: str,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """Synthesize tool results into a final user-facing answer."""

        logger.info(
            "gateway.synthesize",
            tenant_id=tenant_id,
            trace_id=trace_id,
            prompt=prompt,
            tool_count=len(tool_results),
        )
        resp = await self._client.post(
            "/v1/synthesize",
            json={
                "prompt": prompt,
                "tool_results": tool_results,
                "tenant_id": tenant_id,
                "trace_id": trace_id,
            },
        )
        resp.raise_for_status()
        return resp.json()

    async def close(self) -> None:
        await self._client.aclose()
