# SLO & Rollout Plan

**Version:** 1.0  
**Last reviewed:** 2026-12-23  
**Audience:** Client platform engineering, delivery leadership

---

## Service Level Objectives

| SLO | Target | Measurement | Alert Threshold |
|-----|--------|-------------|-----------------|
| P95 routing latency (agent run, end-to-end) | < 2,000 ms | Orchestrator `latency_ms` field, per run | > 2s for 5 consecutive minutes |
| Schema validation pass rate (eval suite) | ≥ 95% | `pytest services/orchestrator/tests/` in CI | < 95% on any commit |
| Unauthorized write calls | Zero | Eval tests + production audit logs | Any `write`/`destructive` with `approval_state != APPROVED_AUTO/HITL` |
| HITL gating coverage | 100% | All `write`/`destructive` tool calls | Any write/destructive call without `requires_hitl: true` |
| Tenant isolation | Zero cross-tenant leakage | Eval tests + Qdrant namespace audit | Any detected cross-tenant query |
| Gateway daily spend cap | Not exceeded | `gateway` `/v1/spend` endpoint | > 90% of daily cap |
| Orchestrator availability | 99.9% | `/health` endpoint | > 5 minutes downtime |

### Error Budget

- **Error budget:** 0.1% downtime / month (~43 minutes)
- **Error budget freeze trigger:** If the error budget is consumed for 2 consecutive weeks, all non-critical changes freeze and the team focuses on reliability work.
- **Burn alert:** Page on-call if burn rate exceeds 14% of budget per hour.

---

## 3-Stage Go-Live Plan

### Stage 1 — Shadow Mode (48–72 hours)

**Goal:** Validate the stack against real traffic without affecting production systems.

| Activity | Detail |
|----------|--------|
| Deploy | Helm install into client staging namespace (`values.prod.yaml`) |
| Traffic | Mirror a sample of production requests to the orchestrator; responses discarded |
| Validation | Confirm all 18 eval tests pass in staging; confirm `trace_id`/`tenant_id` correlation |
| Success criteria | Zero errors in shadow logs; P95 latency < 2s; zero unauthorized write attempts |

**Exit gate:** SRE signs off on shadow-mode observability and latency.

---

### Stage 2 — Volume Ramp (10–20% of production traffic)

**Goal:** Prove the stack under real load with controlled blast radius.

| Activity | Detail |
|----------|--------|
| Traffic split | Route 10–20% of eligible agent requests through the orchestrator; remainder via existing path |
| Monitoring | Watch `/v1/spend`, error budget, P95 latency, HITL queue depth |
| Rollback | Scale orchestrator to 0 and revert traffic split if any SLO breached |
| Success criteria | SLOs held for 24 hours at 20% volume; zero P0/P1 incidents |

**Exit gate:** 24 hours clean at 20% volume.

---

### Stage 3 — Full Production Cutover

**Goal:** 100% traffic on the enterprise AI stack.

| Activity | Detail |
|----------|--------|
| Traffic | 100% of eligible agent requests routed through orchestrator |
| Monitoring | Full observability stack active; alerting on all SLOs |
| Handover | Deliver commercial invoice, final Git tag (`v1.0.0-enterprise`), runbook |
| Success criteria | SLOs held for 72 hours at 100% volume |

**Exit gate:** Production cutover complete; Phase 2 roadmap presented ($40K–$100K+ under existing MSA).

---

## Rollback Triggers (any one triggers immediate rollback)

- P95 routing latency > 2s for 5 consecutive minutes
- Any unauthorized write call detected in production
- Schema validation pass rate < 95% in CI or staging
- Tenant isolation breach (cross-tenant data detected)
- Error budget exhausted

### Rollback Command

```bash
# Revert to previous Helm release
helm rollback <release-name> <previous-revision> -n <namespace>

# Or scale orchestrator to zero for immediate stop
kubectl scale deployment <release-name>-orchestrator --replicas=0 -n <namespace>
```