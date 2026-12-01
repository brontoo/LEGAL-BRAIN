# Implementation baseline

Starting branch `work` at `57e6cb941241e6c8e2070d7249f307f0d8cd4607`, equal to remote main. The dedicated branch `feature/phase3b-enterprise-foundation` had no local or remote competing branch and was created from that SHA. The Phase 3A package was untracked at the start. Its 30 files were checksum-recorded and preserved for separate disposition. No other starting worktree changes were present.

Fresh Phase 3B.0 baseline was 1,584 passing offline Python tests, 45 frontend contract checks and passing lint, using Python 3.12.14 and Node 24.22.3. Existing project dependencies were present in .venv and frontend/node_modules. The SQL runtime adds psycopg 3.3.3 and explicitly pins PyJWT 2.15.1 with cryptographic support. The pinned pgserver package was used only for a disposable PostgreSQL test cluster.

The historical `office_test` import executes a Swarmmy provider workflow at import, and the full-venv `smart_office` import meets the historical suite’s fake Pydantic module via Google GenAI and expects ConfigDict. Neither is imported by enterprise HTTP or the worker. Both optional entry points are outside the enterprise release baseline. [Current results](15-regression-test-results.md)
