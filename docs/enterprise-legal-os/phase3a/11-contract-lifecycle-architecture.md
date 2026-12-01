# Contract lifecycle management

Use operational Contract, Party, Version, NegotiationRound, Approval, SignatureEnvelope, Obligation and linked Matter/Entity identifiers. Preserve executed bytes, supersession chain, authorized signatories and signature evidence separately from editable drafts. Legacy archive family remains searchable content. Extend the current clause analyzer for source spans, parties, actions, beneficiaries, conditions and conditional dates. Store AI results as unverified extraction candidates carrying exact source version and confidence limitations. [Clause inputs](../../../clause_intelligence/schemas.py#L184) · [Obligation type](../../../clause_intelligence/schemas.py#L126) · [CLM references](04-open-source-integration-matrix.md)

```mermaid
stateDiagram-v2
  [*] --> Intake
  Intake --> Draft
  Draft --> Negotiation
  Negotiation --> InternalReview
  InternalReview --> Negotiation: changes requested
  InternalReview --> Approved: reviewer approves digest
  Approved --> SignaturePending
  SignaturePending --> Executed: enforce provider reconciliation
  SignaturePending --> Negotiation: changed bytes or cancelled
  Executed --> InForce
  InForce --> AmendmentPending
  AmendmentPending --> InForce: successor executed or cancelled
  InForce --> RenewalReview
  RenewalReview --> InForce: renewed version
  RenewalReview --> Expired
  InForce --> Terminated
  Expired --> Archived
  Terminated --> Archived
```

- Intake records type, organization/entity, requestor, commercial owner, counterparties, treatment and jurisdiction. Negotiation uses immutable rounds, redlines, comments and comparison with clause playbook deviations. Approval binds version hash and requires proper role separation. Checklist captures legal and business stakeholders plus delegation/expiry.
- Signature provider adapter supports draft envelope preview, explicit reviewer-authorized submission, event verification, event deduplication, status reconciliation and retrieving executed bytes with certificate metadata. For failures, query external status before retry. Owner and counsel decide form and governing regime suitability.
- Only verified and approved obligation records create tasks/deadlines. Record obligor/beneficiary, trigger and calendar rule, due calculation, currency/condition, evidence, owner, fulfillment, extension and exceptions. Renewal/notice, amendments, guarantees and termination reconcile obligations against their source versions, never silently change a confirmed deadline. Track liability and renewal risk as separate typed assessment fields.
- Acceptance uses two near-identical versions, a returned negotiation, a concurrent approve/edit conflict, duplicate signature events, and an Arabic conditional renewal. Reconcile executed digest, exactly-once business effect, and zero operational dates from unapproved candidates. [Approval workflow](15-operations-calendar-architecture.md)
