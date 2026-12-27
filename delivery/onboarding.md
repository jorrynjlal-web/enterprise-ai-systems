# Vendor Onboarding & Delivery Pipeline

## Week 1–2: Security Questionnaire & Environment Handoff

### InfoSec Questionnaire (30–100 questions)

Answer transparently. The correct posture is: **we never hold production client PII.**

| Question area | Standard answer |
|---------------|-----------------|
| Where do you work? | Strictly inside the client's GitHub/GitLab repo, staging cloud/VPC, and their secrets manager |
| Do you hold production customer PII? | No. All processing runs in the client's VPC/on-prem cluster via Docker/Helm |
| Where are secrets stored? | Client's secrets manager (K8s secrets, sealed-secrets, AWS Secrets Manager, etc.). Never on local machines |
| Do you train models on client data? | No |
| Where are audit logs stored? | Client's log sink (Loki / Elasticsearch / Splunk); structured JSON with trace_id, tenant_id |
| Data retention? | Per client policy; default 90 days; tenant namespace isolation prevents cross-tenant access |
| Encryption? | TLS 1.2+ in transit; encrypted volumes at rest |

### Kickoff & Environment Handoff (Week 2)

Lock down before any code is written:

- [ ] Slack / Teams channel (shared, named per project)
- [ ] Jira / Linear board (access for both parties)
- [ ] Staging API keys and credentials (client-provided, via secrets manager)
- [ ] Exact SoW acceptance test fixtures (50 edge-case payloads)
- [ ] Deployment target: client VPC namespace or on-prem cluster
- [ ] Rollback plan and production cutover window

---

## Milestone Delivery & Staging Gate

Each milestone ships as a clean PR:

- [ ] CI green (lint + test + eval suite)
- [ ] OpenAPI / Swagger spec committed
- [ ] Architecture README updated
- [ ] 5-minute Loom walkthrough demonstrating every acceptance criterion passing
- [ ] Eval report: pass/fail across 20–50 edge cases
- [ ] Staging acceptance test pass (client signs off)

Do not push to production until the staging gate is signed.

---

## Invoicing & International Settlement (From India)

Issue a formal commercial invoice referencing:

- MSA number
- SoW ID
- Milestone #
- SWIFT / Wire instructions (IBAN, SWIFT code, account holder name matching your registered business entity)

Keep ready:

- [ ] GST registration (LUT for zero-rated export of services)
- [ ] Clean business bank account (inbound USD/EUR/GBP SWIFT wires)
- [ ] FIRC / e-FIRA compliance documentation

---

## Expand From Wedge to $100K+

During the handover call of your first $10K–$25K slice, deliver a short **Phase 2 Roadmap**:

- Multi-agent expansion
- Eval monitoring (continuous, not one-off)
- Additional ERP connectors (SAP, NetSuite, Dynamics, Salesforce)

Price at $40K–$100K+ under the **already-signed MSA** — no new legal review required.

---

## Delivery Checklist (Per Milestone)

- [ ] Code reviewed, CI green
- [ ] Eval suite passes (95%+ schema, <2s P95, zero unauthorized writes)
- [ ] OpenAPI spec committed
- [ ] Architecture README current
- [ ] Loom walkthrough recorded
- [ ] Invoice issued (MSA #, SoW ID, Milestone #)
- [ ] Client acceptance sign-off on staging gate
- [ ] Phase 2 roadmap presented at handover