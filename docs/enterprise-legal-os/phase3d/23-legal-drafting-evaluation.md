# Synthetic legal drafting evaluation

The fictional corpus contains labour, payment, rental, brokerage, breach, NDA, referral, board, notice and opinion scenarios with three development and seven held-out entries. No actual case numbers, official sources or company data are used. Measured checks cover field preservation, exact quoted text, bad references, unsupported conclusions, authorized source revocation, version isolation and rendered samples. The corpus is reproducible but small. Model-call quality, cost, tokens, and lawyer grading were not collected. [Corpus](../../../studio/fixtures.py) · [Legal verification measurements](legal-verification-results.json)


The deterministic corpus passed ten of ten for canonical fact, represented party, opposing party and amount preservation. It passed ten of ten for expected lexical date-candidate handling, selected-section comparison isolation and unlinked text flagging. These measurements cover canonical assembly/comparison and do not assess model-generated document quality. [Evaluation runner](../../../scripts/evaluate_drafting_studio.py)
