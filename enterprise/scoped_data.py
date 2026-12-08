"""Legacy shape adapters backed exclusively by reviewed, row-secured enterprise data."""

import hashlib
from types import SimpleNamespace
from uuid import UUID

from .database import ResourceDenied

MATCH = {
    "match_legal_documents": "legislation", "match_legal_drafts": "drafts",
    "match_legal_contracts": "contracts", "match_legal_notices": "notices", "match_legal_poa": "poa",
}
CHUNKS = """
    with scoped as materialized (
      select c.id,c.org_id,c.entity_id,c.document_id,c.version_id,c.search_text,c.embedding_profile,c.family,c.chunk_content,c.chunk_index,c.metadata,c.embedding,d.title as document_name,
             coalesce(c.metadata->>'document_type','') as document_type, v.filename as source_file, v.created_at
      from legal_brain.knowledge_chunks c
      join legal_brain.documents d on (d.org_id,d.entity_id,d.id)=(c.org_id,c.entity_id,c.document_id)
      join legal_brain.document_versions v on
        (v.org_id,v.entity_id,v.document_id,v.id)=(c.org_id,c.entity_id,c.document_id,c.version_id)
      where d.kind='knowledge' and v.sequence=(select max(v2.sequence) from legal_brain.document_versions v2
         where (v2.org_id,v2.entity_id,v2.document_id)=(d.org_id,d.entity_id,d.id))
    )
"""


DOCUMENT_SORT = {"name": "document_name, added_at desc", "size": "chunks desc, document_name"}
CHUNK_SORT = {"name": "document_name, chunk_index, id", "size": "length(chunk_content) desc, id"}


class ScopedData:
    def __init__(self, access, *, model_context=False):
        self.access = access
        self.model_context = model_context

    def retrieval_chunks(self):
        if not self.model_context:
            return CHUNKS
        # Deny unpublished, unknown and internal material at the model-context boundary.
        # The base scoped CTE independently enforces RLS before ranking.
        return CHUNKS + """
            , model_visible as materialized (
             select * from scoped where metadata#>>'{phase3c,classification}'
                       in ('public_authority','verified_judicial')
                       and metadata#>'{phase3c,legacy_locator}' is null
            )
        """


    def rpc(self, name, args):
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=self._fetch(name, args)))

    def _fetch(self, name, data):
        relation = "model_visible" if self.model_context else "scoped"
        with self.access.transaction() as conn:
            if name in MATCH or name == "hybrid_semantic_v1":
                family = MATCH.get(name) or data["p_family"]
                vector = data.get("query_embedding", data.get("p_embedding"))
                embedding = "[" + ",".join(str(float(x)) for x in vector) + "]"
                from knowledge.intelligence import pinned_manifest

                config = pinned_manifest()
                params = [embedding]
                if config:
                    profile = """exists(select from legal_brain.corpus_embedding_qualifications q
                      where (q.org_id,q.entity_id,q.document_id,q.version_id)=
                            (source.org_id,source.entity_id,source.document_id,source.version_id)
                       and q.manifest=%s)"""
                    params.append(config[1])
                else:
                    profile = "embedding_profile='e5-large-v1'" if not self.model_context else "false"
                query = self.retrieval_chunks() + f"""
                    select id,family,document_name,chunk_content,metadata,least(1.0,similarity) as similarity
                    from (select *, (1-(embedding <=> %s::vector)) as similarity
                          from {relation} source where {profile} and family=%s and embedding is not null) matches
                    where similarity >= %s order by similarity desc,id limit %s
                """
                params.extend((family,data.get("match_threshold",data.get("p_threshold")),
                               min(100,data.get("match_count",data.get("p_limit")))))
            elif name == "hybrid_lexical_v1":
                from psycopg.types.json import Jsonb

                query = self.retrieval_chunks() + f"""
                    select id,family,document_name,chunk_content,metadata
                    from {relation} where family=%s and (
                     to_tsvector('simple',coalesce(search_text,document_name||' '||chunk_content)) @@ websearch_to_tsquery('simple',%s)
                     or exists (select 1 from jsonb_array_elements(%s::jsonb) as r
                       where (case r->>'kind' when 'article' then coalesce(metadata#>>'{{phase3c,article}}',metadata#>>'{{retrieval_v1,article_reference}}')
                        when 'clause' then metadata#>>'{{retrieval_v1,clause_reference}}'
                        when 'case' then metadata#>>'{{phase3c,case_number}}'
                        else metadata#>>'{{retrieval_v1,instrument_id}}' end)=r->>'value'))
                    order by id limit %s
                """
                params = (data["p_family"], data.get("p_terms") or data["p_query"],
                          Jsonb(data["p_references"]), min(data["p_limit"], 100))
            elif name == "archive_overview":
                query = CHUNKS + """select family as family_key,count(distinct document_id) as documents,
                    count(*) as chunks,max(created_at) as latest_added from scoped group by family"""
                params = ()
            elif name in ("archive_documents", "archive_chunks"):
                search = data.get("search_term") or ""
                document = data.get("document_filter") or ""
                family = data.get("family_filter") or ""
                filters = """ where (%s='' or family=%s) and (%s='' or strpos(lower(document_name||' '||chunk_content),lower(%s))>0)
                    and (%s='' or document_name=%s)"""
                sort = data.get("sort_order")
                if name == "archive_documents":
                    order = DOCUMENT_SORT.get(sort, "added_at desc, document_name")
                    query = CHUNKS + ("select family as family_key, document_name,max(document_type) as document_type,count(*) as chunks, "
                                     "max(created_at) as added_at from scoped" + filters
                                     + f" group by family,document_name order by {order} limit %s")
                else:
                    order = "chunk_index,id" if document else CHUNK_SORT.get(sort, "created_at desc,id")
                    query = CHUNKS + ("select id,family as family_key, document_name, document_type,chunk_content, source_file, "
                                     "chunk_index,created_at from scoped" + filters
                                     + f" order by {order} limit %s")
                if document:
                    search = ""
                params = (family, family, search, search, document, document, data["max_rows"])
            else:
                raise ResourceDenied()
            rows = conn.execute(query, params).fetchall()
            if name in MATCH or name in ("hybrid_semantic_v1", "hybrid_lexical_v1"):
                if self.model_context and conn.execute(
                    "select to_regclass('legal_brain.archive_model_approvals') is not null as ok"
                ).fetchone()["ok"]:
                    rows = self._with_owned_originals(conn, rows, name, data)
                self.access.include_sources(row["id"] for row in rows)
            self.access.audit(conn, name)
            return rows

    def _with_owned_originals(self, conn, rows, name, data):
        from psycopg.types.json import Jsonb
        from knowledge.intelligence import pinned_manifest
        from legal_agent import GEMINI_MODEL, _gemini_key

        if not _gemini_key:
            return rows
        family = MATCH.get(name) or data["p_family"]
        table = next(table[6:] for table, key in MATCH.items() if key == family)
        lexical = name == "hybrid_lexical_v1"
        vector = data.get("query_embedding", data.get("p_embedding"))
        manifest = pinned_manifest()
        if not lexical and not manifest:
            return rows
        limit = min(100, data.get("match_count", data.get("p_limit", 100)))
        owned = conn.execute("""
            select * from legal_brain.archive_model_candidates(
                %s,%s,%s,%s,%s::public.vector,%s,%s,%s)
        """, (table, GEMINI_MODEL, data.get("p_query", ""), Jsonb(data.get("p_references", [])),
              None if lexical else "[" + ",".join(str(float(value)) for value in vector) + "]",
              manifest[1] if manifest else None,
              data.get("match_threshold", data.get("p_threshold", 0)), limit)).fetchall()
        if not owned:
            return rows
        approvals = {UUID(row["metadata"]["owned_original"]["approval"]) for row in owned}
        for approval in sorted(approvals):
            self.access.audit(conn, "archive.model.retrieve", target=approval)
        if not lexical:
            return sorted([*rows, *owned], key=lambda row: (-row["similarity"], row["id"]))[:limit]
        # Preserve both lexical sources within the same candidate budget.
        merged = []
        for index in range(max(len(owned), len(rows))):
            for branch in (owned, rows):
                if index < len(branch):
                    merged.append(branch[index])
        return merged[:limit]

    def table(self, name):
        if name != "draft_revisions":
            raise ResourceDenied()
        return SimpleNamespace(
            select=lambda field: SimpleNamespace(execute=self._stats),
            insert=lambda data: SimpleNamespace(execute=lambda: self._correction(data)),
        )

    def _stats(self):
        with self.access.transaction() as conn:
            return SimpleNamespace(data=conn.execute(
                "select edit_ratio from legal_brain.corrections order by created_at desc limit 10000"
            ).fetchall())

    def _correction(self, data):
        from psycopg.types.json import Jsonb

        access = self.access
        scope = access.scope
        with access.transaction() as conn:
            try:
                draft = UUID(data.get("session_id") or "")
            except ValueError as exc:
                raise ResourceDenied() from exc
            record = conn.execute("select content_digest,source_ids from legal_brain.draft_runs where id=%s",
                                  (draft,)).fetchone()
            generated = data["generated_text"]
            if not record or record["content_digest"] != hashlib.sha256(generated.strip().encode()).hexdigest():
                raise ResourceDenied()
            if not access.check_sources(conn, record["source_ids"]):
                raise ResourceDenied()
            payload = {key: value for key, value in data.items() if key != "session_id"}
            conn.execute("""
                insert into legal_brain.corrections(org_id,entity_id,matter_id,user_id,draft_id,payload,edit_ratio)
                values(%s,%s,%s,%s,%s,%s,%s)
                """, (scope.organization, scope.entity, scope.matter, access.subject, draft,
                      Jsonb(payload), data["edit_ratio"]))
            access.audit(conn, "revision.write", target=draft)
