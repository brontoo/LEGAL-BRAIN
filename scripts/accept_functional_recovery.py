"""Run owner-approved connected acceptance. Only aggregate results reach stdout."""

import argparse
import copy
from io import BytesIO
import json
import os
from pathlib import Path
from urllib.parse import urlparse
import unicodedata
from zipfile import ZipFile

import httpx


STUDIO = "/api/enterprise/studio"
PRIMARY = "legal-brain-six.vercel.app"


class AcceptanceError(Exception):
    pass


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


def generate(client, payload):
    frames = []
    with client.stream("POST", "/api/generate", json=payload, timeout=180) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith("data: "):
                frames.append(json.loads(line[6:]))
    if any(frame.get("type") == "error" for frame in frames):
        raise AcceptanceError("draft_engine_reported_error")
    stages = {frame.get("stage") for frame in frames if frame.get("type") == "stage"}
    if not {"drafting", "verifying", "polish", "review", "seal"} <= stages:
        raise AcceptanceError("real_office_stages_missing")
    review = next((frame["report"] for frame in frames if frame.get("type") == "review"), {})
    if review.get("failed") is not False:
        raise AcceptanceError("independent_review_unavailable")
    return next(frame for frame in frames if frame.get("type") == "done")


def verify_original(client, fixture, citation):
    locator = citation.get("original_archive") or {}
    key = (locator.get("table"), locator.get("id"))
    if key != (fixture["table"], str(fixture["id"])):
        return None
    table = key[0].removeprefix("public.")
    path = f"/api/enterprise/knowledge/owned-archive/{fixture['connector']}/{table}/{key[1]}"
    record = client.get(path).raise_for_status().json()
    quote = citation.get("quoted_span")
    if (not quote or record["source_digest"] != locator.get("digest")
            or quote not in record["text"]):
        raise AcceptanceError("original_digest_or_exact_quote_mismatch")
    return key


def export_generated_section(client, config):
    start = client.post(STUDIO + "/documents", json=config["studio"]).raise_for_status().json()
    doc, base = start["document"]["id"], start["current"]
    draft = copy.deepcopy(base["payload"])
    block = next(item for item in draft["blocks"] if item["kind"] not in ("table", "page_break") and not item["locked"])
    done = generate(client, {"prompt":"Generate the selected Studio section.", "studio":{
        "document":doc, "version":base["id"], "block":block["id"], "intent":"draft",
    }})
    text = done["document"]
    if len(text) < 60:
        raise AcceptanceError("generated_studio_section_too_short")
    block.update(text=text, runs=[])
    version = client.post(f"{STUDIO}/documents/{doc}/versions", json={
        "base":base["id"], "base_digest":base["digest"], "name":"Authorized acceptance draft",
        "draft":draft, "candidate":{"session_id":done["session_id"], "block":block["id"], "text":text},
    }).raise_for_status().json()["id"]
    for fmt in ("docx", "pdf"):
        content = client.post(f"{STUDIO}/documents/{doc}/export",
                              json={"version":version,"format":fmt,"mode":"review"}).raise_for_status().content
        if fmt == "docx":
            from lxml import etree

            with ZipFile(BytesIO(content)) as package:
                xml = etree.fromstring(package.read("word/document.xml"))
                rendered = " ".join(item.text or "" for item in xml.findall(".//{*}t"))
        else:
            import pymupdf

            with pymupdf.open(stream=content, filetype="pdf") as pdf:
                rendered = " ".join(page.get_text() for page in pdf)
        if not any(normalized(line) in normalized(rendered) for line in text.splitlines() if len(line.strip()) >= 20):
            raise AcceptanceError(f"generated_{fmt}_content_missing")



def verify_drive(client, fixture):
    import psycopg
    from psycopg.conninfo import conninfo_to_dict

    dsn = os.environ["LEGAL_BRAIN_MIGRATION_DSN"]
    if conninfo_to_dict(dsn).get("sslmode") != "verify-full":
        raise ValueError("verified_database_tls_required")
    with psycopg.connect(dsn) as conn:
        conn.execute("set transaction read only")
        row = conn.execute("""
            select s.document_id,s.current_version_id from legal_brain.knowledge_sources s
            join legal_brain.knowledge_connectors c on c.id=s.connector_id
            join legal_brain.document_versions v on (v.org_id,v.entity_id,v.document_id,v.id)
              =(s.org_id,s.entity_id,s.document_id,s.current_version_id)
            where c.provider='google_drive' and c.state='active' and s.state='ready'
              and s.permission_checked_at>statement_timestamp()-interval '15 minutes'
              and s.connector_id=%s and s.external_id=%s and s.external_version=%s and v.digest=%s
        """, (fixture["connector"],fixture["file_id"],fixture["provider_version"],fixture["digest"])).fetchone()
    if row is None:
        raise AcceptanceError("expected_drive_version_not_synchronized")
    results = client.get("/api/enterprise/knowledge/search",
                         params={"q":fixture["search"]}).raise_for_status().json()["rows"]
    if not any((item["document_id"],item["version_id"])==tuple(map(str,row)) for item in results):
        raise AcceptanceError("authorized_drive_passage_not_retrievable")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--url", default="https://" + PRIMARY)
    parser.add_argument("--require-semantic", action="store_true")
    args = parser.parse_args()
    url = urlparse(args.url)
    if (url.scheme != "https" or not url.hostname or url.username or url.password or url.port
            or url.path not in ("", "/") or url.query or url.fragment
            or url.hostname != PRIMARY and not url.hostname.endswith("-elavukatoo-7058s-projects.vercel.app")):
        parser.error("Use the primary site or an approved protected deployment for this Vercel team")
    target = f"https://{url.hostname}"
    fixture = json.loads(args.fixture.read_text(encoding="utf-8-sig"))
    queries = fixture["queries"]
    if len(queries)<2 or not {"official_legislation","judicial_decision"} <= {q["classification"] for q in queries}:
        parser.error("Supply distinct approved statutory and judicial acceptance probes")
    headers = {"origin": target}
    if target != "https://" + PRIMARY and os.environ.get("LEGAL_BRAIN_ACCEPTANCE_VERCEL_BYPASS"):
        headers["x-vercel-protection-bypass"] = os.environ["LEGAL_BRAIN_ACCEPTANCE_VERCEL_BYPASS"]
    with httpx.Client(base_url=target, headers=headers, timeout=60) as client:
        client.get("/").raise_for_status()
        if client.get("/api/health").raise_for_status().json()["status"] != "ok":
            raise AcceptanceError("connected_health_failed")
        if (client.get("/api/enterprise/knowledge/owned-archive").status_code != 401
                or client.post("/api/chat", json={"prompt":"anonymous access probe"}).status_code != 401):
            raise AcceptanceError("anonymous_access_denial_failed")
        client.post("/api/enterprise/login", json={"email":os.environ["LEGAL_BRAIN_ACCEPTANCE_EMAIL"],
                    "password":os.environ["LEGAL_BRAIN_ACCEPTANCE_PASSWORD"]}).raise_for_status()
        client.post("/api/enterprise/selection", json=fixture["scope"]).raise_for_status()
        records = set()
        semantic = 0
        for probe in queries:
            answer = client.post("/api/chat", json={"prompt":probe["prompt"]}).raise_for_status().json()
            findings = answer["citations"]["verified"]
            matched = [(citation, match) for citation in findings if (match := verify_original(client, probe, citation))]
            matches = {match for _, match in matched}
            semantic += int(any(isinstance(citation.get("similarity"), (int, float)) for citation, _ in matched))
            if not matches or records & matches:
                raise AcceptanceError("expected_distinct_original_citations_missing")
            records.update(matches)
        if args.require_semantic and not semantic:
            raise AcceptanceError("no_qualified_semantic_original_citation")
        final = generate(client, fixture["memorandum"])
        if len(final["document"]) < 400:
            raise AcceptanceError("memorandum_incomplete")
        export_generated_section(client, fixture)
        verify_drive(client, fixture["drive"])
    print(json.dumps({"queries_with_distinct_original_citations":len(records), "memorandum_generated":True,
                      "bound_studio_review_exports":["docx","pdf"], "anonymous_denied":True,
                      "drive_synchronized_and_retrievable":True, "semantic_original_citation_probes":semantic}))


if __name__ == "__main__":
    try:
        main()
    except AcceptanceError as exc:
        raise SystemExit(f"Connected acceptance failed ({exc}).") from None
    except Exception as exc:
        raise SystemExit(f"Connected acceptance failed ({type(exc).__name__}).") from None
