# LEGAL BRAIN — release pipeline (GitHub → Vercel → Fly)

Runs one release end to end: commit, push `main`, deploy the frontend to Vercel
production, rebuild and roll the FastAPI image on Fly, then verify the live
domains.

## Usage

```powershell
# from the repository root
pwsh -File scripts/release.ps1 -Message "fix: map review/redraft stages to their desks"
```

Options:

| Flag | Effect |
|---|---|
| `-SkipVercel` | Git + Fly only |
| `-SkipFly` | Git + Vercel only |
| `-FlyWaitSeconds 900` | Longer roll-out wait (default 600) |
| `-AllowEmpty` | Push without a new commit (re-deploy current `main`) |

Exit code `0` only when every enabled target reported success **and** the live
checks passed.

## What it does, in order

1. **Git preflight** — must be on `main`, no unstaged merge state; stages,
   commits with the given message, pushes to `origin main`, records the SHA.
2. **Vercel** — `vercel deploy --prod` from `frontend` (project
   `elavukatoo-7058s-projects/legal-brain`, root `frontend`). The CLI build is
   authoritative; the project is not relied on for a Git auto-trigger.
3. **Fly build** — `flyctl deploy -c fly.preview.toml --remote-only
   --build-only --push --image-label release-<sha>`. `--build-only` without
   `--push` builds locally on the remote builder but leaves the image out of the
   registry, and the release step then fails with
   `Could not find image "registry.fly.io/…"`. A failed build never touches the
   running machine.
4. **Fly release** — `flyctl deploy --image registry.fly.io/legal-brain-preview-api:release-<sha>`
   which rolls machine `48ee74dc0e5938` in `sin`.
5. **Live verification** —
   - `https://legal-brain-preview-api.fly.dev/health` → 200 `{"status":"ok"}`
   - `https://legal-brain-six.vercel.app/api/health` → 200 `{"status":"ok"}`
   - the primary domain serves the deployment id just produced (read from the
     page HTML `dpl_…` marker), so a stale alias cannot pass.

## Why CLI and not Git auto-deploy

Every production deployment observed in the Vercel project was created by the
CLI user, not by a Git trigger, and the runbook keeps automatic promotion
paused. The pipeline therefore treats the CLI deploy as the source of deployment
truth, and the Git push as the source-of-truth for the code itself. If a Git
trigger is enabled later the result is a duplicate build, not a wrong release.

## Rollback

```powershell
# frontend
vercel rollback --scope elavukatoo-7058s-projects

# backend — previous image is still in the registry
flyctl deploy -c fly.preview.toml --image registry.fly.io/legal-brain-preview-api:<previous-label>
```

Keep the previous `release-<sha>` label and the previous Vercel deployment URL in
the release report until the next release passes acceptance.
