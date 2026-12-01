# Legal operations, calendar and reporting

Service requests carry requester, entity, confidentiality, intake type, priority, SLA policy, assignee/counsel and origin. Common tasks support queues, Kanban, handoffs, recurring triggers, escalation, approvals and audit history. State changes use explicit transitions and expected revisions. Route notifications through an authorized channel and recheck current access before rendering sensitive message text.

```mermaid
flowchart TD
  A[Versioned proposal] --> P[Authorize requester and exact input]
  P --> Q[Assign eligible independent reviewer]
  Q --> R{Approve reject or request changes}
  R -->|Changes| A
  R -->|Approve| B[Bind artifact hash role and expiry]
  R -->|Reject| C[Close with audit]
  B --> D[Reauthorize and apply once]
  D --> E[Audit and project]
```

Calendar sources include hearings, first appeal/cassation, renewals/notices, licenses, POAs, guarantees, obligations and tasks. Record date class (extracted candidate, human confirmed, calculated, official), authority and evidence, timezone, precision, weekend/holiday calendar version, event/trigger, rule and revision logic. Use UAE local date semantics for legal days and UTC instants for storage/notifications. Incomplete rule, disputed trigger or calendar uncertainty yields held status. Calculated dates become operational only through approval policy; official dates require independent source verification. Changes cause an explicit supersession. [Existing arithmetic](../../../deadlines.py#L578) · [Rule model](../../../deadlines.py#L938)

| Metric | Proposed authoritative calculation |
|---|---|
| Active matters / contracts, pending reviews/approvals, open requests/tasks | Count distinct allowed record IDs in documented active/pending enum at snapshot. Report separately by entity/status; no double count across joins. |
| Upcoming hearings/deadlines, expiring/renewing contracts, overdue obligations | Eligible confirmed event dates in policy horizon; expiry/renewal from active versions; overdue = unresolved approved due date strictly before local as-of cutoff. |
| Unanswered correspondence | Latest qualifying inbound message with explicit response-required disposition, no reconciled qualifying outbound reply, excluding closed/waived. |
| Litigation exposure and outcomes | Sum each matter's one approved as-of estimate per scenario/currency, de-duplicating claims if valuation owner designates them; closed outcomes grouped by signed disposition. |
| Contract risk and portfolio | Active contracts by entity/counterparty/type, reviewed risk bands and a separate unknown count. Renewals from approved terms with time/currency partitions. |
| Workload and team/counsel performance | Unique assigned active items and completed/received ratio for period. SLA = resolved within authorized target / resolved with valid target, excluding recorded holds. |
| Legal fees and corporate compliance | Sum approved entries net of credits by currency/counsel/period using approved rates when consolidated; eligible obligations complete / eligible due, show unknown separately. |

Every chart carries scoped filters, cutoff/timezone, query version, suppression rules and stale/unavailable indicators. Reuse Recharts; fixture projections reconcile to authoritative rows under two access scopes. Audit due recomputation, dedup alerts and delivery revocation. [Dashboard baseline](01-current-architecture-audit.md)
