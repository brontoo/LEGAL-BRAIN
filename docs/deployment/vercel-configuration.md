# Vercel configuration

The requested team is `elavukatoo-7058s-projects` and intended project slug is `legal-brain`. Account and project access remain unverified. The network proxy returned a CONNECT 403 on the Vercel dashboard, API and official documentation endpoints, and the session had no Vercel token or authenticated connection.

After access is restored, verify the team and inspect the project slug before creating a new project. Link the GitHub repository using Vercel's Git integration and deploy `release/vercel-integration` as a protected Preview. Use `frontend/` as Root Directory, Next.js as Framework, `npm ci` for installation and `npm run build` for building. Use a supported Node 24 runtime, matching local verification, and leave the output directory to Next.js. The repository root has a pre-existing multi-service config. It is outside the selected frontend directory. Configure no application deployment from repository root.

Set server variables through Vercel and its authorized backend service. Use the exact protected Preview origin accepted by same-origin checks. Keep `NEXT_PUBLIC_LEGAL_BRAIN_DEMO=false`. Confirm Preview protection, exact Git SHA, backend connectivity and approved synthetic accounts before allowing testers. Keep updates Git-connected and use protection on future branch previews. The automatic Git trigger and hosted deployment were blocked.

[Requested team](https://vercel.com/elavukatoo-7058s-projects) · [Environment inventory](environment-variables.md)
