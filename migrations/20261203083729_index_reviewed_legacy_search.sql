begin read write;
set local lock_timeout='3s';

-- Align the search-only copy with retrieval/normalization.py. Original text,
-- provenance, digests, and embeddings remain authoritative.
create function legal_brain.normalize_legacy_search(body text) returns text
language sql immutable strict set search_path=pg_catalog as $$
  select btrim(regexp_replace(regexp_replace(
    translate(lower(normalize(body,NFKC)),
      U&'\0623\0625\0622\0671\0660\0661\0662\0663\0664\0665\0666\0667\0668\0669\06F0\06F1\06F2\06F3\06F4\06F5\06F6\06F7\06F8\06F9',
      U&'\0627\0627\0627\0627' || '01234567890123456789'),
    U&'[\064B-\065F\0670\0640]', '', 'g'), '[[:space:]]+', ' ', 'g'))
$$;
revoke all on function legal_brain.normalize_legacy_search(text)
  from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

create function legal_brain.index_legacy_search() returns trigger
language plpgsql set search_path=pg_catalog as $$
begin
  new.search_text := legal_brain.normalize_legacy_search(new.chunk_content);
  return new;
end
$$;
revoke all on function legal_brain.index_legacy_search()
  from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

create trigger index_legacy_search
before insert on legal_brain.knowledge_chunks
for each row when (new.embedding_profile='legacy-model-unverified'
  and new.search_text is null and new.metadata#>'{phase3c,legacy_locator}' is not null)
execute function legal_brain.index_legacy_search();

-- Reviewed English search terms from the official UAE translations of these
-- four public provisions. Aliases are search terms, never quoted evidence.
with reviewed(locator,reference,terms) as (values
  ('12658','1542','article 6 commercial companies corporate governance board of directors'),
  ('12659','1542','article 7 commercial companies breach rules governance fines'),
  ('14821','1541','article 20 labour labor relations excluded employment categories working hours'),
  ('14822','1541','article 21 labour labor relations paid weekly rest employment contract')
)
update legal_brain.knowledge_chunks c
set search_text=legal_brain.normalize_legacy_search(c.chunk_content) || coalesce(' '||r.terms,'')
from legal_brain.legacy_corpus_group_members m
join legal_brain.knowledge_sources s using(connector_id,external_id)
left join reviewed r on m.classification='public_authority' and m.source_table='legal_documents'
  and m.source_id::text=r.locator
where (c.org_id,c.entity_id,c.document_id,c.version_id)=(s.org_id,s.entity_id,s.document_id,s.current_version_id)
  and c.embedding_profile='legacy-model-unverified'
  and c.metadata#>>'{phase3c,legacy_locator,table}'='public.'||m.source_table
  and c.metadata#>>'{phase3c,legacy_locator,id}'=m.source_id::text
  and (r.locator is null or (c.metadata#>>'{phase3c,legacy_locator,reference}')
     ~ ('^https://(www[.])?uaelegislation[.]gov[.]ae/ar/legislations/'||r.reference||'/'));

commit;
