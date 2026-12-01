"""Structural hints and evidence checks. Text and dates remain attributed to a source."""

import re
from dataclasses import dataclass
from datetime import date

from retrieval.normalization import normalize

CATEGORIES = {
    "legislation": "legislation", "judicial": "legislation", "regulatory": "legislation",
    "memorandum": "drafts", "opinion": "drafts", "contract": "contracts", "notice": "notices",
    "corporate": "poa", "template": "drafts", "commentary": "drafts",
}
JURISDICTIONS = (
    "uae_federal", "abu_dhabi", "dubai", "sharjah", "ajman", "ras_al_khaimah",
    "fujairah", "umm_al_quwain", "adgm", "difc", "unknown",
)
HEADING = re.compile(
    r"(?im)^\s*(?:(?P<kind>المادة|مادة|البند|article|clause)\s*\(?\s*(?P<ref>[\d]+(?:[./][\d]+)*)"
    r"|(?P<heading>الباب\s+[^\n]+|الفصل\s+[^\n]+|أسباب الحكم|منطوق الحكم|الوقائع|"
    r"المبدأ القضائي|judicial reasoning|operative judgment|facts|chapter\s+[^\n]+))"
)
CASE = re.compile(r"(?:case\s*(?:no\.?\s*)?|(?:القضية|الطعن)\s*(?:رقم\s*)?)(\d{1,12}/\d{4})", re.I)
INSTRUMENT = re.compile(r"(?:law\s*(?:no\.?\s*)?|قانون\s+رقم\s*)(\d{1,12})", re.I)


@dataclass(frozen=True)
class Passage:
    text: str
    page: int
    start: int
    end: int
    section: str
    article: str | None
    clause: str | None


def passages(page):
    """Yield exact slices. Prefer legal boundaries, then bounded whitespace splits."""
    source = page.text
    headings = list(HEADING.finditer(source))
    boundaries = [0] + [h.start() for h in headings if h.start()] + [len(source)]
    by_start = {h.start(): h for h in headings}
    for start, end in zip(boundaries, boundaries[1:]):
        match = by_start.get(start)
        kind = (match.group("kind") or "").lower() if match else ""
        ref = normalize(match.group("ref")) if match and match.group("ref") else None
        section = (match.group("heading") or kind or "body")[:120] if match else "body"
        while start < end:
            stop = min(start + 3500, end)
            if stop < end:
                split = source.rfind(" ", start + 1000, stop)
                if split > start:
                    stop = split + 1
            text = source[start:stop]
            if text.strip():
                yield Passage(text, page.number, start, stop, section,
                              ref if kind in ("المادة", "مادة", "article") else None,
                              ref if kind in ("البند", "clause") else None)
            start = stop


def metadata(title, category, pages):
    sample = normalize(title + "\n" + pages[0].text[:4000])
    case = CASE.search(sample) if category == "judicial" else None
    law = INSTRUMENT.search(sample) if category == "legislation" else None
    return {"kind": category, "title_normalized": normalize(title), "jurisdiction": "unknown",
            "case_number": case.group(1) if case else None,
            "instrument_number": law.group(1) if law else None,
            "verification": "METADATA_UNVERIFIED", "synthetic": True}


def temporal_status(fields, as_of: date | None):
    if as_of is None or not fields.get("effective_from") or not fields.get("reviewed"):
        return "APPLICABILITY_UNCERTAIN"
    start = date.fromisoformat(fields["effective_from"])
    end = date.fromisoformat(fields["effective_to"]) if fields.get("effective_to") else None
    if as_of < start or end and as_of >= end:
        return "OUTSIDE_RECORDED_INTERVAL"
    return "WITHIN_RECORDED_INTERVAL_REQUIRES_LEGAL_REVIEW"


def quotation_dimensions(quote, passage, *, requested_reference=None):
    if not passage:
        return {"source": "SOURCE_UNAVAILABLE", "conclusion": "INSUFFICIENT_EVIDENCE"}
    position = passage["article"] or passage["clause"] or passage["case_number"]
    matches = not requested_reference or normalize(requested_reference) == position
    return {
        "source": "SOURCE_CONFIRMED", "access": "AUTHORIZED_AT_REQUEST",
        "version": "CURRENT_VERSION_MATCH",
        "quotation": "VERIFIED_EXACT_QUOTE" if quote and quote in passage["text"] else "QUOTE_NOT_EXACT",
        "reference": "REFERENCE_MATCH" if matches else "REFERENCE_MISMATCH",
        "metadata": passage["verification"],
        "semantics": "NOT_ASSESSED", "authority": "REQUIRES_LEGAL_REVIEW",
        "jurisdiction": "REQUIRES_LEGAL_REVIEW", "temporal": "APPLICABILITY_UNCERTAIN",
        "human_approval": "NOT_APPROVED", "conclusion": "REQUIRES_LEGAL_REVIEW",
    }
