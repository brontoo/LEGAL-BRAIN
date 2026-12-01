# Organization and entity model

Schema `legal_brain` stores profiles, organizations, role/capability bindings, memberships, entities with a holding/subsidiary parent, and departments with entity ownership. Explicit entity, department, matter and document grants are independent. Matter rows record entity ownership, creator, lifecycle and creation timestamp. Matter grants also serve as minimum participant access records. Composite foreign keys prevent linking tenant records across organizations.

The authenticated administration API can list and change an existing lower-privilege membership within the selected organization. Baseline identity onboarding, new organizations and special grants require an authorized operator. The design leaves future engagement types and contract register fields to later phases. [Migration](../../../migrations/phase3b_enterprise.sql) · [Endpoints](../../../enterprise/api.py)
