# Unified domain model

## Conceptual ERD

```mermaid
erDiagram
  ORGANIZATION ||--o{ MEMBERSHIP : grants
  USER ||--o{ MEMBERSHIP : holds
  ROLE ||--o{ MEMBERSHIP : assigns
  ORGANIZATION ||--o{ DEPARTMENT : owns
  ORGANIZATION ||--o{ ENTITY : governs
  ORGANIZATION ||--o{ CONTACT : registers
  ENTITY ||--o{ MATTER : sponsors
  ENTITY ||--o{ CONTRACT : owns
  CONTACT ||--o{ CONTRACT_PARTY : represents
  CONTRACT ||--o{ CONTRACT_PARTY : includes
  MATTER ||--o{ PROCEEDING : groups
  MATTER ||--o{ MATTER_CONTRACT : relates
  CONTRACT ||--o{ MATTER_CONTRACT : relates
  MATTER ||--o{ CLAIM : tracks
  PROCEEDING ||--o{ HEARING : schedules
  CONTRACT ||--o{ OBLIGATION : contains
  DOCUMENT ||--o{ DOCUMENT_VERSION : versions
  DOCUMENT_VERSION ||--o{ EVIDENCE : anchors
  LEGAL_SOURCE ||--o{ SOURCE_VERSION : preserves
  DOCUMENT_VERSION ||--o{ SOURCE_VERSION : supplies
  SOURCE_VERSION ||--o{ LEGAL_AUTHORITY : identifies
  EVIDENCE ||--o{ CITATION : supports
  LEGAL_AUTHORITY ||--o{ CITATION : contextualizes
  CITATION ||--o{ VERIFICATION_RESULT : evaluated
  AI_EXECUTION ||--o{ VERIFICATION_RESULT : produces
  EMAIL_THREAD ||--o{ EMAIL_MESSAGE : groups
  EMAIL_MESSAGE ||--o{ ATTACHMENT : contains
  DOCUMENT_VERSION ||--o{ ATTACHMENT : materializes
  DOCUMENT ||--o{ RECORD_DOCUMENT : links
  MATTER ||--o{ RECORD_DOCUMENT : scopes
  MATTER ||--o{ DEADLINE : organizes
  OBLIGATION ||--o{ DEADLINE : triggers
  TASK ||--o{ NOTIFICATION : generates
  DEADLINE ||--o{ NOTIFICATION : generates
  DOCUMENT_VERSION ||--o{ APPROVAL : binds
  ORGANIZATION ||--o{ WORKPAPER : configures
  ORGANIZATION ||--o{ TEMPLATE : approves
  MEMBERSHIP ||--o{ AUDIT_EVENT : attributes
```

## Logical keys and authority

| Ownership | Members and identifiers | Lifecycle and constraints |
|---|---|---|
| Identity | Organization, user (unique issuer/subject), membership, role binding, department, entity/matter grants | Stable IDs; scope checked against active membership. Org-scoped compound PK or unique/FK pairs; identity revocation advances policy revision. |
| Operations | Matter, proceeding (forum, case number, year and instance), hearing, claim, task, deadline, notification | Multiple proceedings and claims per matter. Explicit origin joins for email, proceeding, contract, corporate event or manually created request. Deadline states record calculator, source and confirmer. |
| Commercial and corporate | Contract, contract party, contact/counterparty, entity, governance instrument and obligation | Scoped contacts reusable. Historical ownership and powers are effective-dated. Signed byte version fixed. Amendments create successor versions and approved obligation changes. |
| Content and evidence | Document, version, object key, source, source version, legal authority, typed document links, evidence, citation, verification, AI execution | Immutable version digest and parse revision. Evidence is page/block plus raw offset or box. Legal authority canonical ID scoped by regime, issuer, instrument and article; support assessment versioned. |
| Correspondence | Provider connection, mailbox, thread, message/version and attachment | Provider ID compound with mailbox and tenant; protected metadata inherits mailbox policy. Typed links connect matter/contract/entity. A link cannot widen source visibility. |
| Review and operations | Approval, template/version, workpaper definition/view, audit event | Version-bound review; audit stores actor, policy version, request and decision metadata. Views reference underlying records; custom rows reserved for genuine new business data. |

Proposed link tables use constrained typed FKs, tenant co-keys and explicit relations. If a link bridges narrower and broader domains, authorization must satisfy both, including exports and search snippets. Avoid generic string entity FKs on authorization-critical relations. Active, superseded, archived, held and purged are separate states. Apply retention by record class, active hold and owner policy. Keep minimal audit metadata after approved content purge when allowed. [Existing SQL mapping](08-database-evolution-blueprint.md)

## Logical ERD for core enforcement

The following are proposed relation shapes. Composite foreign keys include `org_id`, even where shortened in the diagram. This slice shows how memberships, record links and content evidence resolve to scoped records rather than sharing a nullable global owner.

```mermaid
erDiagram
  ORG ||--o{ MEMBER : scopes
  MEMBER ||--o{ MATTER_GRANT : holds
  MEMBER ||--o{ ENTITY_GRANT : holds
  ENTITY ||--o{ ENTITY_GRANT : grants
  ENTITY ||--o{ MATTER : owns
  MATTER ||--o{ MATTER_GRANT : grants
  MATTER ||--o{ PROCEEDING : contains
  MATTER ||--o{ MATTER_DOCUMENT : references
  CONTRACT ||--o{ CONTRACT_DOCUMENT : references
  MAIL_MESSAGE ||--o{ MESSAGE_ATTACHMENT : contains
  DOCUMENT ||--o{ MATTER_DOCUMENT : links
  DOCUMENT ||--o{ CONTRACT_DOCUMENT : links
  DOCUMENT ||--o{ VERSION : versions
  VERSION ||--o{ MESSAGE_ATTACHMENT : stores
  VERSION ||--o{ EVIDENCE_SPAN : anchors
  VERSION ||--o{ SOURCE_VERSION : supports
  SOURCE_VERSION ||--o{ SOURCE_GRANT : scopes
  SOURCE_VERSION ||--o{ INDEX_CHUNK : projects
  ORG {
    uuid org_id PK
  }
  MEMBER {
    uuid org_id PK, FK
    uuid member_id PK
    uuid user_id FK
    string state
  }
  MATTER {
    uuid org_id PK, FK
    uuid matter_id PK
    uuid entity_id FK
    int policy_revision
  }
  VERSION {
    uuid org_id PK, FK
    uuid version_id PK
    uuid document_id FK
    string content_digest
    int version_number
  }
  SOURCE_VERSION {
    uuid org_id PK, FK
    uuid source_version_id PK
    uuid version_id FK
    int acl_epoch
    string eligibility
  }
  EVIDENCE_SPAN {
    uuid org_id PK, FK
    uuid evidence_id PK
    uuid version_id FK
    int page
    int start_offset
    int end_offset
  }
```

Unique constraints cover one upstream identity per connection/provider/drive, one version sequence and digest provenance per document, one active workflow approval per operation/artifact/reviewer, and one outbox effect per idempotency key. Preserve archived relations according to legal hold. Cross-organization links are forbidden unless an independently designed sharing domain is approved. [Data migration and access](08-database-evolution-blueprint.md)
