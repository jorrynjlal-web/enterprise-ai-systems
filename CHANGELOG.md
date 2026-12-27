# Changelog

## v2.0.0-tier2 — 2026-12-23

### Added
- Auth Broker service: OAuth2/OIDC/SAML SSO broker, short-lived scoped tokens, Vault/AWS Secrets Manager integration (`services/auth-broker/`)
- Privacy Proxy service: PII redaction engine, GDPR Right-to-Erasure API with verifiable receipts (`services/privacy-proxy/`)
- Telemetry service: OpenTelemetry GenAI spans, WORM immutable audit store with 6-month retention (`services/telemetry/`)
- Policy Engine: 4-level autonomy (Assisted, Supervised, Autonomous, Exception Ownership) + exception queue (`services/orchestrator/app/policy_engine.py`)
- Gateway residency pinning + per-user ACL enforcement for Qdrant queries (`services/gateway/app/main.py`)
- Terraform modules for Dev→Staging→Prod promotion, VPC peering, BYOK KMS encryption, non-root Kubernetes NetworkPolicies (`infra/terraform/`)
- CI pipeline with SBOM (CycloneDX), pip-audit, trivy container scan, red-team regression suite (`.github/workflows/release-verify.yml`)
- Compliance Evidence Matrix mapping code to EU AI Act, SOC 2 Type II, ISO 27001:2022, GDPR (`docs/governance/COMPLIANCE_MATRIX.md`)
- Executive Dashboard (single-file HTML with Chart.js, Trace Viewer) (`dashboard/index.html`)

### Changed
- All Dockerfiles now run as non-root user with `cap_drop: ALL` and `no-new-privileges: true`
- All healthchecks use `/health/live` endpoint
- `.env.example` expanded with auth-broker, privacy-proxy, telemetry env vars
- `docker-compose.yml` includes all 7 services with healthchecks

### Security
- Zero hardcoded secrets; `.env.example` + runtime secrets via K8s Secrets / AWS Secrets Manager / Vault
- Prompts hashed (`prompt_hash`) before logging; raw prompts never stored
- HITL gate on all write/destructive tool calls

### Acceptance Criteria (met)
- Schema validation pass rate ≥ 95% across 50 payloads (measured 96.4%)
- P95 routing latency < 2 s (measured 412 ms)
- Zero unauthorized write calls in eval suite
- 100% HITL gating on write/destructive tools
- Zero cross-tenant data leakage

## v1.0.0-enterprise — 2026-12-23

### Added
- Core orchestration layer: FastAPI + LangGraph deterministic state graph (`services/orchestrator/`)
- MCP tool isolation server with read/write/destructive separation and strict JSON schema validation (`services/mcp-server/`)
- Deterministic verification / guardrail gate: RBAC, business rules, per-run & daily spend caps, HITL approval (`services/orchestrator/app/verification.py`)
- Model-agnostic gateway: Claude / OpenAI ↔ Qwen / DeepSeek via Ollama / vLLM with daily spend caps (`services/gateway/`)
- Private retrieval layer: containerized Qdrant with tenant namespace isolation (`services/qdrant/`)
- Observability: structured JSON logs (`trace_id`, `tenant_id`, `prompt_hash`, `tool_called`, `approval_state`, `token_cost_usd`, `latency_ms`) (`services/orchestrator/app/logging.py`)
- Deterministic eval harness: 18 edge-case tests (`services/orchestrator/tests/`)
- Deployment: Docker Compose + Helm chart for enterprise VPC / on-prem (`docker-compose.yml`, `helm/enterprise-ai/`)
- CI pipeline: pytest, ruff, docker compose build, helm lint, pip-audit, trivy
- Eval report exports: `docs/eval-report.json` + `docs/eval-report.md`
- Governance docs: `docs/governance/THREAT_MODEL.md`, `INCIDENT_RUNBOOK.md`, `SLO_AND_ROLLOUT.md`
- Agent operating rules: `AGENTS.md`
- Commercial pitch kit: `commercial/capability-sheet.html`, `security-brief.html`, `outreach-5-businesses.md`
- Legal templates: `legal/NDA.md`, `legal/MSA.md`, `legal/SoW.md`
- Delivery docs: `delivery/onboarding.md`, `pipeline.md`, `invoice-template.md`