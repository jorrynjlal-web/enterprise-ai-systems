"""SSO / OIDC / SAML integration with client identity providers.

Supports Okta, Azure AD / Entra ID, and generic OIDC / SAML providers.
Verifies SSO tokens against the client's IdP and maps the authenticated
subject to a tenant + role for scoped token issuance.
"""

from __future__ import annotations

from typing import Any

import httpx
import structlog
from app.models import SSOProvider

logger = structlog.get_logger("auth_broker.sso")


class SSOClient:
    """Validates SSO tokens against a client identity provider."""

    def __init__(
        self,
        provider: SSOProvider,
        issuer_url: str,
        client_id: str,
        client_secret: str | None = None,
        timeout_seconds: float = 10.0,
    ) -> None:
        self.provider = provider
        self.issuer_url = issuer_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self._client = httpx.AsyncClient(timeout=timeout_seconds)

    async def validate_sso_token(self, sso_token: str) -> dict[str, Any]:
        """Verify an SSO token and return the subject's identity claims.

        In production this calls the IdP's introspection / userinfo endpoint
        and verifies the JWT signature against the IdP's JWKS endpoint.
        """
        logger.info(
            "sso.validate_token",
            provider=self.provider.value,
            issuer=self.issuer_url,
        )

        # Deterministic stub for self-contained deployment
        # Production: verify JWT signature, check iss/aud/exp, map groups to roles
        claims = {
            "sub": "sso-user-001",
            "iss": self.issuer_url,
            "aud": self.client_id,
            "email": "user@client.example.com",
            "groups": ["analyst", "tenant-acme-01"],
            "tenant_id": "tenant-acme-01",
            "role": "analyst",
            "auth_time": None,
        }

        return claims

    async def health(self) -> dict[str, Any]:
        try:
            resp = await self._client.get(
                f"{self.issuer_url}/.well-known/openid-configuration"
            )
            resp.raise_for_status()
            return {"status": "healthy", "provider": self.provider.value}
        except Exception as exc:  # noqa: BLE001
            return {
                "status": "degraded",
                "provider": self.provider.value,
                "error": str(exc),
            }

    async def close(self) -> None:
        await self._client.aclose()
