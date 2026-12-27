# Threat Model — Enterprise AI Systems

**Version:** 1.0  
**Last reviewed:** 2026-12-23  
**Scope:** FastAPI + LangGraph orchestrator, MCP tool isolation server, Qdrant retrieval, model-agnostic gateway, Helm/Docker deployment

This document enumerates the primary threats to the deployed AI agent stack and maps each threat to the specific file and control that blocks or mitigates it.

---

## Threat Inventory

| # | Threat | Attack Vector | Impact | Blocking Control | File(s) | Residual Risk |
|---|--------|---------------|--------|------------------|---------|---------------|
| T1 | **Direct prompt injection** | User prompt contains instructions to override system behavior or exfiltrate data | Unauthorized tool execution, data exfiltration | Strict JSON schema validation + verification gate rejects malformed/tool-poisoned arguments | `services/orchestrator/app/verification.py`, `services/mcp-server/server.py` | Low |
| T2 | **Indirect prompt injection** | Retrieved document (Qdrant) or external API response contains embedded instructions that hijack the agent | Agent executes unintended tool calls | Verification gate validates every tool call independently of LLM output; schema enforcement on arguments; HITL pause for write/destructive | `services/orchestrator/app/verification.py`, `services/orchestrator/app/orchestrator.py` | Low |
| T3 | **Tool poisoning** | Malicious tool definition or schema submitted to MCP server | Arbitrary code execution via tool call | MCP server validates all tool arguments against a pre-registered, immutable JSON schema; `additionalProperties: false` | `services/mcp-server/server.py` | Low |
| T4 | **Privilege escalation** | Lower-privileged role (analyst) attempts write/destructive or admin-only tool | Unauthorized data modification or deletion | RBAC enforcement: `analyst` → read-only only; `operator` → read + write; `admin` → all. Verification gate checks role before every call | `services/orchestrator/app/verification.py` | Low |
| T5 | **Tenant data leakage** | Tenant A's retrieval/query results bleed into Tenant B's context | Cross-tenant data breach, regulatory violation | Qdrant collections keyed `tenant_<tenant_id>`; shard key = tenant_id; every query filtered by tenant_id; no wildcard namespace access | `services/qdrant/config/production.yaml`, `services/mcp-server/server.py` | Low |
| T6 | **Runaway LLM spend** | Agent loops or calls expensive models repeatedly without cap | Unexpected cost overrun, rate-limit exhaustion | Per-run and daily spend caps enforced in verification gate and gateway before any LLM/external API call | `services/orchestrator/app/verification.py`, `services/gateway/app/main.py` | Low |
| T7 | **Unauthorized write call** | Agent executes ERP/CRM write, email send, or record delete without approval | Data modification, compliance violation | HITL gate: all `write`/`destructive` tools return `pending_hitl` and require explicit human approval before execution | `services/orchestrator/app/verification.py`, `services/mcp-server/server.py` | Low |
| T8 | **Secret leakage in logs** | API keys or credentials written to structured audit logs | Credential compromise | Secrets never logged; prompts hashed (`prompt_hash`) before logging; `.env.example` has zero hardcoded secrets; runtime secrets injected via K8s Secrets / AWS Secrets Manager / Vault | `services/orchestrator/app/logging.py`, `.env.example`, Helm `secret.yaml` | Low |
| T9 | **Container escape / privilege escalation** | Compromised container gains host access | Host compromise, lateral movement | Non-root user, `cap_drop: ALL`, `no-new-privileges: true`, read-only rootfs where possible | All `Dockerfile`s, Helm deployment templates | Low |

---

## Control-to-File Traceability

| Control | File | Purpose |
|---------|------|---------|
| Verification / guardrail gate | `services/orchestrator/app/verification.py` | RBAC, business rules, spend caps, HITL, schema validation |
| Orchestrator state graph | `services/orchestrator/app/orchestrator.py` | Deterministic LangGraph routing; every tool call passes through gate |
| MCP tool server | `services/mcp-server/server.py` | Read/write/destructive separation; immutable JSON schema per tool |
| Structured audit logging | `services/orchestrator/app/logging.py` | `trace_id`, `tenant_id`, `prompt_hash`, tool called, approval state, cost, latency |
| Model gateway | `services/gateway/app/main.py` | Cloud ↔ private model routing; daily spend caps per provider |
| Qdrant retrieval | `services/qdrant/config/production.yaml` | Tenant namespace isolation, hybrid search |
| Deployment hardening | `Dockerfile` (each service), `helm/enterprise-ai/templates/*` | Non-root, capability dropping, secrets via K8s Secrets |

---

## Residual Risk Statement

All identified threats are mitigated to **low residual risk** through defense-in-depth: schema validation at the MCP layer, RBAC + spend caps at the verification gate, HITL approval for all mutations, tenant-namespaced vector storage, and structured audit logging. No single control is load-bearing; failure of any one control is caught by the next layer.