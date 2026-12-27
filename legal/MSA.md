# Master Services Agreement (MSA)

**This Master Services Agreement** (the "Agreement") is entered into as of the Effective Date between:

- **[Your AI Systems Engineering Practice]**, [entity type] organized under the laws of [jurisdiction], with its principal place of business at [address] ("Practice"); and
- **[Client]**, [entity type] organized under the laws of [jurisdiction], with its principal place of business at [address] ("Client").

(each a "Party," together the "Parties").

## 1. Services

Practice shall provide AI systems engineering services (the "Services") as described in one or more Statements of Work ("SoW") executed by both parties. Each SoW is incorporated by reference and, in the event of a conflict with this Agreement, this Agreement controls unless the SoW expressly states otherwise.

Services may include:
- Core orchestration (FastAPI + LangGraph) backend development;
- MCP tool isolation server deployment and configuration;
- Deterministic verification / guardrail gate implementation;
- Private retrieval (Qdrant + hybrid search) with tenant namespace isolation;
- Model-agnostic LLM gateway (Claude / OpenAI / Ollama / vLLM) with spend caps;
- Observability, audit logging, and deterministic eval harnesses;
- Docker Compose / Helm packaging for client VPC or on-prem deployment.

## 2. Statements of Work

Each SoW shall describe: scope in / scope out, deliverables, acceptance criteria, timeline, milestone schedule, fees, and payment terms. No work begins until both parties sign the SoW.

## 3. Fees & Payment

- Fees are as stated in each SoW.
- Invoices are due **NET 15 or NET 30** as specified in the SoW.
- Late payments accrue interest at **1.5% per month** or the maximum lawful rate, whichever is lower.
- Cross-border payments (USD/EUR/GBP) are made via SWIFT wire. Practice will provide a commercial invoice referencing the MSA number, SoW ID, and milestone number.

## 4. Intellectual Property

### 4.1 Client Deliverables
Upon full payment of the corresponding milestone, Client (or the prime contractor) owns **100%** of all right, title, and interest in custom deliverables created under that SoW, including source code, documentation, configs, and eval fixtures.

### 4.2 Practice Background IP
Practice retains ownership of its pre-existing tools, frameworks, methodologies, and general know-how ("Background IP"), and grants Client a non-exclusive, non-transferable, royalty-free license to use Background IP solely as incorporated into the deliverables.

### 4.3 Client Data
Client retains all rights to its data. Practice does not acquire any rights to Client data except as needed to perform the Services.

## 5. Confidentiality & Data Handling

- The Parties are bound by the mNDA executed between them, which is incorporated by reference.
- **No model training:** Practice shall not train, fine-tune, or improve any machine-learning model using Client data or Confidential Information.
- **No PII outside VPC:** Practice shall not store Client PII outside the Client's VPC or on-prem environment. All processing occurs within Client-controlled infrastructure (Docker/Helm deployment).
- Practice may retain anonymized, aggregated telemetry (e.g., latency, error rates) solely for service improvement, stripped of identifiers.

## 6. Limitation of Liability

TO THE MAXIMUM EXTENT PERMITTED BY LAW:
- Neither Party is liable for indirect, incidental, special, or consequential damages (including lost profits).
- Each Party's aggregate liability arising out of or relating to this Agreement or any SoW is **capped at the fees paid or payable under the specific SoW** giving rise to the claim.
- This cap does not apply to: (a) breach of confidentiality; (b) infringement of intellectual property; (c) gross negligence or willful misconduct; or (d) indemnification obligations.

## 7. Indemnification

Each Party shall indemnify the other against third-party claims to the extent caused by the indemnifying Party's gross negligence, willful misconduct, or infringement of a third party's intellectual property.

## 8. Term & Termination

### 8.1 Term
This Agreement begins on the Effective Date and continues until terminated.

### 8.2 Termination for Convenience
Either Party may terminate this Agreement, or any SoW, on **[fifteen (15) to thirty (30) days']** written notice.

### 8.3 Termination for Cause
Either Party may terminate immediately upon material breach that remains uncured after **[thirty (30) days']** written notice, or immediately upon insolvency.

### 8.4 Effect of Termination
Upon termination, Practice is paid for all completed milestones. Client returns or destroys Practice's Confidential Information. Practice delivers all final deliverables for which Client has paid.

## 9. Warranty

Practice warrants that Services will be performed in a professional and workmanlike manner consistent with industry standards. Client's exclusive remedy for breach is re-performance or, if not feasible, a refund of fees for the non-conforming milestone.

## 10. Independent Contractor

Practice is an independent contractor. Nothing creates an employer-employee, partnership, or agency relationship. Practice is responsible for its own taxes, insurance, and benefits.

## 11. Governing Law & Dispute Resolution

This Agreement is governed by the laws of **[jurisdiction]**, without regard to conflict-of-laws principles. Disputes are resolved by the courts of **[venue]**. The Parties agree to attempt good-faith negotiation for **[thirty (30) days]** before litigation.

## 12. Miscellaneous

- Entire agreement; amendments in writing.
- No assignment without consent (except to an affiliate or in connection with a merger/acquisition).
- Severability; force majeure; notices in writing.

---

**IN WITNESS WHEREOF**, the Parties have executed this Agreement.

| | Practice | Client |
|---|---|---|
| **Signature** | ______________________ | ______________________ |
| **Name** | ______________________ | ______________________ |
| **Title** | ______________________ | ______________________ |
| **Date** | ______________________ | ______________________ |
| **Effective Date** | \multicolumn{2}{c}{_______________________} |

---

*Not legal advice. Have counsel review before execution.*