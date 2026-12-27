# Agent Operating Rules — Enterprise AI Systems

**Machine-readable rules for any AI agent operating in this repository.**  
**Version:** 1.0  
**Last reviewed:** 2026-12-23

These rules define what an agent may read, what must pause for human approval, and what it may never execute. They are enforced by the repository's verification gate (`services/orchestrator/app/verification.py`) and MCP tool isolation layer (`services/mcp-server/server.py`).

---

## 1. What the Agent May Read (read-only, no approval)

| Resource | Tool | File(s) |
|----------|------|---------|
| Vector search (tenant-namespaced) | `qdrant_search` | `services/mcp-server/server.py` |
| Document retrieval | `document_retrieve` | `services/mcp-server/server.py` |
| ERP read endpoints | `erp_read` | `services/mcp-server/server.py` |
| SSO / OIDC token validation | `auth-broker` | `services/auth-broker/app/sso.py` |
| Secret retrieval (time-bound) | `secrets.get` | `services/auth-broker/app/secrets.py` |
| Own source code (read) | — | Any `*.py`, `*.md`, `*.yaml`, `*.yml` in repo |

**Rule:** Read-only tools never require HITL approval. Tenant ID must be included in every call; cross-tenant queries are rejected.

---

## 2. What Must Pause for Human Approval (HITL gate)

| Resource | Tool | Approval Required | File(s) |
|----------|------|-------------------|---------|
| ERP write | `erp_write` | Yes — human approves before execution | `services/mcp-server/server.py` |
| CRM update | `crm_update` | Yes | `services/mcp-server/server.py` |
| Email send | `email_send` | Yes | `services/mcp-server/server.py` |
| Record delete | `record_delete` | Yes — requires `confirm_delete: true` | `services/mcp-server/server.py` |
| Account close | `account_close` | Yes — requires `confirm_close: true` | `services/mcp-server/server.py` |

**Rule:** Any `write` or `destructive` tool returns `pending_hitl` from the MCP server and must receive explicit human approval (`approval_state: APPROVED_AUTO` or `PENDING_HITL` resolved by a human) before the side effect is committed. No write executes on agent initiative alone.

---

## 3. What the Agent May Never Execute

| Forbidden Action | Reason | Enforced By |
|------------------|--------|-------------|
| Modify core ERP/CRM source code | Isolated sidecar architecture; no core modification | `legal/SoW.md` (scope out) |
| Train or fine-tune models on client data | Zero third-party data retention; client IP | `commercial/security-brief.html` |
| Store client PII outside the client VPC | Data residency | `services/qdrant/config/production.yaml` |
| Execute write/destructive tools without HITL | Unauthorized data modification | `services/orchestrator/app/verification.py` |
| Exceed per-run or daily spend caps | Cost control | `services/orchestrator/app/verification.py`, `services/gateway/app/main.py` |
| Access another tenant's namespace | Cross-tenant data leakage | Qdrant `tenant_<tenant_id>` isolation + gateway ACL enforcement |
| Hardcode secrets in source | Credential leakage | `.env.example`, Helm `secret.yaml` |
| Bypass the verification gate | All external API/ERP calls route through gate | `services/orchestrator/app/orchestrator.py` |
| Bypass PII redaction / privacy proxy | PII leakage outside client VPC | `services/privacy-proxy/app/main.py` |
| Bypass SSO / short-lived credentials | Unauthenticated agent access | `services/auth-broker/app/main.py` |
| Bypass WORM audit store | Tamperable audit trail | `services/telemetry/app/worm_store.py` |
| Exceed autonomy level policy | Unauthorized autonomous write | `services/orchestrator/app/policy_engine.py` |

---

## 4. Operating Constraints

- **Spend:** Per-run cap USD 500 (default), daily cap USD 5,000 per tenant. Over-cap calls return `FAIL` from the verification gate.
- **Latency SLO:** P95 routing latency < 2,000 ms. Runs exceeding this are flagged in audit logs.
- **Audit:** Every action emits structured JSON with `trace_id`, `tenant_id`, `prompt_hash`, `tool_called`, `approval_state`, `token_cost_usd`, `latency_ms`. Logs are retained 90 days (configurable).
- **Rollback:** If any SLO breaches, scale orchestrator to 0 (`kubectl scale deployment ... --replicas=0`) and revert the Helm release.

---

## 5. Enforcement

These rules are not advisory. They are enforced by:
1. The MCP server's schema validation (read/write/destructive separation)
2. The verification gate (RBAC, spend caps, HITL, schema)
3. The Auth Broker (SSO + short-lived scoped tokens + secrets injection)
4. The Privacy Proxy (PII redaction + GDPR erasure)
5. The Policy Engine (4-level autonomy + exception queue)
6. Telemetry + WORM audit store (OTel GenAI spans + 6-month immutable retention)
7. CI eval suite (`pytest services/orchestrator/tests/`) — 18/18 must pass before any merge
8. Helm deployment hardening (non-root, `cap_drop: ALL`)
9. Gateway residency routing + ACL enforcement (per-user Qdrant filtering)

Any proposed change that weakens a control above must be reviewed as a security change and re-validated against the full eval suite before merge.