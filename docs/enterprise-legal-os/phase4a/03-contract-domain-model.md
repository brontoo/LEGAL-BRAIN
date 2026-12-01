# Contract domain model

Ten RLS relations own a scoped register, intake, parties, permissions, exact version references, financial terms, review or operational entries, signed registration, events, and reminders. Links use composite keys with tenant, entity and contract dimensions. Document artifacts are the existing enterprise version rows. Financial terms and entries are separate from the public-to-contract metadata projection. The contract state and revision are separate values.

The typed API applies category fields for referral, brokerage, lease and service family contracts. Nominal, conditional, variable and nonmonetary consideration are separate concepts. [Domain](../../../clm/domain.py) · [DDL](../../../migrations/phase4a_contracts.sql)
