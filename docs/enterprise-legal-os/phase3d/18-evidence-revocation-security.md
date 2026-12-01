# Evidence and revocation

Each evidence occurrence binds source UUID and version, chunk, page, source digest and original offsets. Reviewed OCR adds its transcription revision and hash. The RLS predicate revalidates inherited source dependencies, current source versions, source ACLs, transcript freshness and authorization on each stored revision. Removing a visible link does not erase source lineage. Studio body responses recheck the requested records. Source-dependent states are cleared on browser revalidation failures.

Revocation cannot recall files previously downloaded. The browser uses focus/visibility and a bounded polling interval; a live capture can exist before the next check. The Studio does not enable a separate derived-content job queue or public artifact links. [Migration](../../../migrations/phase3d_studio.sql) · [Response guard](../../../enterprise/database.py)
