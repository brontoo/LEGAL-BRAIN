# Security threat model and release gates

Assets include privileged legal material, correspondence, case strategy, identity, signed originals, evidence, calculations, authority status, and availability. Threat actors include anonymous visitors, compromised insiders or service accounts, malicious file authors, stale integrations, and model/provider failures. Trust boundaries are browser, identity and BFF, backend, policy and SQL, parsing/worker, storage, connectors and model endpoint. The architecture assumes unauthorized requests may reach each boundary and requires enforcement there.

```mermaid
flowchart LR
  U[Browser and corporate identity] --> B[Session and CSRF checks]
  B -->|Allowed typed operation and actor| A[Backend identity audience scope check]
  A --> P[Resource policy and RLS]
  P --> S[Scoped private object and relational data]
  A --> W[Leased worker reauthorizes]
  W --> C[Provider adapters with limited egress]
  P --> Q[Sanitized audit events]
  W --> Q
```

| Risk | Static evidence or threat | Remediation and required proof |
|---|---|---|
| S01 anonymous ingress / confused deputy, critical | Next server adds service bearer, without end-user gate on catch-all. [Proxy](../../../frontend/app/api/%5B...path%5D/route.ts#L39) | 3B reject anonymous before forwarding, replace unrestricted forwarding with route/verb policies, service identity plus end-user context, prove zero disallowed upstream requests in an isolated synthetic environment. |
| S02 cross-user or cross-org session and record access, critical | Caller session IDs, shared default and in-process history. [Chat](../../../main.py#L2408) | Derive authenticated actor/tenant server-side, server-issued owner-bound sessions, matter/entity policy matrix and consistent denial, enforce cross-scope FK tests and per-request/session expiry. |
| S03 data-plane bypass, critical | Base RLS example commented, service-role behavior explicitly anticipated. Deployment roles unknown. [SQL](../../../schema.sql#L346) | Mandatory deny-by-default RLS and restricted app/worker grants; prove app-role cannot directly read foreign rows, include storage objects, signed URL, RPC and array/batch checks. |
| S04 stale source ACL and derived disclosure, critical | Corpus schema lacks an ACL/version graph. [Schema](../../../schema.sql#L33) | Introduce ACL epochs and tombstones; test revocation in original, extract, vector/lexical/exact, caches, reranker, exports and worker checkpoint. |
| S05 untrusted text and unsafe AI actions, high | Bounded clause input/tracing guard differs from global policy; operations not uniformly typed. [Route](../../../main.py#L2330) | Separate data plane and tool authority; typed finite operations, budget and allowlist, review exact recipients/bytes for irreversible action; no authority from model data. |
| S06 sensitive material in logs or external processing, high | Revisions retain full texts; provider and processing agreement, telemetry and region unknown. [Revisions SQL](../../../schema.sql#L420) | Minimize stored/provider inputs; redact structured logs, IP/content policy, tenant secret vault, provider retention and opt-out review, approved placement and deletion evidence. |
| S07 infected attachments, oversize requests, denial of service, high | Clause cap exists; same design not established for uploads/workers/generation. [Intake guard](../../../main.py#L2353) | Quarantine and parser sandbox, type/signature allowlist, byte/page/time quotas, rate limits per actor, tenant and provider, isolated egress and canceled job bounds. |
| S08 unauthorized communications, signatures or deadline mutation, high | Future workflow boundary. | Explicit authority and second-party review as applicable; digest and replay-resistant idempotency, external reconciliation and revocation before apply. |
| S09 retention, restore and evidence tampering, high | Historical benchmark key leakage and legacy persistence shape. [Prior study](../../phase2d-blinded-evaluation-security.md) | Freeze source hashes, protected audit writer, independent backup and restore including ACL, reviewed legal holds, typed deletion receipts, segregated evaluation custody. |
| S10 inaccurate authority, deadlines or extraction, high | Exact evidence and candidate outputs need applicability/independent review. [Citation verifier](../../../citations.py#L513) · [Deadline rules](../../../deadlines.py#L938) | Review source/time/forum, abstain, approval gates and blinded test sets, release only pilot scopes with independent findings. |
| S11 connector or vendor over-entitlement, high | New integrations and signed URL delegation boundaries. | Low-scope OAuth, isolated credentials per tenant/connector, encrypt in transit and at rest with scoped keys, break-glass logs and rotation drills, observe revocation. |

Authorization evaluation uses issuer/subject and active membership, capability for the requested operation, tenant and record policy, relationships and source ACL/provenance, then field-level sensitivity and state. A denied or stale dependency yields denial. Admin can manage access without receiving default access to privileged records. Scope overrides use approved expiring access and audit trace. Propagate decisions to background jobs, audit views, model inputs and result download. Revalidate at execution and delivery.

## Compliance decisions requiring legal review

Confirm applicability and current text of UAE federal personal data rules (including Federal Decree-Law No. 45 of 2021), sector rules, DIFC Data Protection Law and ADGM Data Protection Regulations where relevant. Determine controller/processor roles, legal bases, residency and cross-border transfer terms, breach response, deletion/hold, subject rights, outsourced model processor terms, privileged professional confidentiality and signature formalities. Establish RTO/RPO and rehearse restricted restore. These are counsel and owner determinations; legal and deployment readiness require actual operational evidence. [Federal legal portal](https://uaelegislation.gov.ae/en) · [DIFC laws](https://www.difc.com/business/laws-and-regulations) · [ADGM framework](https://www.adgm.com/legal-framework)
