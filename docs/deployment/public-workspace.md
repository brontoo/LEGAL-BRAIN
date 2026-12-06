# Public workspace without sign-in

The public build opens the home, Legal Assistant, Drafting Studio, Knowledge Hub, Contracts, Litigation, Corporate Affairs, Legal Mail, Workpapers, Legal Operations and Intelligent Law Office without an account. The public modules provide bilingual fictional examples. The Assistant and Drafting Studio return fixed sample responses. Live records, model calls, writes and submissions remain in the protected workspace. The public build ignores application sessions and rejects protected API requests before any backend access.

## Activate the public build on the existing site

1. Confirm the existing Vercel project `legal-brain` under `elavukatoo-7058s-projects`. Record the current production deployment ID as the rollback target.
2. Set `NEXT_PUBLIC_LEGAL_BRAIN_DEMO=true` for the intended public build. This is a build-time switch. Keep it off on protected builds used for confidential operations. Keep existing database policies, backend authentication and private worker credentials in place.
3. Build the approved revision and verify it on a staged deployment. Confirm the homepage, deep links, public module tabs, ten office profiles and that protected API requests fail. Use `python scripts/smoke_public_workspace.py` against a local public production build for reproducible coverage.
4. Promote the verified public build to `https://legal-brain-six.vercel.app/`. Check that Vercel Deployment Protection allows anonymous visits to that exact production domain while preserving protection on staging and private deployments. Verify the home, `/operations`, `/office` and protected API denial from a clean browser.

Protected FastAPI and PostgreSQL services retain their existing configuration. To revert the public interface, use the recorded deployment rollback and restore the previous Production build flag.
