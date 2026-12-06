# Deployment environment inventory

Supply credentials through approved secret management. The protected Preview uses separate scoped runtime identities on the authoritative Supabase project after its backup and migration gates pass. Synthetic writes belong to the evaluation organization. Local fixture bindings remain available.

| Name | Runtime | Sensitivity and evaluation requirement |
| --- | --- | --- |
| `BACKEND_URL` | Next.js server | Private HTTPS origin for the authorized backend. Required for the connected Preview. |
| `LEGAL_BRAIN_APP_ORIGIN` | Next.js server | Exact accepted HTTPS frontend origin. Required for mutations in production builds. |
| `LEGAL_BRAIN_INGRESS_KEY` | Next.js server and FastAPI | Shared server-only secret of at least 32 characters. Required for sign-in and backend startup. |
| `LEGAL_BRAIN_AUTH_ISSUER` | FastAPI | Approved synthetic identity issuer URL. Required. |
| `LEGAL_BRAIN_AUTH_PUBLISHABLE_KEY` | FastAPI | Identity provider publishable key, kept on the server. Required. |
| `LEGAL_BRAIN_DATABASE_URL` | FastAPI | TLS connection credential for the restricted runtime role. Required. |
| `LEGAL_BRAIN_WORKER_DATABASE_URL` | Background worker | TLS credential with only worker grants. Required for hosted jobs. |
| `LEGAL_BRAIN_SYNC_DATABASE_URL` | Knowledge worker | Separate scoped TLS credential. Only for an approved synthetic sync service. |
| `APP_ENV`, `ENVIRONMENT`, `NODE_ENV`, `REQUIRE_API_TOKEN` | Backend startup or Next.js | Non-secret environment and startup guards. Require enterprise configuration in hosted mode. Next.js sets `NODE_ENV`. |
| `LEGAL_BRAIN_WORKSPACE_MODE` | Next.js build | Use `protected` for a separate private build. The primary production site is public. The previous demo flag is only a compatibility input for Vercel Preview. |
| `SUPABASE_URL`, `SUPABASE_KEY` | Legacy archive clients | Endpoint and server-only key. Omit for legacy calls unless a synthetic archive is explicitly approved. Never publish service-role keys. |
| `API_TOKEN` | Legacy client compatibility | Secret. Keep blank for this evaluation and use enterprise sign-in. |
| `GOOGLE_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY` | Model integrations | Secrets. Omit without separate synthetic data and provider approval; affected model operations remain unavailable. |
| `TESSDATA_PREFIX` | OCR process | Host path to installed and approved language data if needed. |
| `HF_HOME` | Backend runtime | Writable model cache path, intended for an authorized cached embedding model. |
| `PORT`, `ALLOWED_ORIGINS`, `MAX_HISTORY_TURNS` | FastAPI | Non-secret listener and tuning values. Use exact trusted origins where direct access is required. |
| `ENABLE_LEGAL_SKILLS`, `ENABLE_HYBRID_LEGAL_RETRIEVAL`, `HYBRID_*`, `ENABLE_CLAUSE_INTELLIGENCE`, `ENABLE_CLAUSE_MODEL_ASSISTANCE`, `ENABLE_CLAUSE_ROLE_V2`, `ENABLE_CLAUSE_PRECISION_V3` | Backend | Optional behavior flags. Keep paid or live-assisted workflows off pending approval. |
| `DRIVE_FOLDER_*`, local Google service credentials and provider mailbox configuration | Ingestion and connector tools | Access and routing for external data. Leave unset in the hosted synthetic evaluation. |
| `VERCEL_TOKEN` | Release operator CLI, when needed | Secret managed outside the project. No authenticated Vercel session was present. |

[Backend examples](../../.env.example) · [Next.js examples](../../frontend/.env.local.example)
