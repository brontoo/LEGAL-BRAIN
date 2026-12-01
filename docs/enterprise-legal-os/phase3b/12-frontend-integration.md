# Frontend integration

Login and Foundation provide a compact light workspace with Arabic RTL and English LTR controls. Signed-in users can select an authorized organization and entity, use capability-filtered navigation, see matter/document lists, create a matter, and manage active status for existing members where permitted. The foundation provides distinct denied/expired notices. Existing legal pages retain design and augmented secure navigation. The existing React components and local fonts are reused.

The Next proxy authenticates protected page requests. The API catch-all accepts known verb/path combinations and keeps browser-provided assertions out of forwarded identity. Changes to the isolated demo cannot reach upstream from the demo build. [Foundation](../../../frontend/app/foundation/page.tsx) · [Login](../../../frontend/app/login/page.tsx) · [Proxy](../../../frontend/proxy.ts)
