# Backend hosting

The backend imports CPU PyTorch, transformers and a multilingual embedding runtime. The local torch and transformer package directories measured about 770 MiB and 107 MiB. This does not measure a deployable function bundle. Archive extraction depends on native Tesseract and language packs. FastAPI also handles streaming writing, binary exports and bounded private uploads. Persistent jobs need a separately authorized long-running process.

Use the existing `Dockerfile` for the candidate application boundary. Review actual host memory, native packages, job persistence, temporary file sizes, proxy buffering, stable model caches and network isolation before deployment. `fly.toml` identifies an existing app slug and a stopped-when-idle 1 GiB configuration. Connectivity and service identity could not be verified. The configured Fly resources are unqualified for this release. Local Office rendering is an evaluation tool, and application exports use Python and MuPDF.

Direct requests to the official runtime docs were blocked by Cloud egress. Account-specific function limits and an actual FastAPI serverless bundle were unverified. This release keeps the backend intact and leaves hosting blocked pending an authorized service and budget.

[FastAPI hosted framework](https://vercel.com/docs/frameworks/backend/fastapi) · [Vercel function limits](https://vercel.com/docs/functions/limitations)
