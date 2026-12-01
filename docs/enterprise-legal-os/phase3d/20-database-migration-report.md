# Database migration and recovery

The migration adds four RLS relations and optional Studio context on the existing draft run. Scoped foreign keys join immutable document versions, memberships and managed pages. A revision embeds canonical structured JSON, review readiness and inherited evidence references. Existing permissions control document actions; style and OCR add separate permission IDs. There is no production migration.

Quarantine withdraws Studio access and write privileges while preserving immutable rows, and isolates Studio documents from legacy discovery. [Forward](../../../migrations/phase3d_studio.sql) · [Quarantine](../../../migrations/phase3d_studio_quarantine.sql)


The tested disposable quarantine preserved 17 documents, 31 document versions, 22 Studio revisions, two OCR review records, and two writing-profile revisions. The application role lost insert access to the Studio revision relation and two restrictive legacy-discovery masks were installed.
