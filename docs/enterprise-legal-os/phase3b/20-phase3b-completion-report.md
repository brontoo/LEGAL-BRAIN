# Phase 3B completion report

The dedicated feature branch carries the Phase 3B implementation. Phase 3A remains separate and checksum-verified. No deployment, production migration, external authentication changes, remote push or access to corporate data occurred.

The implementation includes guarded identity and API transport, database roles/RLS, a scoped knowledge adapter, matter and immutable document records, conversation/draft ownership, reviews, append-only ordinary audit and a single worker capability. [Status and evidence](implementation-status.json) · [Owner prerequisites](16-deployment-prerequisites.md)

The implementation satisfies the executed isolated scope. Independent security review, legal compliance, real Supabase/provider acceptance, production recovery and broader asset/sync work remain gated. [Known limits and roadmap](19-phase3c-readiness.md)

## Slice verification

| Slice | Implementation evidence |
|---|---|
| 3B.0 | Phase 3A checksums, remote ref inspection and fresh historical-suite baseline |
| 3B.1 | Signed JWT fixture cases, real API session boundaries and Chromium cookie/origin checks |
| 3B.2 | Actor/capability/RLS fixtures for two organizations, two entities in one organization and department-restricted matters |
| 3B.3 | Base, hybrid and enterprise forward SQL applied on PostgreSQL 16.2 plus pgvector 0.6.2 |
| 3B.4 | Cross-user session denial, immutable version and private download fixtures, concurrent writers, source ACL revalidation |
| 3B.5 | Internal review separation, per-version approval, repeatable worker enqueue, session revocation and quarantine recovery |
| 3B.6 | Scoped sign-in, bilingual controls, legacy nav and legal browser behavior through actual session selection |
| 3B.7 | Historical 1,584-test suite, 12 local database/HTTP tests, 32 scoped legal flag cases, 45 frontend contracts and browser/build validation |

On the first full regression pass, five assertions reflected the previous shared-token contract and production wiring. They were updated to verify cookie-derived forwarding and fail-closed enterprise configuration. The old direct legal-engine tests and their assertions remain. The final suite also includes the real protected path exercised with synthetic providers and tenant data.
