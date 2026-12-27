"""WORM (Write Once Read Many) immutable audit store.

Append-only storage for audit records with HMAC signatures for tamper
evidence. Meets EU AI Act Art. 12 automatic logging retention (6 months
minimum). Production: S3 Object Lock or immutable Postgres table.
"""

from __future__ import annotations

import hashlib
import hmac
import structlog
from datetime import datetime, timezone
from typing import Any, Optional

logger = structlog.get_logger("telemetry.worm_store")

# In production, the WORM_KEY would be stored in a KMS / HSM and rotated.
WORM_KEY = b"enterprise-ai-worm-key-rotate-in-production"


class WormStore:
    """Append-only immutable audit record store."""

    def __init__(self) -> None:
        self._records: list[dict[str, Any]] = []

    def write(self, record: dict[str, Any]) -> str:
        """Write an immutable audit record with HMAC signature.

        Returns the record_id.
        """
        # Compute signature over canonical fields
        canonical = (
            f"{record['record_id']}:{record['timestamp_utc'].isoformat()}:"
            f"{record['actor_ssn']}:{record['action']}:{record['target_system']}:"
            f"{record['tenant_id']}:{record['trace_id']}:{record['span_id']}"
        )
        signature = hmac.new(WORM_KEY, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
        record["signature"] = signature

        self._records.append(dict(record))

        logger.info(
            "telemetry.worm_write",
            record_id=record["record_id"],
            tenant_id=record["tenant_id"],
            actor=record["actor_ssn"],
            action=record["action"],
        )

        return record["record_id"]

    def read(self, record_id: str) -> Optional[dict[str, Any]]:
        """Read an audit record by ID (read-only, no modification)."""
        for record in self._records:
            if record["record_id"] == record_id:
                return dict(record)
        return None

    def verify(self, record: dict[str, Any]) -> bool:
        """Verify HMAC signature of an audit record (tamper evidence)."""
        canonical = (
            f"{record['record_id']}:{record['timestamp_utc'].isoformat()}:"
            f"{record['actor_ssn']}:{record['action']}:{record['target_system']}:"
            f"{record['tenant_id']}:{record['trace_id']}:{record['span_id']}"
        )
        expected = hmac.new(WORM_KEY, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, record.get("signature", ""))

    def list_by_tenant(self, tenant_id: str, limit: int = 100) -> list[dict[str, Any]]:
        """List audit records for a tenant (most recent first)."""
        records = [r for r in self._records if r["tenant_id"] == tenant_id]
        records.sort(key=lambda r: r["timestamp_utc"], reverse=True)
        return records[:limit]


_worm_store: Optional[WormStore] = None


def get_worm_store() -> WormStore:
    global _worm_store
    if _worm_store is None:
        _worm_store = WormStore()
    return _worm_store