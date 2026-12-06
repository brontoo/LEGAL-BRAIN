# LEGAL BRAIN deployment

Follow the [authoritative production runbook](production.md) for all releases. The earlier deployment reports record their individual checkpoints.

[Project state](../enterprise-legal-os/PROJECT-STATE.md) · [GitHub synchronization](github-synchronization.md) · [Vercel settings](vercel-configuration.md) · [Architecture](architecture.md) · [Runtime configuration](environment-variables.md) · [Release status](deployment-completion-report.md)

## Local evaluation

Use the [disposable PostgreSQL fixture and private preview instructions](../enterprise-legal-os/phase4d/README.md). The fixture binds to loopback and uses local synthetic sign-in. Use the [validation commands](deployment-validation.md) before changing the release branch. Review hosted authentication and isolation again after all external dependencies are available.
