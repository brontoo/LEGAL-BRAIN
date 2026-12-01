# User interface

The workspace offers a light, muted-blue surface, Arabic RTL, English LTR, nested proceedings, scannable records, evidence preview, and focus mode. Compact module tabs scroll on small screens. Local acceptance uses Chromium against the real authenticated BFF. [UI](../../../frontend/app/litigation/workspace.tsx) · [Browser script](../../../scripts/smoke_litigation.py)

The browser run captured 29 screens and downloaded a synthetic Excel register. It exercised intake, file upload, exact evidence preview, read-only history, all major matter sections, delegation to أبو الدفوع and the Studio link. The 390-pixel Arabic dashboard passed the horizontal overflow check after the shared sidebar was collapsed for small screens.
