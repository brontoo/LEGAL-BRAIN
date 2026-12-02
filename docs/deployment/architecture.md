# Deployment architecture

| Component | Source | Evaluation target |
| --- | --- | --- |
| Browser and same-origin API proxy | `frontend/` using Next.js 16.3.6 and `package-lock.json` | Vercel Next.js project |
| Application and APIs | `main:app` using FastAPI and Python 3.12 | Approved persistent backend service over TLS |
| OCR and evidence derivatives | `knowledge/parser.py`, `studio/render.py`, `workpapers/exchange.py` | Local Tesseract English/Arabic data, MuPDF, python-docx and openpyxl on the backend |
| Operational records and search | Existing LEGAL-BRAIN Supabase project, pgvector, scoped roles and migrations | Authoritative corpus in `public`, private enterprise schema, separate synthetic evaluation organization |
| Durable work | `enterprise.worker` and `knowledge.worker` | Separate service identities and worker runtime |

The browser only calls the Next.js proxy. The proxy forwards short-lived scoped sessions to FastAPI using server-only configuration. The container build includes Tesseract, Poppler and CPU PyTorch. See [backend assessment](backend-hosting.md) for why the existing backend is unsuitable for an unqualified Vercel Functions conversion.
