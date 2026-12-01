# Litigation and disputes

A matter carries organization, responsible entity and legal team, dispute type, conflict sensitivity, privilege, counsel, contacts and exposure. It can contain first-instance, appeal, cassation or execution proceedings across courts and forums. Preserve relationships like appeals-from, enforcement-of and joined-to plus official identifiers. Treat hearing minutes and judgments as versioned linked documents. [Case model](../../../case_file.py#L311) · [Claims validation](../../../claims.py#L1599) · [Authority register](../../../authority.py#L401)

```mermaid
stateDiagram-v2
  [*] --> Intake
  Intake --> PreLitigation
  PreLitigation --> Filed
  Filed --> Hearings
  Hearings --> Judgment
  Judgment --> Appeal
  Appeal --> Cassation
  Judgment --> Enforcement
  Appeal --> Enforcement
  Cassation --> Enforcement
  PreLitigation --> Settlement
  Hearings --> Settlement
  Judgment --> Closed
  Enforcement --> Closed
  Settlement --> Closed
```

The diagram describes possible transitions across linked proceeding records. Case owner must verify forum, instance, service date and applicable rule before activation. Keep chronology events with time precision, actor, disputed flag and source anchor; derived chronologies are projections. Preserve claim, counterclaim, case theory/strategy, evidence weight, authority and adverse evidence workflows via existing deterministic units. Support labour, rental, civil and commercial disputes with distinct forum and rule metadata. Record fees/costs as ledger entries with currency, period, reimbursement, invoice and exchange-rate provenance. Store exposure by claim/scenario with valuation as-of date and approved estimate source. Outside counsel access uses scoped expiring grant, disclosure trace and exports subject to policy. Handle hold and closed matter retention separately.

Acceptance requires one matter with distinct proceedings, a forum/rule disagreement held for review, revoked counsel access effective for evidence and summaries, a deliberate correction to service date creating a superseding calculation, and approved vs disputed exposure kept distinct. [Calendar rules](15-operations-calendar-architecture.md)
