# Executed-contract registration

An authorized operator uploads a signed original and records signature method, claimed capacity, authority evidence and signing date. The system records immutable SHA-256, compares it with the exact approved version and distinguishes byte equality, differences and imported records without a baseline. Changed copies require text comparison and a separate authorized reviewer’s acknowledgement. Execution requires that confirmation. Effective and commencement dates remain separate.

A future signing adapter should accept the approved contract/version ID, SHA-256, authorized recipient references and an idempotency key. It should normalize provider callbacks into verified provider event IDs, record signed artifact digest and certificate evidence, and leave enforceability to independent legal review. The implemented boundary is registration only. [Execution commands](../../../clm/workflows.py)
