# Knowledge source architecture

Ten new RLS relations separate connector and roots, issuer-principal mapping, current state, ACL, external-version history, pending work, pages, metadata revisions and authority relationships. Scope ties each managed source to existing organization/entity records and existing immutable document versions. Provider identity is unique within a connector. File-name changes do not create a new binary version. Different file IDs remain separate permission objects even when bytes match.

```mermaid
flowchart LR
  F[Fixture Drive] --> Q[Durable pending work]
  Q --> P[Parser and snapshot]
  P --> V[Document versions and pages]
  P --> C[Source access gate]
  C --> R[Scoped chunks and model tools]
  V --> R
  R --> E[Research and citation anchors]
```

[Migration](../../../migrations/phase3c_knowledge.sql) · [Source inventory](source-schema-inventory.json)
