# LEGAL BRAIN deployment

The release branch preserves the reviewed Phase 4D application and its history. The intended hosted environment is an authenticated synthetic evaluation. The Cloud host could reach GitHub but its network proxy denied Vercel and Fly requests. This session had no authenticated Vercel identity or approved hosted synthetic backend and database.

[Project state](../enterprise-legal-os/PROJECT-STATE.md) · [GitHub synchronization](github-synchronization.md) · [Vercel settings](vercel-configuration.md) · [Architecture](architecture.md) · [Runtime configuration](environment-variables.md) · [Release status](deployment-completion-report.md)

## Local evaluation

Use the [disposable PostgreSQL fixture and private preview instructions](../enterprise-legal-os/phase4d/README.md). The fixture binds to loopback and uses local synthetic sign-in. Use the [validation commands](deployment-validation.md) before changing the release branch. Review hosted authentication and isolation again after all external dependencies are available.
