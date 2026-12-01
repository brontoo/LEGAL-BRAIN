# Legal AI and evidence verification

Use the existing bounded LangGraph/tool orchestration and deterministic legal components as a staged pipeline. Implement research, factual/contract analysis, strategy, drafting, independent verification and lawyer review as responsibility contracts. Require a separate model pass only where measured quality gain justifies it. Preserve exact original evidence and transformed display representation. Execution captures policy version, approved task purpose, model and prompt-template IDs, evidence versions, latency/cost, decisions and retention category. [Current graph](../../../legal_agent.py#L454) · [Citation verifier](../../../citations.py#L513) · [Review](../../../review.py#L446)

```mermaid
flowchart LR
  A[Scope and typed task] --> B[Permission filtered retrieval]
  B --> C[Exact evidence locator]
  C --> D[Claim and draft mapping]
  D --> E[Deterministic quotation and attribution]
  E --> F[Independent entailment and contradiction check]
  F --> G[Jurisdiction effective date authority and application]
  G --> H{Supported or abstain}
  H --> I[Lawyer resolves and approves]
  H --> J[Evidence gap and no approval]
```

- For each claim keep evidence IDs, version/hash, raw span/page, language, origin, claim type, unsupported/contradicted/ambiguous flags and reviewer disposition. Exact-match success is recorded independently from semantic support, legal applicability, precedential weight and strategy. Preserve competing authority and facts. Jurisdiction, issuing level, effective date, amendments and exceptions must be reviewed for applied date/facts. Use controlled abstention when evidence or policy is unclear.
- Tool contract identifies actor, organization, operation, resource scope, deadline, budgets and accepted schema. Separate authorized search/case retrieval/deadline reports from draft generation and from proposed record mutations. Command executor handles consequential writes only with separate human authorization. Retrieved content is untrusted data. Validate provider responses and tool output, disallow unrelated tools, redact unauthorized context and block silent unrestricted fallback.
- Prioritize exact/lexical seeding and timely provenance before semantic ranking; measure whether reranking improves page/span recall and correct abstention on Arabic and bilingual sets. Use bounded retries for retryable upstream errors, jitter and deadline propagation, caller cancellation, per-tenant concurrency and token caps. No replay of consequential commands. Record method and uncertainty without reporting informal confidence as legal accuracy.
- Quality gates include locked blind sets separate from development, deterministic regression, authorized live provider and corpus tests, independent bilingual lawyer judgments and adjudication, harm-weighted errors, and p95 latency/cost by operation. Report exact quote precision, evidence recall, entailment calibration if validated, severe wrong jurisdiction/rule count and abstention tradeoff. Retire compromised evaluation sets. [Independent review](../../../validation/secure_review.py#L29) · [Existing Phase 2D security record](../../phase2d-blinded-evaluation-security.md)
