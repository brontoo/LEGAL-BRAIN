-- Shared agent memory: scope-bound, source-bound and owner-bound.
--
-- What this adds: a store one specialist can write and another session can read,
-- without loosening anything. A row carries the org/entity/matter it belongs to,
-- the profile that wrote it, and the exact archive sources it was derived from.
-- Reads run through the same row-level policy as every other table, and the
-- application re-checks every source with the caller's own permissions before
-- returning a row, so a revoked document takes its memory with it.
--
-- The open-access identity is shared by every anonymous visitor, so its rows are
-- pinned to the browser session that wrote them (session_digest). An anonymous
-- visitor therefore never sees another visitor's memory, and never reads memory
-- derived from material it cannot open.
--
-- Additive only: one new table, two capabilities, grants and policies. No
-- existing table or row is touched.
begin;
set local search_path = legal_brain, public, extensions, pg_catalog;

insert into permissions values ('memory.read'), ('memory.write') on conflict do nothing;
insert into role_permissions
  select role_id, 'memory.read' from role_permissions where permission_id = 'conversation.write'
  on conflict do nothing;
insert into role_permissions
  select role_id, 'memory.write' from role_permissions where permission_id = 'conversation.write'
  on conflict do nothing;

create table memory_entries (
  org_id uuid not null,
  id uuid not null default gen_random_uuid(),
  entity_id uuid,
  matter_id uuid,
  user_id uuid not null,
  -- Null for a signed-in profile (memory follows the person); set for the shared
  -- open-access identity, so anonymous rows stay inside one browser session.
  session_digest text check (session_digest is null or session_digest ~ '^[0-9a-f]{64}$'),
  agent text not null check (length(agent) between 1 and 64),
  kind text not null default 'note' check (kind in ('note','fact','preference','open_item','decision')),
  body text not null check (length(btrim(body)) between 1 and 4000),
  sources bigint[] not null default '{}' check (cardinality(sources) <= 4000),
  created_at timestamptz not null default now(),
  primary key (org_id, id),
  foreign key (org_id, user_id) references memberships,
  foreign key (org_id, entity_id) references entities,
  foreign key (org_id, entity_id, matter_id) references matters,
  check (matter_id is null or entity_id is not null)
);
create index memory_entries_scope on memory_entries (org_id, entity_id, matter_id, created_at desc, id desc);
create index memory_entries_owner on memory_entries (org_id, user_id, created_at desc);

alter table memory_entries enable row level security;
alter table memory_entries force row level security;

create policy memory_read on memory_entries for select to legal_brain_app using (
  user_id = actor()
  and (session_digest is null or session_digest = current_setting('legal_brain.session', true))
  and entity_id is not distinct from setting_uuid('legal_brain.entity')
  and matter_id is not distinct from setting_uuid('legal_brain.matter')
  and allowed(org_id, entity_id, matter_id, 'memory.read')
);
create policy memory_write on memory_entries for insert to legal_brain_app with check (
  user_id = actor()
  and session_digest is not distinct from nullif(current_setting('legal_brain.memory_session', true), '')
  and entity_id is not distinct from setting_uuid('legal_brain.entity')
  and matter_id is not distinct from setting_uuid('legal_brain.matter')
  and allowed(org_id, entity_id, matter_id, 'memory.write')
);
create policy memory_delete on memory_entries for delete to legal_brain_app using (
  user_id = actor()
  and (session_digest is null or session_digest = current_setting('legal_brain.session', true))
  and allowed(org_id, entity_id, matter_id, 'memory.write')
);

grant select, insert, delete on memory_entries to legal_brain_app;
commit;
