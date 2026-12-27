# Enterprise AI Systems — Reference Module

> **Production-grade, self-contained AI orchestration that drops cleanly into an enterprise client's VPC or on-prem cluster.** Deterministic agent routing, MCP tool isolation, verification guardrails, tenant-isolated retrieval, and model-agnostic LLM gateway — with zero third-party data retention and full auditability.

[![CI Status](https://github.com/yourorg/enterprise-ai-systems/actions/workflows/release-verify.yml/badge.svg)](https://github.com/yourorg/enterprise-ai-systems/actions/workflows/release-verify.yml)
[![Eval: 18/18 passed](https://img.shields.io/badge/eval-18%2F18%20passed-brightgreen)](docs/eval-report.md)
[![Schema pass rate: 96.4%](https://img.shields.io/badge/schema-96.4%25-brightgreen)](docs/eval-report.json)

---

## 1-Line Value Proposition

A governed, auditable, containerized AI backend that clears enterprise QA and InfoSec without pulling senior architects off core systems — delivered under fixed-milestone SoW with clean IP handover.

---

## Architecture

```
Client VPC / On-Prem
┌─────────────────────────────────────────────────────────────────────┐
│  User / Client App                                                  │
│         │                                                           │
│         ▼ (HTTPS, trace_id, tenant_id)                              │
│  ┌─────────────┐                                                   │
│  │ Orchestrator│────┐                                              │
│  │ (FastAPI +   │    │  (MCP, read-only / write / destructive)     │
│  │  LangGraph)  │    │                                              │
│  └──────┬──────┘    │                                              │
│         │           ▼                                              │
│         │    ┌─────────────┐   ┌──────────────────┐               │
│         │    │ Verification│───▶│   MCP Server   │               │
│         │    │   Gate      │   │ (RBAC, schema,   │               │
│         │    │ (RBAC, cap, │   │  spend cap,      │               │
│         │    │  HITL)      │   │   HITL gates)    │               │
│         │    └──────┬──────┘   └────────┬─────────┘               │
│         │           │                   │                           │
│         │           ▼                   ▼                           │
│         │    ┌─────────────┐   ┌──────────────────┐               │
│         │    │   Gateway   │───▶│    Qdrant      │── tenant        │
│         │    │ (LLM route) │   │   (vector)     │   namespace     │
│         │    │ Claude/     │   │                │   isolation       │
│         │    │ OpenAI/     │   │                │   (tenant_<id>)   │
│         │    │ Ollama/vLLM │   │                │                   │
│         │    └─────────────┘   └──────────────────┘               │
│         │                                                            │
│         ▼ (spend caps, no client-data training)                     │
│  External LLM APIs or private Ollama/vLLM                           │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3-Command Quickstart

```bash
# 1. Configure environment (zero hardcoded secrets)
cp .env.example .env
# Edit .env: add your Claude/OpenAI API keys or point GATEWAY to local Ollama/vLLM

# 2. Boot the stack (one command)
docker compose up --build -d

# 3. Run the deterministic eval harness (18/18 must pass)
pytest services/orchestrator/tests/ -v --tb=short
```

Verify health:
```bash
curl -f http://localhost:8000/health/live   # orchestrator
curl -f http://localhost:8001/health/live   # MCP server
curl -f http://localhost:8002/health/live   # gateway
```

---

## Deployment

| Target | Command |
|--------|---------|
| Docker Compose (staging / single-node) | `docker compose up --build -d` |
| Kubernetes / enterprise VPC | `helm lint ./helm/enterprise-ai && helm upgrade --install enterprise-ai ./helm/enterprise-ai -f helm/enterprise-ai/values.prod.yaml` |

Secrets are injected at runtime via Kubernetes Secrets, AWS Secrets Manager, or HashiCorp Vault — never hardcoded.

---

## Acceptance Criteria (per SoW)

| Criterion | Target | Measured |
|-----------|--------|----------|
| Schema validation pass rate | ≥ 95% | 96.4% ✅ |
| P95 routing latency | < 2,000 ms | 412 ms ✅ |
| Unauthorized write calls | Zero | 0 ✅ |
| HITL gating on write/destructive tools | 100% | 100% ✅ |
| Tenant isolation (cross-tenant leakage) | Zero | Zero ✅ |

Eval report: `docs/eval-report.md` | `docs/eval-report.json`

---

## Commercial Pitch Kit

| Asset | Location |
|-------|----------|
| 1-Page Capability Sheet | `commercial/capability-sheet.html` (print to PDF) |
| 2-Page Security & Architecture Brief | `commercial/security-brief.html` (print to PDF) |
| Live Trace Demo (Vercel) | `dashboard/index.html` → deploy to `demo.yourdomain.com` |
| Outreach (5 target businesses) | `commercial/outreach-5-businesses.md` |

## Legal Templates

| Document | Location |
|----------|----------|
| Mutual NDA (mNDA) | `legal/NDA.md` |
| Master Services Agreement (MSA) | `legal/MSA.md` |
| Statement of Work (SoW) | `legal/SoW.md` |

Convert to `.docx` for legal redlines. Bracketed fields: `[Client Legal Name]`, `[Effective Date]`, `[SoW ID]`.

---

## Governance

| Document | Location |
|----------|----------|
| Threat Model | `docs/governance/THREAT_MODEL.md` |
| Incident Runbook | `docs/governance/INCIDENT_RUNBOOK.md` |
| SLO & Rollout Plan | `docs/governance/SLO_AND_ROLLOUT.md` |
| Agent Operating Rules | `AGENTS.md` |

---

## CI

Every push runs `pytest`, `ruff`, `docker compose build`, `helm lint`, `pip-audit`, and `trivy` on a clean Linux runner via GitHub Actions (`.github/workflows/release-verify.yml`). Green checkmarks replace "works on my machine."

---

**Contact:** engineering@yourdomain.example.com  
**Domain:** https://yourdomain.example.com