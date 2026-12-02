-- Synthetic Legal Mail Center. Apply after Phase 4B.
begin;
set local search_path=legal_brain,pg_catalog;

insert into permissions values ('mail.read'),('mail.manage'),('mail.review');
insert into role_permissions values ('reader','mail.read'),('advisor','mail.read'),
 ('advisor','mail.manage'),('advisor','mail.review'),('administrator','mail.read'),('administrator','mail.manage');

create table mail_boxes (
 org_id uuid not null, entity_id uuid not null, id uuid not null, created_by uuid not null,
 provider text not null check(provider in ('gmail','graph')), address text not null check(address ~ '^[a-z0-9][a-z0-9.!_+\-]{0,63}@example\.invalid$'),
 label text not null, consent text not null check(length(consent)>0), consent_at timestamptz not null default now(),
 revoked_at timestamptz, cursor text,
 primary key(org_id,entity_id,id), unique(org_id,entity_id,provider,address),
 foreign key(org_id,entity_id) references entities,
 foreign key(org_id,created_by) references memberships
);
create table mail_grants (
 org_id uuid not null, entity_id uuid not null, mailbox_id uuid not null, member_id uuid not null,
 role text not null check(role in ('reader','operator','reviewer')),
 primary key(org_id,entity_id,mailbox_id,member_id),
 foreign key(org_id,entity_id,mailbox_id) references mail_boxes,
 foreign key(org_id,member_id) references memberships
);
create table mail_items (
 org_id uuid not null, entity_id uuid not null, mailbox_id uuid not null, id uuid not null,
 provider_id text not null, current_revision integer not null check(current_revision>0),
 current_digest text not null check(current_digest ~ '^[a-f0-9]{64}$'),
 primary key(org_id,entity_id,mailbox_id,id), unique(org_id,entity_id,mailbox_id,provider_id),
 foreign key(org_id,entity_id,mailbox_id) references mail_boxes
);
create table mail_versions (
 org_id uuid not null, entity_id uuid not null, mailbox_id uuid not null, message_id uuid not null,
 revision integer not null check(revision>0), digest text not null check(digest ~ '^[a-f0-9]{64}$'),
 thread text not null, sender text not null, recipients jsonb not null, received_at timestamptz not null,
 subject text not null, body text not null check(length(body)<=40000), withdrawn boolean not null,
 primary key(org_id,entity_id,mailbox_id,message_id,revision),
 foreign key(org_id,entity_id,mailbox_id,message_id) references mail_items
);
alter table mail_items add foreign key(org_id,entity_id,mailbox_id,id,current_revision)
 references mail_versions(org_id,entity_id,mailbox_id,message_id,revision) deferrable initially deferred;
create table mail_attachments (
 org_id uuid not null, entity_id uuid not null, mailbox_id uuid not null, message_id uuid not null, revision integer not null,
 id uuid not null, filename text not null, mime text not null, digest text not null check(digest ~ '^[a-f0-9]{64}$'),
 preview text, state text not null check(state in ('quarantined','released','blocked')),
 primary key(org_id,entity_id,mailbox_id,message_id,revision,id),
 foreign key(org_id,entity_id,mailbox_id,message_id,revision) references mail_versions
);
create table mail_records (
 org_id uuid not null, entity_id uuid not null, mailbox_id uuid not null, message_id uuid not null, revision integer not null,
 id uuid not null, actor uuid not null, reviewer uuid, review_reason text,
 kind text not null check(kind in ('analysis','followup','link')),
 state text not null check(state in ('candidate','confirmed','rejected','completed')),
 payload jsonb not null check(jsonb_typeof(payload)='object'),
 target_kind text check(target_kind in ('matter','proceeding','contract')),
 target_matter uuid, target_proceeding uuid, target_contract uuid,
 created_at timestamptz not null default now(),
 primary key(org_id,entity_id,mailbox_id,message_id,revision,id),
 foreign key(org_id,entity_id,mailbox_id,message_id,revision) references mail_versions,
 foreign key(org_id,actor) references memberships, foreign key(org_id,reviewer) references memberships,
 foreign key(org_id,entity_id,target_matter) references matters,
 foreign key(org_id,entity_id,target_matter,target_proceeding) references lit_proceedings,
 foreign key(org_id,entity_id,target_contract) references clm_contracts,
 check((kind='link')=(target_kind is not null)),
 check((target_kind='matter' and target_matter is not null and target_proceeding is null and target_contract is null)
   or (target_kind='proceeding' and target_matter is not null and target_proceeding is not null and target_contract is null)
   or (target_kind='contract' and target_contract is not null and target_matter is null and target_proceeding is null)
   or (target_kind is null and num_nonnulls(target_matter,target_proceeding,target_contract)=0))
);
create table mail_drafts (
 org_id uuid not null, entity_id uuid not null, mailbox_id uuid not null, message_id uuid not null, revision integer not null,
 id uuid not null, author uuid not null, reviewer uuid, prior_id uuid,
 envelope jsonb not null check(jsonb_typeof(envelope)='object'), digest text not null check(digest ~ '^[a-f0-9]{64}$'),
 state text not null default 'draft' check(state in ('draft','pending','approved','queued','simulated','cancelled','rejected','superseded')),
 approved_at timestamptz, decided_reason text, simulated_at timestamptz, created_at timestamptz not null default now(),
 primary key(org_id,entity_id,mailbox_id,message_id,revision,id),
 foreign key(org_id,entity_id,mailbox_id,message_id,revision) references mail_versions,
 foreign key(org_id,entity_id,mailbox_id,message_id,revision,prior_id) references mail_drafts,
 foreign key(org_id,author) references memberships, foreign key(org_id,reviewer) references memberships,
 check(reviewer is distinct from author)
);
create index mail_queue on mail_drafts(created_at) where state='queued';
create index mail_versions_register on mail_versions(org_id,entity_id,received_at desc);
create unique index mail_analysis_once on mail_records(org_id,entity_id,mailbox_id,message_id,revision)
 where kind='analysis';
create index mail_records_message on mail_records(org_id,entity_id,mailbox_id,message_id,revision,kind);

create function mail_actor(o uuid,e uuid,b uuid, who uuid, operation text) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.mail_boxes x where (x.org_id,x.entity_id,x.id)=(o,e,b)
 and x.revoked_at is null and legal_brain.clm_member(o,e,null,who,case operation
     when 'review' then 'mail.review' when 'read' then 'mail.read' else 'mail.manage' end)
 and (operation<>'review' and x.created_by=who or exists(select from legal_brain.mail_grants g
    where (g.org_id,g.entity_id,g.mailbox_id,g.member_id)=(o,e,b,who) and
    case operation when 'review' then g.role='reviewer' when 'operate' then g.role='operator'
    when 'read' then true else false end)))
$$;
create function mail_box_access(o uuid,e uuid,b uuid, operation text) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select has_function_privilege('legal_brain_worker','legal_brain.mail_simulate_outbound()','EXECUTE')
 and legal_brain.allowed(o,e,null,'mail.read') and legal_brain.mail_actor(o,e,b,legal_brain.actor(),operation)
$$;
create function mail_current(o uuid,e uuid,b uuid,m uuid,r int) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.mail_items i join legal_brain.mail_versions v
 on (v.org_id,v.entity_id,v.mailbox_id,v.message_id,v.revision)=(i.org_id,i.entity_id,i.mailbox_id,i.id,i.current_revision)
 where (i.org_id,i.entity_id,i.mailbox_id,i.id,i.current_revision)=(o,e,b,m,r) and not v.withdrawn)
$$;
create function mail_source(o uuid,e uuid,b uuid,m uuid,r int) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.mail_box_access(o,e,b,'read') and legal_brain.mail_current(o,e,b,m,r)
$$;
create function mail_target(o uuid,e uuid,k text,m uuid,p uuid,c uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select case k when 'matter' then legal_brain.allowed(o,e,m,'matter.read')
 when 'proceeding' then legal_brain.lit_proceeding_access(o,e,m,p)
 when 'contract' then legal_brain.clm_access(o,e,c,'clm.read') else k is null end
$$;

do $$
declare relation_name text;
begin
 foreach relation_name in array array['mail_boxes','mail_grants','mail_items','mail_versions','mail_attachments','mail_records','mail_drafts']
 loop execute format('alter table legal_brain.%I enable row level security',relation_name); end loop;
end $$;
create policy boxes_read on mail_boxes for select to legal_brain_app using(mail_box_access(org_id,entity_id,id,'read'));
create policy boxes_insert on mail_boxes for insert to legal_brain_app with check(
 created_by=legal_brain.actor() and legal_brain.allowed(org_id,entity_id,null,'mail.manage'));
create policy boxes_update on mail_boxes for update to legal_brain_app using(mail_box_access(org_id,entity_id,id,'admin'))
 with check(created_by=legal_brain.actor() and legal_brain.allowed(org_id,entity_id,null,'mail.manage'));
create policy grants_read on mail_grants for select to legal_brain_app using(mail_box_access(org_id,entity_id,mailbox_id,'admin'));
create policy grants_write on mail_grants for all to legal_brain_app using(mail_box_access(org_id,entity_id,mailbox_id,'admin'))
 with check(mail_box_access(org_id,entity_id,mailbox_id,'admin') and member_id<>legal_brain.actor());
create policy items_read on mail_items for select to legal_brain_app using(mail_box_access(org_id,entity_id,mailbox_id,'operate'));
create policy items_insert on mail_items for insert to legal_brain_app with check(mail_box_access(org_id,entity_id,mailbox_id,'operate'));
create policy items_update on mail_items for update to legal_brain_app using(mail_box_access(org_id,entity_id,mailbox_id,'operate'));
create policy versions_read on mail_versions for select to legal_brain_app using(mail_source(org_id,entity_id,mailbox_id,message_id,revision));
create policy versions_insert on mail_versions for insert to legal_brain_app with check(mail_box_access(org_id,entity_id,mailbox_id,'operate'));
create policy attachments_read on mail_attachments for select to legal_brain_app using(mail_source(org_id,entity_id,mailbox_id,message_id,revision));
create policy attachments_insert on mail_attachments for insert to legal_brain_app with check(mail_box_access(org_id,entity_id,mailbox_id,'operate'));
create policy attachments_update on mail_attachments for update to legal_brain_app using(
 mail_source(org_id,entity_id,mailbox_id,message_id,revision) and mail_box_access(org_id,entity_id,mailbox_id,'review'));
create policy records_read on mail_records for select to legal_brain_app using(mail_source(org_id,entity_id,mailbox_id,message_id,revision)
 and mail_target(org_id,entity_id,target_kind,target_matter,target_proceeding,target_contract));
create policy records_insert on mail_records for insert to legal_brain_app with check(
 actor=legal_brain.actor() and mail_source(org_id,entity_id,mailbox_id,message_id,revision)
 and mail_box_access(org_id,entity_id,mailbox_id,'operate')
 and mail_target(org_id,entity_id,target_kind,target_matter,target_proceeding,target_contract));
create policy records_update on mail_records for update to legal_brain_app using(
 mail_source(org_id,entity_id,mailbox_id,message_id,revision)
 and mail_target(org_id,entity_id,target_kind,target_matter,target_proceeding,target_contract)
 and (mail_box_access(org_id,entity_id,mailbox_id,'review') or mail_box_access(org_id,entity_id,mailbox_id,'operate')));
create policy drafts_read on mail_drafts for select to legal_brain_app using(
 mail_source(org_id,entity_id,mailbox_id,message_id,revision) and
 (author=legal_brain.actor() or mail_box_access(org_id,entity_id,mailbox_id,'review')));
create policy drafts_insert on mail_drafts for insert to legal_brain_app with check(author=legal_brain.actor()
 and mail_source(org_id,entity_id,mailbox_id,message_id,revision) and mail_box_access(org_id,entity_id,mailbox_id,'operate'));
create policy drafts_update on mail_drafts for update to legal_brain_app using(
 mail_source(org_id,entity_id,mailbox_id,message_id,revision) and
 (author=legal_brain.actor() and mail_box_access(org_id,entity_id,mailbox_id,'operate')
 or mail_box_access(org_id,entity_id,mailbox_id,'review')));

grant select,insert on mail_boxes,mail_items,mail_versions,mail_attachments,mail_records,mail_drafts to legal_brain_app;
grant select,insert,update,delete on mail_grants to legal_brain_app;
grant update(cursor,revoked_at) on mail_boxes to legal_brain_app;
grant update(current_revision,current_digest) on mail_items to legal_brain_app;
grant update(state) on mail_attachments to legal_brain_app;
grant update(state,reviewer,review_reason) on mail_records to legal_brain_app;
grant update(state,reviewer,approved_at,decided_reason) on mail_drafts to legal_brain_app;

-- Attachment bytes have a separate access path. Only released, exact-version text can leave this function.
revoke select on mail_attachments from legal_brain_app;
grant select(org_id,entity_id,mailbox_id,message_id,revision,id,filename,mime,digest,state) on mail_attachments to legal_brain_app;
create function mail_attachment(o uuid,e uuid,b uuid,m uuid,r int,a uuid) returns text
language sql stable security definer set search_path=pg_catalog as $$
 select x.preview from legal_brain.mail_attachments x where
 (x.org_id,x.entity_id,x.mailbox_id,x.message_id,x.revision,x.id)=(o,e,b,m,r,a)
 and x.state='released' and legal_brain.mail_source(o,e,b,m,r)
$$;

-- Queue consumption has no transport. A successful result is a local simulation receipt.
create function mail_simulate_outbound() returns text
language plpgsql security definer set search_path=pg_catalog as $$
declare d legal_brain.mail_drafts; eligible boolean;
begin
 select x.* into d from legal_brain.mail_drafts x where x.state='queued'
 order by x.created_at,x.id limit 1 for update skip locked;
 if not found then return 'idle'; end if;
 -- Serialize against consent, grants, incremental sync and draft changes on the same mailbox.
 if not pg_try_advisory_xact_lock(pg_catalog.hashtextextended(d.mailbox_id::text,62)) then return 'idle'; end if;
 eligible := d.reviewer is not null and d.approved_at > statement_timestamp()-interval '24 hours'
   and legal_brain.mail_actor(d.org_id,d.entity_id,d.mailbox_id,d.author,'operate')
   and legal_brain.mail_actor(d.org_id,d.entity_id,d.mailbox_id,d.reviewer,'review')
   and legal_brain.mail_current(d.org_id,d.entity_id,d.mailbox_id,d.message_id,d.revision)
   and d.digest=encode(sha256(convert_to(d.envelope::text,'UTF8')),'hex')
   and exists(select from legal_brain.mail_boxes b join legal_brain.mail_versions v
     on (v.org_id,v.entity_id,v.mailbox_id)=(b.org_id,b.entity_id,b.id)
     where (v.org_id,v.entity_id,v.mailbox_id,v.message_id,v.revision)=(d.org_id,d.entity_id,d.mailbox_id,d.message_id,d.revision)
     and d.envelope->>'sender'=b.address and d.envelope->>'source_digest'=v.digest)
   and d.envelope->'recipients' <> '[]'::jsonb
   and not exists(select from jsonb_array_elements_text(d.envelope->'recipients') r(address)
     where r.address !~ '^[a-z0-9][a-z0-9.!_+\-]{0,63}@example\.invalid$')
   and not exists(select from jsonb_array_elements(d.envelope->'attachments') a
     where not exists(select from legal_brain.mail_attachments x
       where (x.org_id,x.entity_id,x.mailbox_id,x.message_id,x.revision)=(d.org_id,d.entity_id,d.mailbox_id,d.message_id,d.revision)
        and x.id::text=a->>'id' and x.digest=a->>'digest' and x.state='released'));
 update legal_brain.mail_drafts set state=case when eligible then 'simulated' else 'cancelled' end,
   simulated_at=case when eligible then statement_timestamp() else null end
 where (org_id,entity_id,mailbox_id,message_id,revision,id)=(d.org_id,d.entity_id,d.mailbox_id,d.message_id,d.revision,d.id);
 insert into legal_brain.audit_events(org_id,user_id,entity_id,target_id,request_id,operation,outcome)
 values(d.org_id,d.author,d.entity_id,d.id,gen_random_uuid(),'mail.outbound_simulation',case when eligible then 'allow' else 'denied' end);
 return case when eligible then 'mail_simulated' else 'mail_cancelled' end;
end $$;

revoke execute on function mail_actor(uuid,uuid,uuid,uuid,text),mail_box_access(uuid,uuid,uuid,text),
 mail_current(uuid,uuid,uuid,uuid,int),mail_source(uuid,uuid,uuid,uuid,int),
 mail_target(uuid,uuid,text,uuid,uuid,uuid),mail_attachment(uuid,uuid,uuid,uuid,int,uuid),
 mail_simulate_outbound() from public;
grant execute on function mail_box_access(uuid,uuid,uuid,text),mail_source(uuid,uuid,uuid,uuid,int),
 mail_target(uuid,uuid,text,uuid,uuid,uuid),mail_attachment(uuid,uuid,uuid,uuid,int,uuid) to legal_brain_app;
grant execute on function mail_simulate_outbound() to legal_brain_worker;
commit;
