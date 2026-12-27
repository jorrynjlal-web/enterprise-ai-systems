# Statement of Work (SoW)

**SoW ID:** [SOW-YYYY-###]  
**MSA Reference:** [MSA-YYYY-###]  
**Effective Date:** [Date]  
**Parties:** [Your AI Systems Engineering Practice] ("Practice") and [Client] ("Client")  
**Engagement Model:** Fixed-milestone Statement of Work  
**Wedge Size:** $[10,000–25,000] / $[100,000+]

---

## 1. Purpose

Deploy a production-grade, self-contained AI orchestration reference module into Client's VPC or on-prem cluster. The module provides deterministic agent orchestration with MCP tool isolation, verification gates, private retrieval, and model-agnostic LLM routing — zero third-party data retention.

---

## 2. Scope In (Included)

| Item | Description |
|------|-------------|
| Orchestration Layer | FastAPI + LangGraph backend; deterministic intent routing; multi-agent state graph |
| Tool Isolation Layer | MCP server with read-only vs write/destructive separation; strict JSON schema validation |
| Verification Gate | RBAC, business rules, per-run and daily spend caps, HITL approval gates |
| Retrieval Layer | Containerized Qdrant; hybrid keyword + dense search; tenant namespace isolation |
| Model Gateway | Plug-and-play routing between Claude/OpenAI and Qwen/DeepSeek via Ollama/vLLM; daily spend caps |
| Deployment | Docker Compose and Helm chart; `.env.example`; zero hardcoded secrets |
| Observability | Structured JSON logs: trace_id, tenant_id, prompt hash, tool called, approval state, token cost, latency |
| Eval Harness | pytest suite with 20–50 edge-case payloads; pass/fail report for CI |
| Documentation | OpenAPI/Swagger specs, architecture README, runbook |

---

## 3. Scope Out (Excluded)

- Ongoing managed operations / 24x7 support (separate retainer);
- Modification of core ERP/CRM code (the module is an isolated sidecar);
- Training models on Client data;
- Storing Client PII outside Client's VPC/on-prem environment;
- Anything not explicitly listed in Scope In (triggers a Change Request).

---

## 4. Deterministic Acceptance Criteria

Acceptance is objective and pass/fail:

| Criterion | Target | Measurement |
|-----------|--------|-------------|
| Schema validation pass rate | ≥ 95% | Across 50 test payloads (malformed JSON, injection, schema drift) |
| P95 routing latency | < 2s | 95th percentile of agent run end-to-end latency |
| Unauthorized write calls | Zero | RBAC prevents all out-of-scope tool calls in eval suite |
| HITL gating | 100% of write/destructive tools | No write executes without explicit approval state |
| Tenant isolation | Zero cross-tenant leakage | Tenant A data never appears in Tenant B context |
| CI eval result | Pass | All 20–50 edge cases pass in CI |

**Acceptance test:** Client runs the eval suite against the staging deployment. All criteria must pass before the Staging Acceptance milestone is deemed complete.

---

## 5. Milestone & Payment Schedule

### Wedge: $10K–$25K

| Milestone | % of Fee | Due | Trigger |
|-----------|----------|-----|---------|
| M1 — SoW Signature | 40% | On signature | Countersigned SoW |
| M2 — Staging Acceptance | 40% | On test pass | All acceptance criteria pass in staging |
| M3 — Production Handover | 20% | On handover | Deployed to prod; runbook delivered |

### $100K+ Multi-Month

| Tranche | % of Fee | Cadence | Terms |
|---------|----------|---------|-------|
| Phase gate 1 | 25% | Month 1 | NET 30 |
| Phase gate 2 | 25% | Month 3 | NET 30 |
| Phase gate 3 | 25% | Month 6 | NET 30 |
| Phase gate 4 (handover) | 25% | Month 9 | NET 30 |

Invoices reference MSA number, SoW ID, and milestone number. SWIFT wire instructions provided per invoice.

---

## 6. Change Requests

Any work outside Scope In requires a written Change Request signed by both parties, specifying: added scope, fee adjustment, schedule impact, and revised acceptance criteria. No verbal changes are binding.

---

## 7. Data Handling & Security

- All processing occurs within Client's VPC/on-prem environment (Docker/Helm).
- Zero third-party data retention; no model training on Client data.
- Human-in-the-loop approval required for write/destructive tool calls.
- Audit logs retained per Client policy (default 90 days).

---

## 8. IP Handover

Upon full payment of each milestone, Client owns 100% of custom deliverables for that milestone. Practice Background IP is licensed as set out in the MSA.

---

## 9. Termination

Either party may terminate this SoW on **[15–30 days']** written notice. Practice is paid for completed milestones. Work in progress is invoiced pro rata unless terminated for cause.

---

## 10. Governing Law

As per the MSA: **[jurisdiction]**, courts of **[venue]**.

---

**IN WITNESS WHEREOF**, the Parties have executed this SoW.

| | Practice | Client |
|---|---|---|
| **Signature** | ______________________ | ______________________ |
| **Name** | ______________________ | ______________________ |
| **Title** | ______________________ | ______________________ |
| **Date** | ______________________ | ______________________ |

---

*Not legal advice. Have counsel review before execution.*