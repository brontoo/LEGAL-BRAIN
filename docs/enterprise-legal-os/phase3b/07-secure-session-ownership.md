# Secure session ownership

Conversations use opaque server-minted IDs and immutable organization/entity/matter/user scope. Each turn authorizes under RLS. The append uses an optimistic revision check and persists bounded recent turns. Expired or wrong-scope sessions fail closed. A logged-out session can no longer be used for API or queued work. Conversation deletion is owner/scoped and intended for this new data store under future configurable retention policy.

SSE `done` adds a server-minted session_id with an owned draft digest and source IDs. Corrections must match that draft and generated content. The BFF passes the frame without buffering. SQL joins enforce source-set checks on later conversations or corrections, and the stream is stopped on a failed current authorization check. Cache reuse outside this store is not implemented. [Conversations](../../../enterprise/conversations.py) · [Revision adapter](../../../enterprise/scoped_data.py)
