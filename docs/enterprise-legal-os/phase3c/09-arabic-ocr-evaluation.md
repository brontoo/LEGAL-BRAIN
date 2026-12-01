# Arabic OCR evaluation

Tesseract 5.5.0 used a pinned Arabic asset from `tesseract-ocr/tessdata@ced78752cc61322fb554c280d13360b35b8684e4` and local English language data. Synthetic ground truth used the repository's Amiri font. PyMuPDF embedded-text extraction passed on a digitally composed bilingual PDF.

Three OCR samples produced normalized CER of 10.5%, 26.3% and 47.8%, and WER of 28.6%, 42.9% and 50%. Exact ordered lines did not match in any sample. These small samples show that review is necessary and are insufficient to establish quality on UAE judgments. Docling was reviewed at source level and not run. [Measurements](parser-evaluation-results.json)
