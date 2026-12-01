# Document versioning and storage

Documents distinguish operational, draft, evidence and reviewed knowledge. Version metadata includes creator, creation time, original sanitized filename, MIME, size, sequence and SHA-256 digest. The bounded initial adapter stores up to 1 MiB of UTF-8 plain text in PostgreSQL. Attachments are served as downloads with nosniff and no-store after permission and digest checks. Document and matter grants are distinct and related links require both sides.

Application roles cannot modify existing version bytes. Direct metadata queries omit bytes, and the secured content function requires download authority. No public URL or signed bearer URL is issued. Wider format support, malware scanning, blob storage and quarantined asynchronous parsing are later decisions. [Endpoints](../../../enterprise/api.py) · [Schema](../../../migrations/phase3b_enterprise.sql)
