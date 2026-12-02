# LEGAL BRAIN deployment

The release branch preserves the reviewed Phase 4D application and its history. The protected Vercel Preview is connected to GitHub. Hosted qualification uses the existing LEGAL-BRAIN Supabase project as the authoritative legal repository and limits synthetic operational writes to a separately scoped evaluation organization. Backend activation depends on recovery verification, scoped database access and approved Fly resources.

[Project state](../enterprise-legal-os/PROJECT-STATE.md) · [GitHub synchronization](github-synchronization.md) · [Vercel settings](vercel-configuration.md) · [Architecture](architecture.md) · [Runtime configuration](environment-variables.md) · [Release status](deployment-completion-report.md)

## Local evaluation

Use the [disposable PostgreSQL fixture and private preview instructions](../enterprise-legal-os/phase4d/README.md). The fixture binds to loopback and uses local synthetic sign-in. Use the [validation commands](deployment-validation.md) before changing the release branch. Review hosted authentication and isolation again after all external dependencies are available.
