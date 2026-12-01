# Document processing and provenance

Parsing runs in a subprocess with wall-clock, address-space, CPU, raster and archive limits. PDF uses PyMuPDF for embedded text and Tesseract for sparse pages. DOCX reads bounded ZIP and XML trees without unpacking to disk. HTML is treated as text after removing active/embedded elements. Parsed pages retain original extracted text and parser method/version. Where a format has no stable physical pagination, the logical section is labeled explicitly.

Each indexed slice has original page offsets, source version and content SHA-256. Bounding boxes, robust multicolumn structure and reliable OCR confidence were unavailable in the exercised path. The source viewer presents original extracted text without claiming positional highlights. [Parser](../../../knowledge/parser.py) · [Parser tests](../../../scripts/test_knowledge_parser.py)
