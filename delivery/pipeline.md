# 5-Step Execution Pipeline

Once a firm says "yes, send a proposal," run this pipeline:

| Step | Duration | Owner | Output |
|------|----------|-------|--------|
| 1. Vendor Onboarding & Security Questionnaire | Week 1–2 | Practice + Client InfoSec | Completed InfoSec spreadsheet; environment access confirmed |
| 2. Kickoff & Environment Handoff | Week 2 | Practice lead + Client PM | Slack/Teams, Jira/Linear, staging keys, SoW fixtures locked |
| 3. Milestone Delivery & Staging Gate | Per milestone | Practice engineering | Clean PR, CI green, OpenAPI spec, Loom walkthrough, eval pass |
| 4. Invoicing & International Settlement | On milestone | Practice finance | Commercial invoice (MSA #, SoW ID, Milestone #), SWIFT wire |
| 5. Expand to Phase 2 | At handover | Practice lead | Phase 2 roadmap ($40K–$100K+) under existing MSA |

### Step 3 Acceptance Gate — Objective Criteria

Before any milestone is "done," all of the following must pass:

- [ ] Schema validation ≥ 95% across 50 test payloads
- [ ] P95 routing latency < 2s
- [ ] Zero unauthorized write calls in eval suite
- [ ] 100% HITL gating on write/destructive tools
- [ ] Zero cross-tenant data leakage
- [ ] Eval suite passes in CI

### Step 4 Invoice Fields

```
From: [Your Registered Business Entity]
To: [Client / Prime Contractor]
Invoice #: [INV-YYYY-###]
MSA #: [MSA-YYYY-###]
SoW ID: [SOW-YYYY-###]
Milestone: [M1/M2/M3 or Phase gate #]
Amount: $[USD/EUR/GBP]
Due: NET 15 / NET 30
SWIFT / IBAN: [provided per invoice]
Account holder: [registered entity name]
GST / LUT: [if exporting from India]
```

### Step 5 Phase 2 Roadmap Template

| Phase | Scope | Price | Timeline |
|-------|-------|-------|----------|
| 2.1 | Multi-agent expansion (2–3 agents) | $15K–$25K | 4 weeks |
| 2.2 | Continuous eval monitoring | $10K–$15K | 3 weeks |
| 2.3 | Additional ERP connectors | $15K–$60K | 6–8 weeks |

Deliver this at the M3 / production handover call. Priced under the signed MSA — no new legal review.