# Rollback and recovery

The last tested application checkpoint before release metadata is `c416334407d426c05c0c51cba657c355a0978e21`. The recovery branch points to it. A local bundle was created and verified with Git. Prior hosted deployment IDs are unknown and no hosted database migration took place.

Recover the code by checking out the reviewed recovery ref locally and running the synthetic suite. For any later Vercel rollback, select the prior verified protected Preview, confirm its deployed SHA, validate its allowed frontend origin and match it to the authorized backend version. Verify sign-in and scoped reads after switching. Qualify backward database compatibility before any backend replacement. Keep immutable records and application data intact. Use the Phase 4D quarantine and restoration scripts for the reviewed isolated migration procedure.
