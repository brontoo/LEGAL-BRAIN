# Database migration and recovery

The additive forward migration creates ten RLS relations, extends bounded storage and adds a normalized search index. Composite foreign keys join managed rows to the existing tenant, document and version records. Document and chunk policies tighten managed current authority. Existing archive rows and embeddings are preserved. The quarantine recovery script revokes sync role schema access and disconnects managed sources. [Forward](../../../migrations/phase3c_knowledge.sql) · [Quarantine](../../../migrations/phase3c_knowledge_quarantine.sql)

The quarantine was executed on disposable PostgreSQL 16.2 over a local Unix socket. One connector was disconnected and ten sources were quarantined. The sync role lost schema access. Counts before and after were identical for documents (12), chunks (23), sources (10), parsed pages (11), and managed versions (11).
