# Incident Runbook — Runaway Agent / MCP Credential Compromise

**Version:** 1.0  
**Audience:** Client SRE / platform engineering team  
**Last reviewed:** 2026-12-23

This runbook gives the client's SRE team exact step-by-step commands to contain a runaway agent, revoke scoped MCP credentials, freeze a tenant namespace, and audit the trace chain. All commands assume `kubectl` is configured against the client's cluster where `enterprise-ai` is deployed via Helm.

---

## Phase 1 — Immediate Containment (under 5 minutes)

### 1.1 Kill the runaway agent (stop orchestration)

```bash
# Scale orchestrator to zero to stop new agent runs
kubectl scale deployment <release-name>-orchestrator --replicas=0 -n <namespace>

# Confirm all orchestrator pods are terminated
kubectl get pods -n <namespace> -l app.kubernetes.io/component=orchestrator
```

> If using Docker Compose (single-node staging):
> ```bash
> docker compose stop orchestrator
> docker compose ps
> ```

### 1.2 Revoke scoped MCP credentials

MCP credentials are injected at runtime via Kubernetes Secrets (or AWS Secrets Manager / Vault). Rotate the affected secret:

```bash
# Delete the existing secret (forces pod restart with new value on next deploy)
kubectl delete secret enterprise-ai-secrets -n <namespace>

# Re-create from your secrets manager (example: AWS Secrets Manager)
aws secretsmanager get-secret-value --secret-id enterprise-ai/mcp-credentials \
  --query SecretString --output text > /tmp/mcp-creds.txt
kubectl create secret generic enterprise-ai-secrets \
  --from-env-file=/tmp/mcp-creds.txt -n <namespace>

# Roll out the new secret to all workloads
kubectl rollout restart deployment/<release-name>-orchestrator \
  deployment/<release-name>-mcp-server deployment/<release-name>-gateway -n <namespace>
```

### 1.3 Freeze a tenant namespace (isolate a compromised tenant)

Qdrant collections are keyed `tenant_<tenant_id>`. To freeze a tenant:

```bash
# Option A: Scale the Qdrant replica to zero (full freeze, all tenants)
kubectl scale statefulset <release-name>-qdrant --replicas=0 -n <namespace>

# Option B: Network-policy isolate the tenant at the application layer
# (Requires the client to add a NetworkPolicy blocking traffic from the
#  compromised tenant's IP range to the Qdrant service port 6333.)
```

> **Note:** Qdrant does not support per-collection read-only mode at runtime.  
> For surgical tenant isolation without stopping all tenants, the client should
> add a Kubernetes NetworkPolicy or service-mesh traffic policy that blocks
> the compromised tenant's egress to the Qdrant service, then purge that
> tenant's collection via the Qdrant API after containment.

---

## Phase 2 — Investigation (under 30 minutes)

### 2.1 Audit the trace_id chain

All actions are emitted as structured JSON logs with `trace_id`, `tenant_id`, `prompt_hash`, `tool_called`, `approval_state`, `token_cost_usd`, and `latency_ms`.

```bash
# Stream orchestrator logs and filter by a suspect trace_id
kubectl logs -l app.kubernetes.io/component=orchestrator -n <namespace> \
  --timestamps | grep "trace_id\": \"<suspect-trace-id>\""

# Or query the client's log sink (Loki / Elasticsearch / Splunk) by trace_id:
#   trace_id = "<suspect-trace-id>"
#   fields @timestamp, tenant_id, tool_called, approval_state, token_cost_usd, latency_ms
```

Reconstruct the chain:
1. Find the root trace (first `agent.run.completed` or `agent.run.started` for that `trace_id`)
2. Identify every `tool_called` and its `approval_state`
3. Flag any `BLOCKED_GUARDRAIL`, `PENDING_HITL`, or unexpected `APPROVED_AUTO` on write/destructive tools
4. Note `token_cost_usd` and `latency_ms` for spend-cap breach analysis

### 2.2 Identify the compromised tenant and tools

```bash
# List distinct tenants in the suspect window
kubectl logs -l app.kubernetes.io/component=orchestrator -n <namespace> \
  --since=1h | grep -o '"tenant_id": "[^"]*"' | sort -u

# List tools called by that tenant
kubectl logs -l app.kubernetes.io/component=orchestrator -n <namespace> \
  --since=1h | grep '"tenant_id": "<compromised-tenant>"' | \
  grep -o '"tool": "[^"]*"' | sort | uniq -c | sort -rn
```

---

## Phase 3 — Eradication & Recovery

### 3.1 Purge or rotate the affected tenant's Qdrant collection

```bash
# Example: delete the compromised tenant's collection (client confirms data loss acceptance)
curl -X DELETE "http://<release-name>-qdrant.<namespace>.svc.cluster.local:6333/collections/tenant_<compromised-tenant>"
```

### 3.2 Restore orchestrator to normal operation

```bash
kubectl scale deployment <release-name>-orchestrator --replicas=2 -n <namespace>
kubectl rollout status deployment/<release-name>-orchestrator -n <namespace>
```

### 3.3 Verify health

```bash
kubectl get pods -n <namespace>
curl -f http://<release-name>-orchestrator.<namespace>.svc.cluster.local:8000/health
curl -f http://<release-name>-mcp-server.<namespace>.svc.cluster.local:8001/health
curl -f http://<release-name>-gateway.<namespace>.svc.cluster.local:8002/health
```

---

## Phase 4 — Post-Incident

| Item | Owner | Due |
|------|-------|-----|
| Write incident timeline (trace chain reconstruction) | SRE lead | 24h |
| Root-cause analysis (which control failed or was bypassed) | Platform eng | 48h |
| Control gap fix (verification.py / mcp-server schema / RBAC) | Engineering | 1w |
| Update eval harness with regression test for this incident | QA | 1w |
| Customer notification (if tenant data affected) | Compliance | Per contract |

---

## Emergency Contacts

| Role | Contact |
|------|---------|
| Client SRE on-call | [client-sre@domain.example.com] |
| Practice engineering on-call | [engineering@yourdomain.example.com] |
| Security / InfoSec | [security@yourdomain.example.com] |