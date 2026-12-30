"""بوابة الجودة الحتمية: ما يجب أن يمنع التسليم دون أن يُسأل نموذج.

============================================================================
ما يضيفه هذا الملف، وما لا يعيد بناءه:

`citations.py` يتحقّق من السند، و`review.py` يخالف المسودّة باقتباس حرفي،
و`language_audit.py` يفحص الصياغة، و`studio/domain.py` يمنع التسليم عند
الخلل. هذا الملف **لا يعيد شيئاً من ذلك**؛ إنه الفحص الحتمي الذي كان ناقصاً:
أرقام وتواريخ لا وجود لها، نطاق معكوس، تعليمات داخلية تسرّبت إلى النصّ،
أطراف وقانون واجب غائبان في عقد، وتوازن الأرقام بين النسختين العربية
والإنجليزية.

⚠️ **ولا نموذج ولا شبكة هنا**: كل قاعدة تعبير نمطي أو حساب تاريخ. القاعدة
    التي لا تُحسم حتمياً لا تُكتب هنا — تُترك لمن يراجع، لأن «اشتباه النموذج»
    ليس فحصاً، وهو الدرس الذي دفعه `review.py` ثمناً.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

#: أرقام عربية-هندية (٠-٩) وفارسية (۰-۹) — تُوحَّد إلى اللاتينية قبل أي مقارنة.
_DIGITS = {ord(char): str(index) for index, char in enumerate("٠١٢٣٤٥٦٧٨٩")}
_DIGITS.update({ord(char): str(index) for index, char in enumerate("۰۱۲۳۴۵۶۷۸۹")})

#: مُعرّف داخلي تسرّب إلى نصّ: CASE_BLOCK_ABSENT وأمثاله.
_IDENTIFIER = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){1,}\b")
_BRACED = re.compile(r"\{\{[^}\n]{0,80}\}\}|\[\[[^\]\n]{0,80}\]\]")
_INTERNAL_LINE = re.compile(r"^\s*(?:SYSTEM|PROMPT|ASSISTANT|TOOL)\s*:", re.MULTILINE)
_INTERNAL_PHRASES = ("تعليمات النظام", "تعليمات داخلية", "ملاحظة داخلية", "للنموذج فقط")

#: تاريخ رقمي: 31/02/2026 أو 2026-02-31 أو 31-02-2026.
_DATE = re.compile(r"\b(\d{1,4})[/\-.](\d{1,2})[/\-.](\d{1,4})\b")
_RANGE = re.compile(
    r"(?:من|from)\s*(\d{1,4}[/\-.]\d{1,2}[/\-.]\d{1,4})\s*(?:إلى|حتى|to|until)\s*(\d{1,4}[/\-.]\d{1,2}[/\-.]\d{1,4})",
    re.IGNORECASE)

_PARTIES = (("الطرف الأول", "الطرف الثاني"), ("party of the first part", "party of the second part"))
#: صيغ شائعة لذكر القانون الواجب التطبيق — لا صيغة واحدة، لأن العقود تتفاوت.
_GOVERNING = ("القانون الواجب التطبيق", "القانون الحاكم", "يخضع", "وفقاً لقانون", "وفقا لقانون",
              "governing law", "governed by", "laws of")

#: حروف عربية ولاتينية — لتمييز المقطع الذي جاء منه كل رقم.
_ARABIC = re.compile(r"[\u0600-\u06FF]")
_LATIN = re.compile(r"[A-Za-z]{2,}")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


@dataclass(frozen=True)
class QualityFinding:
    kind: str          # internal_marker | invalid_date | reversed_range | contract_term | bilingual_parity
    severity: str      # error | notice
    message: str
    sample: str
    line: Optional[int] = None


@dataclass
class QualityReport:
    findings: list[QualityFinding] = field(default_factory=list)

    @property
    def errors(self) -> list[QualityFinding]:
        return [item for item in self.findings if item.severity == "error"]

    @property
    def notices(self) -> list[QualityFinding]:
        return [item for item in self.findings if item.severity == "notice"]

    @property
    def clean(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        if not self.findings:
            return "بوابة الجودة: لا ملاحظة."
        if self.clean:
            return f"بوابة الجودة: سليمة · {len(self.notices)} ملاحظة."
        return (f"بوابة الجودة: {len(self.errors)} خطأ مانع"
                + (f" · {len(self.notices)} ملاحظة" if self.notices else ""))


def _normalize(text: str) -> str:
    """توحيد الأرقام وفواصلها: العربية-الهندية إلى لاتينية، و٬/٫ إلى ,/."""
    return text.translate(_DIGITS).replace("\u066c", ",").replace("\u066b", ".")


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def _sample(text: str, match: re.Match) -> str:
    start = max(0, match.start() - 20)
    return " ".join(text[start:match.end() + 20].split())[:70]


def _check_internal(text: str) -> list[QualityFinding]:
    findings: list[QualityFinding] = []
    for match in _IDENTIFIER.finditer(text):
        findings.append(QualityFinding("internal_marker", "error",
            "مُعرّف داخلي للنظام ظهر في نصّ المستند", match.group(0), _line_of(text, match.start())))
    for match in _BRACED.finditer(text):
        findings.append(QualityFinding("internal_marker", "error",
            "قوسان داخليان ({{ }} أو [[ ]]) في نصّ المستند", match.group(0), _line_of(text, match.start())))
    for match in _INTERNAL_LINE.finditer(text):
        findings.append(QualityFinding("internal_marker", "error",
            "سطر تعليمات داخلي في نصّ المستند", match.group(0).strip()[:40], _line_of(text, match.start())))
    for phrase in _INTERNAL_PHRASES:
        if phrase in text:
            findings.append(QualityFinding("internal_marker", "error",
                "عبارة تعليمات داخلية في نصّ المستند", phrase, _line_of(text, text.index(phrase))))
    return findings


def _parse_date(raw: str) -> Optional[date]:
    parts = re.split(r"[/\-.]", raw)
    if len(parts) != 3:
        return None
    first, middle, last = (int(part) for part in parts)
    if len(parts[0]) == 4:            # yyyy-mm-dd
        year, month, day = first, middle, last
    elif last > 31:                   # dd/mm/yyyy
        day, month, year = first, middle, last
    else:
        return None                   # a/b/c with no four-digit year is ambiguous: not checked
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _check_dates(text: str) -> list[QualityFinding]:
    findings: list[QualityFinding] = []
    for match in _DATE.finditer(text):
        raw = match.group(0)
        parts = re.split(r"[/\-.]", raw)
        if len(parts[0]) != 4 and int(parts[2]) <= 31:
            continue                  # no four-digit year: ambiguous, left to the reviewer
        if _parse_date(raw) is None:
            findings.append(QualityFinding("invalid_date", "error",
                "تاريخ لا وجود له", raw, _line_of(text, match.start())))
    for match in _RANGE.finditer(text):
        start, end = _parse_date(match.group(1)), _parse_date(match.group(2))
        if start and end and end < start:
            findings.append(QualityFinding("reversed_range", "error",
                "نطاق تاريخي معكوس (النهاية قبل البداية)", _sample(text, match), _line_of(text, match.start())))
    return findings


def _check_contract_terms(text: str) -> list[QualityFinding]:
    lowered = text.lower()
    findings: list[QualityFinding] = []
    if not any(all(part.lower() in lowered for part in pair) for pair in _PARTIES):
        findings.append(QualityFinding("contract_term", "error",
            "العقد لا يسمّي طرفيه (الطرف الأول / الطرف الثاني)", ""))
    if not any(phrase.lower() in lowered for phrase in _GOVERNING):
        findings.append(QualityFinding("contract_term", "error",
            "العقد لا يذكر القانون الواجب التطبيق", ""))
    return findings


def _check_bilingual_parity(text: str) -> list[QualityFinding]:
    """الأرقام في المقطع العربي والأرقام في المقطع اللاتيني يجب أن تتطابق."""
    arabic_numbers: list[str] = []
    latin_numbers: list[str] = []
    for line in _normalize(text).splitlines():
        numbers = _NUMBER.findall(line)
        if not numbers:
            continue
        if _ARABIC.search(line):
            arabic_numbers.extend(numbers)
        elif _LATIN.search(line):
            latin_numbers.extend(numbers)
    if not arabic_numbers or not latin_numbers:
        return []
    missing_in_latin = sorted(set(arabic_numbers) - set(latin_numbers))
    missing_in_arabic = sorted(set(latin_numbers) - set(arabic_numbers))
    if not missing_in_latin and not missing_in_arabic:
        return []
    sample = ", ".join((missing_in_latin + missing_in_arabic)[:5])
    return [QualityFinding("bilingual_parity", "error",
        "أرقام النسختين العربية والإنجليزية غير متوازنة", sample)]


def audit_quality(document: Optional[str], *, profile: str = "general") -> QualityReport:
    """فحص حتمي لنصّ المستند. profile="contract" يضيف شرط الأطراف والقانون الواجب."""
    report = QualityReport()
    if not document or not document.strip():
        return report
    report.findings.extend(_check_internal(document))
    report.findings.extend(_check_dates(document))
    if profile == "contract":
        report.findings.extend(_check_contract_terms(document))
    report.findings.extend(_check_bilingual_parity(document))
    report.findings.sort(key=lambda item: 0 if item.severity == "error" else 1)
    return report


def summarize(report: QualityReport) -> dict:
    return {
        "summary": report.summary(),
        "clean": report.clean,
        "error_count": len(report.errors),
        "notice_count": len(report.notices),
        "findings": [
            {"kind": item.kind, "severity": item.severity, "message": item.message,
             "sample": item.sample, "line": item.line}
            for item in report.findings
        ],
    }
