# Document rendering validation

Three fictional specimens cover Arabic defence, English NDA and bilingual referral. The script renders native PDFs, validates DOCX package elements, opens DOCX with local LibreOffice, converts to PDF, then checks A4 dimensions, expected table cells, fonts, page counts, and word bounds. It separately validates and renders the bilingual native revision specimen. The exported pages were inspected as images. [Rendering script](../../../scripts/render_drafting_studio_samples.py) · [Fidelity results](document-fidelity-results.json)

Word authoring fidelity and actual Word accept/reject behavior remain untested. Page breaks and fonts may vary between the two local engines.


Native PDF versus LibreOffice page counts were 1/1 for the Arabic memorandum, 1/2 for the NDA and 2/2 for the bilingual referral. A visual check identified reversed ISO dates and left-positioned RTL paragraphs in the initial render. The renderer was adjusted and the synthetic specimens were rerendered. All inspected render paths had zero out-of-page text words. The bilingual sample includes an explicit page break between languages.
