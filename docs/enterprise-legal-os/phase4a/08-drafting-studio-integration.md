# Drafting Studio integration

An authorized contract command creates a Drafting Studio document and attaches its exact first version in one transaction. It maps the category to an existing template and carries structured party, jurisdiction, value and assignment information. A linked Studio document opens in the existing editor. Later saved revisions must be linked explicitly as a new working version. A CLM-linked draft cannot be clean-exported from Studio until all configured CLM approvals are accepted and the working version is registered as approved.

Third-party TXT, PDF and DOCX are privately stored, compared and reviewed as originals. Structured, lossless import into the editor and production template approvals remain unverified. [Studio integration](../../../clm/api.py) · [Shared clean-export gate](../../../migrations/phase4a_contracts.sql)
