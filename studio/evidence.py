"""Phase 3C source and page integrity reused by the Studio."""

from hashlib import sha256

from enterprise.database import ResourceDenied
from knowledge.api import RESEARCH
from knowledge.legal import quotation_dimensions, temporal_status


def anchors(conn, access, references, blocks):
    results = []
    dependencies = []
    block_by_id = {block.id: block for block in blocks}
    for link in references:
        row = conn.execute(RESEARCH + """
           select id,document_id, version_id,passage,chunk_content,review
           from candidates where id=%s and version_id=%s
        """, (link.chunk_id, link.version_id)).fetchone()
        if not row:
            raise ResourceDenied()
        p = row["passage"]
        page = conn.execute("""select p.original_text,p.method,v.digest from legal_brain.knowledge_pages p
             join legal_brain.document_versions v on (v.org_id,v.entity_id,v.document_id,v.id)=
                 (p.org_id,p.entity_id,p.document_id,p.version_id)
             where p.document_id=%s and p.version_id=%s and p.page=%s""",
                            (row["document_id"], link.version_id, p["page"])).fetchone()
        if link.page is not None and link.page != p["page"]:
            raise ResourceDenied()
        if (not page or page["digest"] != p["sha256"]
                or page["original_text"][p["start"]:p["end"]] != row["chunk_content"]):
            raise ResourceDenied()
        transcribed = None
        is_ocr = page["method"].startswith("ocr")
        if is_ocr and link.transcription_revision:
            transcribed = conn.execute("""select revision,corrected_text from legal_brain.studio_ocr_transcriptions
              where document_id=%s and version_id=%s and page=%s order by revision desc limit 1""",
                                       (row["document_id"], link.version_id, p["page"])).fetchone()
            if not transcribed or transcribed["revision"] != link.transcription_revision:
                raise ResourceDenied()
            dependencies.append({"document": row["document_id"], "version": link.version_id,
                                 "page": p["page"], "review": link.transcription_revision})
        candidate = transcribed["corrected_text"] if transcribed else row["chunk_content"]
        dimensions = quotation_dimensions(link.quote, {**p, "text": candidate, "verification":
            "REVIEWED_CANDIDATE" if row["review"] else "METADATA_UNVERIFIED"},
            requested_reference=link.reference or None)
        dimensions["temporal"] = temporal_status(row["review"], link.as_of)
        dimensions["transcription"] = ("HUMAN_REVIEWED_TRANSCRIPTION" if transcribed else
                                        "UNREVIEWED_OCR" if is_ocr else "ORIGINAL_EXTRACTED_TEXT")
        dimensions["proposition"] = ("EXACT_TEXT_OVERLAP_REQUIRES_REVIEW"
                                     if link.claim in candidate else "SUPPORT_NOT_ESTABLISHED")
        dimensions["legal_relevance"] = "REQUIRES_LEGAL_REVIEW"
        dimensions["jurisdiction_name"] = row["review"].get("jurisdiction") or p.get("jurisdiction")
        if is_ocr and not transcribed:
            dimensions["quotation"] = "UNREVIEWED_OCR_MATCH" if link.quote in candidate else "QUOTE_NOT_EXACT"
        elif transcribed and dimensions["quotation"] == "VERIFIED_EXACT_QUOTE":
            dimensions["quotation"] = "EXACT_REVIEWED_TRANSCRIPTION"
        linked = block_by_id[link.block]
        relevant = link.claim in linked.text or link.quote in linked.text
        is_exact = dimensions["quotation"] in {"VERIFIED_EXACT_QUOTE", "EXACT_REVIEWED_TRANSCRIPTION"}
        results.append({"block": link.block, "claim": link.claim, "quote": link.quote, "stance": link.stance,
                        "usable": is_exact and dimensions["reference"] == "REFERENCE_MATCH" and relevant,
                        "block_binding": relevant, "dimensions": dimensions,
                        "source": {"document": row["document_id"], "version": link.version_id, "chunk": link.chunk_id,
                                   "page": p["page"], "start": p["start"], "end": p["end"],
                                   "transcription_start": candidate.find(link.quote) if transcribed else None,
                                   "source_digest": p["sha256"],
                                   "transcription_digest": sha256(candidate.encode()).hexdigest() if transcribed else None}})
        access.include_sources([link.chunk_id])
    return results, dependencies


def validated_attachments(conn, access, submitted, inherited):
    for item in submitted:
        if not conn.execute("""select v.id from legal_brain.document_versions v
           join legal_brain.documents d on (d.org_id,d.entity_id,d.id)=(v.org_id,v.entity_id,v.document_id)
           where v.document_id=%s and v.id=%s and d.kind<>'draft'
           and v.id=(select latest.id from legal_brain.document_versions latest
                          where latest.document_id=v.document_id order by sequence desc limit 1)""",
                            (item.document, item.version)).fetchone():
            raise ResourceDenied()
    return [*inherited, *[item.model_dump(mode="json") for item in submitted]]
