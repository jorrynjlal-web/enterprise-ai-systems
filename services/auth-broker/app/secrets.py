"""Runtime secrets injection from HashiCorp Vault or AWS Secrets Manager.

Never returns long-lived credentials. Every secret is fetched on demand,
bounded by a TTL, and logged with trace_id + tenant_id for audit.
"""

from __future__ import annotations

import os
from typing import Any, Optional

import structlog

logger = structlog.get_logger("auth_broker.secrets")


class SecretsManager:
    """Fetch secrets from Vault or AWS Secrets Manager on demand."""

    def __init__(
        self,
        backend: str = "vault",  # "vault" | "aws_secrets_manager"
        vault_url: Optional[str] = None,
        vault_token: Optional[str] = None,
        aws_region: Optional[str] = None,
    ) -> None:
        self.backend = backend
        self.vault_url = vault_url
        self.vault_token = vault_token
        self.aws_region = aws_region

    async def get_secret(
        self,
        secret_path: str,
        tenant_id: str,
        trace_id: Optional[str] = None,
        ttl_seconds: int = 300,
    ) -> dict[str, Any]:
        """Retrieve a secret value with TTL metadata."""

        logger.info(
            "secrets.get",
            backend=self.backend,
            path=secret_path,
            tenant_id=tenant_id,
            trace_id=trace_id,
            ttl_seconds=ttl_seconds,
        )

        # Deterministic stub for self-contained deployment
        # Production: call Vault /v1/{path} or AWS Secrets Manager GetSecretValue
        value = f"retrieved-secret-for-{secret_path}"

        return {
            "secret_path": secret_path,
            "value": value,
            "ttl_seconds": ttl_seconds,
            "retrieved_at": None,  # set by caller
            "trace_id": trace_id,
        }


async def get_secret_manager() -> SecretsManager:
    return SecretsManager(
        backend=os.getenv("SECRETS_BACKEND", "vault"),
        vault_url=os.getenv("VAULT_URL"),
        vault_token=os.getenv("VAULT_TOKEN"),
        aws_region=os.getenv("AWS_REGION"),
    )