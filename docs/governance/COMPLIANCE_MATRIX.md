# Compliance Evidence Matrix

**Version:** 1.0  
**Last reviewed:** 2026-12-23  
**Purpose:** Maps every enterprise compliance mandate to the exact file/control in the build
that satisfies it. Used by auditors, InfoSec reviewers, and procurement teams to justify
the $67.5K–$810K Tier-2 investment.

---

## EU AI Act (Regulation 2024/1689)

| Article | Requirement | Exact File / Control | Evidence |
|---------|-------------|----------------------|----------|
| Art. 12 | Automatic logging (6-month minimum retention) | `services/telemetry/app/worm_store.py` + `services/telemetry/app/main.py` | WORM append-only store with HMAC signatures; 6-month retention |
| Art. 14 | Human oversight / override queue | `services/orchestrator/app/policy_engine.py` (Levels 1–3 + HITL defer) + `services/mcp-server/server.py` (pending_hitl) | Policy engine evaluation logs + HITL exception queue |
| Art. 15 | Accuracy, robustness, cybersecurity | `services/orchestrator/tests/test_edge_cases.py` (18 edge cases) + `services/privacy-proxy/app/redaction.py` (PII masking) | Eval suite: 18/18 pass; PII redaction engine |
| Art. 50 | AI disclosure / transparency metadata | `services/telemetry/app/main.py` (span attributes: actor, action, context) + `AGENTS.md` (operating rules) | Every span carries `actor_ssn`, `business_context`, `human_override` |

---

## SOC 2 Type II (Trust Services Criteria)

| Criterion | Requirement | Exact File / Control | Evidence |
|-----------|-------------|----------------------|----------|
| CC6.1 | Logical access controls | `services/auth-broker/app/main.py` (SSO + scoped tokens) + `services/orchestrator/app/verification.py` (RBAC) | Short-lived tokens (15-min TTL); RBAC roles: analyst/operator/admin |
| CC6.2 | Authentication | `services/auth-broker/app/sso.py` (Okta / Azure AD / Entra ID / SAML / OIDC) | IdP token validation + role-to-scope mapping |
| CC7.1 | Anomaly monitoring | `services/telemetry/app/tracer.py` (OTel GenAI spans) + `services/telemetry/app/worm_store.py` | Every agent/tool/MCP call traced; immutable audit records |
| CC7.2 | Incident response | `docs/governance/INCIDENT_RUNBOOK.md` (kill agent, revoke creds, freeze tenant) | Phase 1 containment under 5 minutes |

---

## ISO/IEC 27001:2022 (Annex A Controls)

| Control | Requirement | Exact File / Control | Evidence |
|---------|-------------|----------------------|----------|
| A.8.2 | Privileged access rights | `services/auth-broker/app/models.py` (TokenScope enum) + `services/orchestrator/app/verification.py` (RBAC matrix) | Four scopes: read_only/write/destructive/admin |
| A.8.3 | Information access restriction | `services/gateway/app/main.py` (`_enforce_acl`) + `services/qdrant/config/production.yaml` (tenant_<id> namespaces) | Per-user ACL filtering; cross-tenant denied |
| A.8.8 | Vulnerability management | `.github/workflows/release-verify.yml` (pip-audit + trivy + SBOM) | Weekly CVE scan; SBOM on every release |
| A.8.15 | Logging | `services/telemetry/app/main.py` (OTel spans) + `services/orchestrator/app/logging.py` (structured JSON) | trace_id, tenant_id, prompt_hash, tool_called, approval_state, cost, latency |
| A.8.16 | Monitoring | `services/telemetry/app/worm_store.py` (6-month WORM retention) | Tamper-evident HMAC signatures; append-only |

---

## GDPR / Data Residency

| Requirement | Exact File / Control | Evidence |
|-------------|----------------------|----------|
| Right to erasure (Art. 17) | `services/privacy-proxy/app/erasure.py` + `services/privacy-proxy/app/main.py` (`DELETE /v1/tenants/{tenant_id}/subjects/{subject_id}`) | Cascading deletion across Qdrant/Redis/transcripts; verifiable receipt with timestamp + HMAC |
| PII redaction | `services/privacy-proxy/app/redaction.py` (email, SSN, CC, phone, API keys, SSH keys, JWT, AWS keys) | 8 PII pattern detectors; masking/redaction/hash/block actions |
| Data residency (Art. 48-49) | `services/gateway/app/main.py` (`_select_provider` with EU pinning) | EU tenants pinned to private Ollama/vLLM; zero third-party retention |
| DPA / subprocessor pinning | `services/gateway/app/main.py` (residency_region header) + `legal/MSA.md` (no third-party data retention) | Region-pinned routing; zero third-party data retention clause |

---

## How to Use This Matrix

1. **Auditor review:** Provide this matrix plus the referenced files as evidence.
2. **InfoSec questionnaire:** Answer each question by citing the corresponding file/control.
3. **Procurement gate:** Attach to RFP responses to demonstrate $67.5K–$810K Tier-2 value.
4. **Annual attestation:** Re-validate each control against the deployed Helm release in prod.