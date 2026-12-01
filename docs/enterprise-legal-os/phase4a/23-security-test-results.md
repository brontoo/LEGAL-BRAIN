# Security results

Synthetic integration covered contract, tenant and entity boundaries, restricted financial views, immutable exact revisions, stale approval, maker/checker, changed signed-byte reconciliation, revoked source visibility, reminder isolation and direct Studio clean-export enforcement. Attachment signatures and size are checked. The parser is bounded and treats contract text as data. The clause engine path uses deterministic analysis only. [Tests](../../../scripts/test_contract_lifecycle.py) · [Security evidence](security-test-results.json)

Eight scoped integration methods passed. The final Studio test refused clean export after legal approval alone and after both required decisions while the record was still in internal approval. Clean DOCX export succeeded after the exact working version reached pending execution. This checks internal release authorization and leaves final execution to the signed-document workflow.
