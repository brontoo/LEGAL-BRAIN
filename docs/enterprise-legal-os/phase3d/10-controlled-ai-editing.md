# Controlled AI editing

The lawyer requests a typed editing intent for a section or a unique selected passage. The backend reconstructs context from the current authorized version and records the section, selection, version and result hash in the owned draft run. The Studio shows before and proposed text and waits for explicit acceptance. Save rejects stale base IDs or hashes, locked edits, candidate replay to a different target, and changes to unrelated sections in the candidate operation. References are rechecked and stale bindings block final approval. [Studio commands](../../../studio/api.py)

سيبويه’s deterministic proposal changes whitespace only. A partial selection with existing rich marks cannot use the model replacement path until mark-preserving replacement is implemented. Automatic added/removed legal proposition extraction remains unverified.
