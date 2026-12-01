# Legal Mail Center

Use separate Gmail and Microsoft 365 adapters behind a typed mailbox service. Read-only pilot uses nominated synthetic shared/delegated mailbox, narrowly scoped identity and explicit administrator consent. Outbound write/send capability is a separate permission and deployment gate. Providers expose authorize, list/delta, fetch message/attachment, create draft and send-approved methods with opaque typed cursor, stable mailbox reference and provider-specific reconciliation.

```mermaid
flowchart LR
  A[Authorized mailbox and adapter] --> B[Enumerate or replay deltas]
  B --> C[Normalize thread and quarantine attachments]
  C --> D[Propose classification and links]
  D --> E[Human validates matter contract entity or task]
  E --> F[Authorized read and follow-up]
  F --> G[Prepare draft and freeze content digest]
  G --> H[Human approval]
  H --> I[Send once with reconciliation]
```

- Gmail uses history IDs and watch as a wake-up, recovering expired history with scoped full synchronization. Microsoft Graph uses folder delta chains, opaque next/delta links and mailbox binding, including shared-mailbox grants and explicit immutable ID strategy when needed. Preserve provider native thread/conversation identifiers plus message references, participant envelope, timestamp and direction. Handle replay, provider moves, deleted messages and privacy boundaries for local full-text search. [Gmail sync](https://developers.google.com/workspace/gmail/api/guides/sync) · [Graph delta](https://learn.microsoft.com/en-us/graph/delta-query-messages) · [Adapter evidence](04-open-source-integration-matrix.md)
- Attachments pass bounded quarantine, type/signature detection, scan and parser sandbox; external images and HTML content are disabled or sanitized. Agent sees authorized excerpts in an untrusted channel and has no direct send tool. Model-produced class/links and unanswered status can enter a human review queue. Privileged mailbox data stays protected when linked to broader record.
- Sending approval binds sender mailbox, exact recipient set, content/version, attachment digests and expiration. Jobs recheck user role, membership, scope and digest on dequeue. External send timeout enters ambiguous state and requires reconciliation, preventing duplicate retries. Audit metadata avoids copying subject/body unless policy explicitly approves.
- Test with sandbox provider fixtures for permissions loss, expired token, out-of-order pages, duplicates, shared mailbox separation, attachment quarantine, revoked approver, timeout ambiguity, reply tracking and link authorization. Do not assume mailbox provider, tenant permission or official documentation availability. [Threat model](17-security-threat-model.md)
