# Private binary storage

Managed originals reuse the digest-verified immutable Phase 3B store. The storage bound is 16 MiB and the original Phase 3B text upload route remains limited to 1 MiB. The parser validates content signatures and sanitized filenames for PDF, DOCX, TXT, HTML and JPEG/PNG/TIFF. Controlled downloads use existing authorization, attachment disposition and nosniff. Superseded managed bytes are unavailable through the app. A minimal history shows version IDs and dates of currently authorized sources.

No object URL is issued. Synchronous acquisition buffers at most the fixed bound. The sync path supports an injectable scanning decision and fixture-mode execution. A validated malware engine, production object storage, retention and larger bundle handling remain release gates. [Parser](../../../knowledge/parser.py) · [Content gate](../../../migrations/phase3c_knowledge.sql)
