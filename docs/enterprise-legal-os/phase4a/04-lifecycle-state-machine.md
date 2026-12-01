# Lifecycle state machine

The intake request can be accepted, assigned, returned, clarified, converted or cancelled. Contract transitions use a fixed directed graph and optimistic contract revision under an advisory lock. Legal review requires an exact working version. Internal approval requires a human-confirmed review for that version and a counterparty. Pending execution requires every configured stage on that version, with a separate historical signed-import path. Executed requires independently confirmed registration. Active requires a reached effective or commencement date. Expiry, renewal, termination, closeout and archive have separate guards.

The database trigger protects the signed version once recorded. Office activity cannot trigger approvals, execution or activation. [Transition matrix](lifecycle-transition-matrix.json) · [Transition command](../../../clm/api.py)
