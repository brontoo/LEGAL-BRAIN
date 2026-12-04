# Phase 3C+ knowledge intelligence

This branch extends the existing Knowledge Hub and legacy-corpus bridge. It starts from the owner-verified protected release checkpoint `c58cabf0c9a26d47a1d820a00c3430a0e5fb195a`. All new functional and migration evidence is from isolated synthetic execution. The existing deployment and corpus were outside this branch's activation scope.

## Administration and permissions

The library exposes Knowledge Administration to an enrolled, scoped reviewer. The database requires an explicit `corpus_curators` mapping, an active scoped `knowledge.review` membership and a disconnected legacy archive connector. The server paginates group metadata and original references, with at most 60 groups per API result and 20 excerpts per detail result. Scope is rechecked for outgoing inventory and evidence. The isolated test inventories 3,057 groups.

Group candidates use the release's private source view. Exact original record IDs and digests pin review and publication. Topic, jurisdiction, dates, trust, classification confidence, legal currency, completeness and confidentiality remain separate. Candidate hints and duplicate/conflicting-reference checks do not perform legal verification. Public authority must be reviewed with real authority provenance before publication. Batch approval and rejection are atomic, with a maximum of ten inspected groups. Publication requires a separate action and an explicitly scoped initial reader. Access grants, revocation and withdrawal operate through existing route guards, source ACLs, publication history and access audit entries. Published metadata corrections append a review. Content remains immutable. Changed source content requires another reviewed publication rather than overwriting a historical version.

The worker processes one bounded check at a time, checkpoints progress in the same transaction and keeps retry, cancellation and idempotency state. It uses the already private worker login and never loads E5. A check returns candidate findings and cannot publish.

## Retrieval and the office

Arabic and English keyword search, article and case reference matching, law number and year, scoped metadata, grouping, exact version evidence and configurable lexical, semantic and reciprocal-rank hybrid retrieval share the existing scoped source CTE. Semantic ranking requires an immutable model manifest and per-document-version qualification. The system labels keyword fallback when qualified candidates are unavailable. Published legacy vectors remain unchanged. The initially unqualified corpus stays keyword-only.

The existing office identities and portraits are preserved. In the Knowledge Hub, selecting an office role limits retrieval to its source categories. Existing enterprise agent tools use authorized retrieval and restrict their external model context to reviewed public authority. Internal materials remain available to appropriately scoped readers in Knowledge Hub. The labels describe research scope rather than independent fact verification or approval.

## Embedding investigation and qualification

The legacy ingesters name `intfloat/multilingual-e5-large`, send `passage: ` plus the original chunk, and use model-default vector normalization. The query path used `query: ` plus the entered text. The public search SQL uses cosine distance on 1,024 dimensions. Repository code does not pin the model revision, tokenizer or effective model-default normalization for all stored rows. Reported normalized norms and matching dimensions cannot establish a common embedding space.

The web path accepts a pinned local SentenceTransformers snapshot, binds all snapshot files to a manifest, requires safetensors and normalizes the query. The restricted replay script checks norms and cosine agreement for a bounded set of authorized exact-version samples. The eight-sample minimum and 0.995 cosine floor are screening criteria. Hosted legal retrieval, coverage, resource use and ranking acceptance still require independent review. For security, the scoped implementation computes exact similarity after authorization. The five original HNSW indexes stay intact. An HNSW query plan using a physically authorized corpus partition remains a separate qualification step.

[Deployment handoff](activation.md) · [Benchmark proposals](proposed-questions.json) · [Executed evaluation](benchmark-results.json) · [Validation](validation.md)
