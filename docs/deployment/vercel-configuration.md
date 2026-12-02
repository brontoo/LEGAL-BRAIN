# Vercel configuration

The requested team is `elavukatoo-7058s-projects` and intended project slug is `legal-brain`. Account and project access remain unverified. The network proxy returned a CONNECT 403 on the Vercel dashboard, API and official documentation endpoints, and the session had no Vercel token or authenticated connection.

After access is restored, verify the team and inspect the project slug before creating a new project. Link the GitHub repository using Vercel's Git integration and deploy `release/vercel-integration` as a protected Preview. Use `frontend/` as Root Directory, Next.js as Framework, `npm ci` for installation and `npm run build` for building. Use a supported Node 24 runtime, matching local verification, and leave the output directory to Next.js. The repository root has a pre-existing multi-service config. It is outside the selected frontend directory. Configure no application deployment from repository root.

Set server variables through Vercel and its authorized backend service. Use the exact protected Preview origin accepted by same-origin checks. Keep `NEXT_PUBLIC_LEGAL_BRAIN_DEMO=false`. Confirm Preview protection, exact Git SHA, backend connectivity and approved synthetic accounts before allowing testers. Keep updates Git-connected and use protection on future branch previews. The automatic Git trigger and hosted deployment were blocked.

## Resume in the authorized local session

Use official Vercel sign-in and confirm the team and its project before making a change. Confirm Fly ownership with its authorized organization and confirm the target Supabase project is synthetic before applying SQL. Set credentials in the provider secret stores. Use the GitHub integration to create a protected Preview of the verified checkpoint `fcd0445b9dbaa085afc6a2ea9858bd28e500ef5a` on `release/vercel-integration`. The release branch may also carry a later, documentation-only retry record. Record the actual Git SHA in Vercel deployment metadata. Keep production promotion disabled.

Use the protected Preview URL as the exact allowed frontend origin. Before enabling tester access, verify the backend and database identities, application sign-in, SameSite/HttpOnly/Secure cookies, scoped data access and a leased worker job. Confirm the Git-triggered build using provider metadata. Keep data synthetic throughout.

[Requested team](https://vercel.com/elavukatoo-7058s-projects) · [Environment inventory](environment-variables.md)
