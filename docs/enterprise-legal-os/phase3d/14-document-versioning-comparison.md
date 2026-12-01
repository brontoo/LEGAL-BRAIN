# Versioning and comparison

Each save inserts a Phase 3B immutable version and an associated canonical revision in one transaction under the existing document advisory lock. The canonical digest, named versions, summary, author, time and stable section identifiers support job-free comparison. Paragraph/word review uses separate before and after panes. Explicit proposal acceptance creates a new version. Approval records remain tied to the exact previous version when modifications occur. [Revision commands](../../../studio/api.py) · [Comparison](../../../studio/domain.py)
