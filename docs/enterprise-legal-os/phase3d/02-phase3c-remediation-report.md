# Phase 3C remediation

`office_test` previously started a vendor workflow on import. The standalone entry point now owns that execution. `smart_office` deferred Google GenAI and Swarmmy initialization to explicit execution. The installed-dependency historical suite retained its module-health assertion and passed all 1,584 methods in offline execution.

Scanned pages now have a bounded original-page preview, immutable reviewer transcriptions, side-by-side comparison, reasons and an audit trail. A new correction supersedes the prior transcription binding. Human-reviewed transcription and original extraction are distinctly reported. The previous OCR error measurements remain applicable to unreviewed OCR.

The fixture indexer has an opt-in local-only E5 encoder path. It uses passage prefixes, local safetensors, weight digest and 1,024-dimensional normalization safeguards before assigning the existing profile. The exact model snapshot was absent locally and remote artifact metadata returned HTTP 403. Studio search uses the exercised lexical/exact path. Actual model-backed ranking remains unevaluated. [Fixture encoder](../../../knowledge/embedding.py) · [Phase 3C OCR report](../phase3c/09-arabic-ocr-evaluation.md)
