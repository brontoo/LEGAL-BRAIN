# Security test results

The disposable PostgreSQL integration suite exercises cross-organization, wrong-entity, and unrelated-reader denial, stale edit, locked edit, forged page and version, independent approval, revoked source denial, clean and annotated export separation, and OCR transcription freshness. The synthetic actors execute the real RLS and authorization routes. Their actions prove engineering controls, while actual lawyer review remains outside the experiment. [Integration suite](../../../scripts/test_drafting_studio.py) · [Structured results](security-test-results.json)


Nine Studio integration methods passed with zero failures or skips. The suite executed scoped vectors using an injected normalized compatibility vector and checked denial after revocation. This validates the publication and policy path. Real E5 retrieval quality remains blocked. A competing pair of revision writes produced exactly one success and one conflict.
