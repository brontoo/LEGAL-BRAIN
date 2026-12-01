# Authorization model

Every protected operation needs an active local session, active organization membership and a capability. Entity, matter and department grants narrow access. Confidential documents need a further document grant, including for search and download. Browser selections and headers are scope hints. SQL independently validates relationships and rights. Missing scope or unknown operation fails closed.

Role-to-permission catalog and grants are separate relations. Initial administrator rights are limited to organization membership administration. Advisors perform ordinary legal work, readers have bounded read surfaces and auditors need scope prerequisites for audit rows. Operators provision roles/grants in controlled migrations or administrative operations. No emergency override is implemented. [SQL](../../../migrations/phase3b_enterprise.sql) · [Matrix](authorization-matrix.json)
