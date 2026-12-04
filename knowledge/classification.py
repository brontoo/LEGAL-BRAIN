"""Structural source hints. Evidence and curator decisions remain independently visible."""

import re

from retrieval.normalization import normalize
from .legal import CASE, INSTRUMENT

_KIND_HINTS = (
    ("judicial_principle", r"judicial principle|مبدا قضائي"),
    ("judgment", r"judgment|ruling|قضائي|حكم|تمييز|نقض"),
    ("ministerial_decision", r"ministerial (decision|resolution)|قرار وزاري"),
    ("regulation", r"regulations?|لائحه|لائحة"),
    ("federal_legislation", r"federal (law|decree)|قانون اتحادي|مرسوم بقانون اتحادي"),
    ("local_legislation", r"local law|قانون محلي"),
)
_TABLE_HINTS = {
    "legal_drafts":"memorandum", "legal_contracts":"contract", "legal_notices":"notice",
    "legal_poa":"power_of_attorney",
}


def classify_record(table, record):
    kind_text = normalize(record.get("document_type") or "")
    body = normalize(record.get("excerpt") or "")
    kind = _TABLE_HINTS.get(table) or next(
        (label for label, pattern in _KIND_HINTS if re.search(pattern, kind_text)), "unknown")
    instrument = INSTRUMENT.search(body)
    case = CASE.search(body)
    year = re.search(r"(?:of|لسنه|لسنة|لعام)\s*(\d{4})",body[instrument.end():]) if instrument else None
    return {
        "kind": kind,
        "confidence": "unknown" if kind=="unknown" else "medium",
        "verification": "unverified",
        "article": normalize(record["article"]) if record.get("article") else None,
        "instrument_number": (record.get("instrument_number") or (instrument.group(1) if instrument else None)),
        "instrument_year": (record.get("instrument_year") or (year.group(1) if year else None)),
        "case_number": (record.get("case_number") or (case.group(1) if case else None)),
        "needs_review": True,
    }
