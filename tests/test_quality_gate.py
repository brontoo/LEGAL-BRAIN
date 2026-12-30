"""بوابة الجودة: كل قاعدة تُختبر بما تمنعه وما لا تمنعه."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from quality_gate import audit_quality, summarize  # noqa: E402

CLEAN = """بين الطرف الأول: شركة الأفق، والطرف الثاني: شركة المدار.
يخضع هذا العقد لقانون دولة الإمارات.
المدة من 2026-01-01 إلى 2026-12-31، والقيمة 100,000 درهم."""


def kinds(report):
    return [finding.kind for finding in report.findings]


def test_clean_document_passes():
    assert audit_quality(CLEAN, profile="contract").clean


def test_empty_document_is_not_an_error():
    report = audit_quality("   ")
    assert report.clean and not report.findings


def test_internal_identifier_is_an_error():
    report = audit_quality("النتيجة: CASE_BLOCK_ABSENT ثم تكملة.")
    assert "internal_marker" in kinds(report)
    assert report.errors[0].sample == "CASE_BLOCK_ABSENT"


def test_braced_and_prefixed_markers_are_errors():
    assert "internal_marker" in kinds(audit_quality("نص {{draft_id}} هنا"))
    assert "internal_marker" in kinds(audit_quality("SYSTEM: أعد الصياغة"))


def test_impossible_date_is_an_error():
    report = audit_quality("يبدأ العقد في 31/02/2026 وينتهي في 2027-01-01.")
    assert "invalid_date" in kinds(report)


def test_real_date_is_not_an_error():
    assert "invalid_date" not in kinds(audit_quality("يبدأ في 2026-02-28."))


def test_reversed_range_is_an_error():
    report = audit_quality("المدة من 2026-05-01 إلى 2026-04-01.")
    assert "reversed_range" in kinds(report)


def test_contract_without_parties_or_law_is_an_error():
    report = audit_quality("يلتزم الطرف بالسداد خلال ثلاثين يوماً.", profile="contract")
    assert kinds(report).count("contract_term") == 2
    assert not report.clean


def test_general_profile_does_not_demand_contract_terms():
    report = audit_quality("يلتزم الطرف بالسداد خلال ثلاثين يوماً.", profile="general")
    assert "contract_term" not in kinds(report)


def test_bilingual_numbers_must_match():
    mismatch = audit_quality("قيمة العقد 100,000 درهم.\nThe contract value is 250,000 dirhams.")
    assert "bilingual_parity" in kinds(mismatch)
    matched = audit_quality("قيمة العقد ١٠٠٬٠٠٠ درهم.\nThe contract value is 100,000 dirhams.")
    assert "bilingual_parity" not in kinds(matched)


def test_summary_reports_counts_and_stays_json_shaped():
    payload = summarize(audit_quality("النتيجة: CASE_BLOCK_ABSENT"))
    assert payload["clean"] is False
    assert payload["error_count"] == 1
    assert payload["findings"][0]["kind"] == "internal_marker"
