# Backend hosting

The backend imports CPU PyTorch, transformers and a multilingual embedding runtime. The local torch and transformer package directories measured about 770 MiB and 107 MiB. This does not measure a deployable function bundle. Archive extraction depends on native Tesseract and language packs. FastAPI also handles streaming writing, binary exports and bounded private uploads. Persistent jobs need a separately authorized long-running process.

Use the existing `Dockerfile` for the candidate application boundary. Review actual host memory, native packages, job persistence, temporary file sizes, proxy buffering, stable model caches and network isolation before deployment. `fly.toml` identifies an existing app slug and a stopped-when-idle 1 GiB configuration. Connectivity and service identity could not be verified. The configured Fly resources are unqualified for this release. Local Office rendering is an evaluation tool, and application exports use Python and MuPDF.

Direct requests to the official runtime docs were blocked by Cloud egress. Account-specific function limits and an actual FastAPI serverless bundle were unverified. This release keeps the backend intact and leaves hosting blocked pending an authorized service and budget.

[FastAPI hosted framework](https://vercel.com/docs/frameworks/backend/fastapi) · [Vercel function limits](https://vercel.com/docs/functions/limitations)

## Fly.io qualification

`fly.toml` declares the web process on port 8080, idle autostop and a 1 GiB shared VM. The Docker entrypoint runs Uvicorn, and the build installs Arabic and English Tesseract and Poppler. This qualifies the service layout for further testing. In-memory E5 inference, cache persistence, private export storage, streamed responses, cold starts and resource sizing remain open. Treat the declared 1 GiB as unqualified for E5. Verify machine and volume use with the approved organization's Fly credentials before replacing or resizing anything.

`python -m enterprise.worker` processes one leased job or eligible reminder and exits. The `--serve` option polls serially for hosted work and uses `LEGAL_BRAIN_WORKER_DATABASE_URL`. Keep this credential in a private worker service. The existing Fly configuration schedules no worker. The `knowledge.worker` command explicitly requires a disposable Unix-socket database. Connect the hosted Knowledge Hub to the existing corpus using the [reviewed source integration boundary](database-configuration.md). Keep live providers disconnected.

The December 3 local image build measured 2,044,754,072 bytes. Under a 1 GiB limit the core imports and document parser worked with no network. These tests did not load E5 weights or verify sustained worker, streaming, storage or cold-start performance on Fly. [Container validation](deployment-validation.md)
