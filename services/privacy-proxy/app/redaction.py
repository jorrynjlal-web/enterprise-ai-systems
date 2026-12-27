"""PII detection and redaction engine.

Scans prompts and outputs for personally identifiable information and
secrets (.env, SSH keys, tokens, credit cards, SSNs, email addresses,
phone numbers) before data leaves the client VPC.
"""

from __future__ import annotations

import re
from typing import Any

import structlog

logger = structlog.get_logger("privacy_proxy.redaction")

# PII detection patterns (deterministic, regex-based)
PII_PATTERNS = {
    "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    "ssn": r"\b\d{3}-?\d{2}-?\d{4}\b",
    "credit_card": r"\b(?:\d[ -]*?){13,16}\b",
    "phone": r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
    "api_key": r"(?i)(?:api[_-]?key|secret|token|password|passwd)\s*[:=]\s*[^\s]{8,}",
    "ssh_private_key": r"-----BEGIN (?:RSA |DSA |EC |OPENSSH )?PRIVATE KEY-----",
    "env_file": r"(?i)^(?:export\s+)?[A-Z_]+=.*$",
    "jwt": r"eyJ[a-zA-Z0-9_-]+\.eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+",
    "aws_access_key": r"\bAKIA[0-9A-Z]{16}\b",
}

REPLACEMENTS = {
    "email": "[REDACTED_EMAIL]",
    "ssn": "[REDACTED_SSN]",
    "credit_card": "[REDACTED_CC]",
    "phone": "[REDACTED_PHONE]",
    "api_key": "[REDACTED_SECRET]",
    "ssh_private_key": "[REDACTED_SSH_KEY]",
    "env_file": "[REDACTED_ENV_VAR]",
    "jwt": "[REDACTED_JWT]",
    "aws_access_key": "[REDACTED_AWS_KEY]",
}


class RedactionEngine:
    """Detects and redacts PII and secrets from text content."""

    def __init__(self, action: str = "mask") -> None:
        self.action = action

    def redact(self, content: str) -> dict[str, Any]:
        """Return redacted content and metadata on detections."""
        redacted = content
        detected_types: list[str] = []
        redactions_applied = 0

        for pii_type, pattern in PII_PATTERNS.items():
            matches = list(re.finditer(pattern, redacted, re.MULTILINE | re.IGNORECASE))
            if matches:
                detected_types.append(pii_type)
                redactions_applied += len(matches)
                replacement = REPLACEMENTS[pii_type]
                redacted = re.sub(
                    pattern, replacement, redacted, flags=re.MULTILINE | re.IGNORECASE
                )

        pii_detected = len(detected_types) > 0

        logger.info(
            "privacy.redaction",
            pii_detected=pii_detected,
            pii_types=detected_types,
            redactions_applied=redactions_applied,
        )

        return {
            "redacted_content": redacted,
            "pii_detected": pii_detected,
            "pii_types": detected_types,
            "redactions_applied": redactions_applied,
        }
