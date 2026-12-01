# Google Drive connector

The adapter uses injected discovery interfaces for files.get/list/get_media/export_media, permissions.list and changes.getStartPageToken/list. It requests Shared Drive fields and follows pagination. Roots constrain recursion and current ancestry. Shortcuts and ambiguous parents do not qualify. Google Docs export has a DOCX path. Media download is capped and checked against provided size/checksum.

`drive.file` fits explicitly selected files and does not grant archive-wide discovery. `drive.metadata.readonly` provides metadata without content. `drive.readonly` would need explicit owner approval, application verification and a separately scoped connector for any future archive pilot. This phase has no OAuth consent or credential loader, and the worker accepts only the fixture provider. [Adapter](../../../knowledge/provider.py) · [Capability matrix](connector-capability-matrix.json)

Source-level review used the previously pinned Google discovery contract for newStartPageToken, Onyx GoogleDriveConnector for state separation, Docling DocumentConverter for parser boundaries, LegalBench-RAG Benchmark for passage targets, and Awesome AI Apps validate_grounded_answer for typed citation checks. No upstream code was copied. [Pinned Phase 3A research](../phase3a/04-open-source-integration-matrix.md)
