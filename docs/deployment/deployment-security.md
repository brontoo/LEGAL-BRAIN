# Deployment security

Gitleaks 8.28.0 reported zero matches in the reviewed tracked tree, reachable release history and the additional history relative to GitHub main. A private archive and sanitized findings were kept outside the release contents. A scanner result does not certify that a historic exposure never occurred. The old README records that an older standalone office script printed a Gemini key prefix. Restrict any retained run logs and rotate credentials known to have been exposed. This audit did not verify provider-side rotation. The audited set introduced no known production credentials or confidential fixture files.

Connected deployment uses application sign-in, scoped cookies, anti-CSRF origin checks, database RLS and source version reauthorization. Never add service keys to public variables. Keep live Drive, mail transport, government portals and unapproved model providers disconnected. Keep Vercel protection on until real access tests pass.

Hosted HTTPS, protection, secrets, backend reachability and externally visible restrictions remain unverified. [Validation and limits](deployment-validation.md)
