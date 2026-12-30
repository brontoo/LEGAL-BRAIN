"""Canonical bilingual Studio documents. Transport and storage share this schema."""

import hashlib
import json
from datetime import date as Date
from difflib import SequenceMatcher
import re
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

Direction = Literal["rtl", "ltr", "auto"]
Language = Literal["ar", "en", "bilingual"]
Short = Annotated[str, Field(max_length=160)]
Text = Annotated[str, Field(max_length=3800)]
Cell = Annotated[str, Field(max_length=180)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Run(Strict):
    text: Text
    bold: bool = False
    italic: bool = False
    underline: bool = False
    link: Annotated[str, Field(max_length=400)] | None = None

    @model_validator(mode="after")
    def safe_link(self):
        if self.link is not None:
            try:
                address = urlsplit(self.link)
                allowed = (address.scheme == "https" and bool(address.hostname)
                           and not address.username and not address.password
                           and not re.search(r"[\s\\]", self.link))
            except ValueError:
                allowed = False
            if not allowed:
                raise ValueError("invalid_link")
        return self


class Block(Strict):
    id: UUID = Field(default_factory=uuid4)
    label: Short
    direction: Direction = "auto"
    kind: Literal["paragraph", "heading", "bullet", "number", "table", "page_break"] = "paragraph"
    text: Text = ""
    runs: list[Run] = Field(default_factory=list, max_length=80)
    locked: bool = False
    align: Literal["start", "center", "end", "justify"] = "start"
    indent: int = Field(0, ge=0, le=3)
    spacing: Literal["single", "one_and_half", "double"] = "one_and_half"
    font: Literal["serif", "sans"] = "serif"
    size: int = Field(13, ge=10, le=22)
    rows: list[Annotated[list[Cell], Field(min_length=1, max_length=6)]] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def canonical(self):
        if self.runs and "".join(run.text for run in self.runs) != self.text:
            raise ValueError("inconsistent_runs")
        if self.kind == "table":
            widths = {len(row) for row in self.rows}
            if len(widths) != 1 or self.text or self.runs:
                raise ValueError("invalid_table")
        elif self.rows:
            raise ValueError("unexpected_table")
        if self.kind == "page_break" and (self.runs or self.text):
            raise ValueError("invalid_page_break")
        return self


class Intake(Strict):
    objective: Text = ""
    represented: Short = ""
    opponent: Short = ""
    company: Short = ""
    registration: Short = ""
    address: Short = ""
    signatory: Short = ""
    matter_reference: Short = ""
    jurisdiction: Short = ""
    court: Short = ""
    stage: Short = ""
    relevant_date: Date | None = None
    amount: Short = ""
    asset_or_property: Short = ""
    agreement_reference: Short = ""
    position: Text = ""
    facts: Text = ""
    disputes: Text = ""
    instructions: Text = ""
    style: Short = ""


class Anchor(Strict):
    block: UUID
    chunk_id: int = Field(ge=1, le=2**63 - 1)
    version_id: UUID
    page: int | None = Field(default=None, ge=1, le=120)
    quote: Annotated[str, Field(min_length=1, max_length=1200)]
    reference: Short = ""
    claim: Annotated[str, Field(min_length=1, max_length=600)]
    stance: Literal["supports", "contrary", "limiting", "context"] = "context"
    transcription_revision: int | None = Field(default=None, ge=1)
    as_of: Date | None = None


class Attachment(Strict):
    document: UUID
    version: UUID


class Note(Strict):
    block: UUID
    text: Text
    kind: Literal["comment", "internal_review"] = "comment"


class Item(Strict):
    category: Literal["chronology", "fact", "claim", "strategy", "research"]
    text: Annotated[str, Field(min_length=1, max_length=1200)]
    party: Short = ""
    date: Date | None = None
    amount_or_relief: Short = ""
    legal_basis: Short = ""
    issue: Short = ""
    evidence_quote: Short = ""
    burden_or_risk: Short = ""
    alternative: Short = ""
    evidence_block: UUID | None = None
    status: Literal["candidate", "confirmed", "own_assertion", "opposing_allegation", "admitted",
                    "disputed", "unsupported", "inferred", "clarify", "accepted", "rejected"] = "candidate"


class Draft(Strict):
    blocks: list[Block] = Field(min_length=1, max_length=40)
    intake: Intake = Field(default_factory=Intake)
    references: list[Anchor] = Field(default_factory=list, max_length=24)
    attachments: list[Attachment] = Field(default_factory=list, max_length=12)
    notes: list[Note] = Field(default_factory=list, max_length=36)
    workpaper: list[Item] = Field(default_factory=list, max_length=32)

    @model_validator(mode="after")
    def identifiers(self):
        keys = {block.id for block in self.blocks}
        targets = {entry.block for entry in self.references + self.notes}
        targets.update(entry.evidence_block for entry in self.workpaper if entry.evidence_block)
        if len(keys) != len(self.blocks) or not targets <= keys:
            raise ValueError("invalid_block_reference")
        if len({(ref.block, ref.chunk_id, ref.quote) for ref in self.references}) != len(self.references):
            raise ValueError("duplicate_evidence")
        return self


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def changed_locks(before, after):
    next_map = {block.id: block for block in after}
    for block in before:
        if block.locked:
            replacement = next_map.get(block.id)
            if replacement != block and replacement != block.model_copy(update={"locked": False}):
                return True
    return False


def comparison(before, after):
    left = {block.id: block for block in before}
    right = {block.id: block for block in after}
    changes = []
    for key in dict.fromkeys([*left, *right]):
        a, b = left.get(key), right.get(key)
        if a == b:
            continue
        def words(block):
            return re.findall(r"\s+|[^\s]+", block.text if block else "")
        first, second = words(a), words(b)
        diff = [[status, "".join(first[i:j]), "".join(second[k:l])]
                for status, i, j, k, l in SequenceMatcher(None, first, second).get_opcodes()]
        changes.append({"block": key, "before": a, "after": b, "words": diff})
    previous_order = [key for key in left if key in right]
    next_order = [key for key in right if key in left]
    return {"changes": changes, "reordered": previous_order != next_order, "mode": "APPLICATION_COMPARISON"}


def candidate_events(intake):
    """Dates are lexical candidates. Provenance refers to intake until a lawyer attaches evidence."""
    events = []
    for line in (intake.facts + "\n" + intake.disputes).splitlines():
        match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", line)
        if not match:
            continue
        try:
            stamp = Date.fromisoformat(match.group())
        except ValueError:
            continue
        events.append({"date": stamp, "text": line[:600], "source": "assignment_intake",
                       "status": "REQUIRES_LAWYER_CONFIRMATION"})
    return sorted(events, key=lambda entry: entry["date"])[:32]


def draft_checks(document, findings):
    issues = []
    text = "\n".join(block.text for block in document.blocks)
    if not text.strip():
        issues.append({"code": "empty_document", "severity": "blocking"})
    if re.search(r"\[\[[^\]]+\]\]|\[(?:TBD|INSERT|PLACEHOLDER)\]|\{\{[^}]+\}\}", text, re.I):
        issues.append({"code": "unresolved_placeholder", "severity": "blocking"})
    for result in findings:
        if not result["usable"]:
            issues.append({"code": "citation_integrity", "severity": "blocking", "block": result["block"]})
        elif result["stance"] in {"contrary", "limiting"}:
            issues.append({"code": "contrary_or_limiting_evidence", "severity": "requires_review", "block": result["block"]})
    cited = {result["block"] for result in findings if result["usable"] and result["stance"] == "supports"}
    for entry in document.workpaper:
        if entry.category in ("fact","chronology") and entry.status=="confirmed" and entry.evidence_block not in cited:
            issues.append({"code":"confirmed_fact_requires_evidence","severity":"blocking"})
    for block in document.blocks:
        if block.label and block.kind not in ("table","page_break") and not block.text.strip():
            issues.append({"code":"empty_section_requires_review","severity":"requires_review","block":block.id})
        if block.text.strip() and block.kind in ("paragraph", "bullet", "number") and block.id not in cited:
            issues.append({"code": "support_not_mapped", "severity": "requires_review", "block": block.id})
    for field in ("represented", "opponent", "amount", "relevant_date", "position"):
        value = getattr(document.intake, field)
        if value and str(value) not in text:
            issues.append({"code": "stated_value_not_found", "severity": "requires_review", "field": field})
    issues.extend(_quality_issues(text, document.document_type))
    return issues


#: فحوص بوابة الجودة التي تمنع التسليم، مقابل التي تطلبه فقط.
#:
#: ⚠️ التمييز مقصود: تسرّب مُعرّف داخلي أو تاريخ لا وجود له أو نطاق معكوس أو
#:    عقد بلا طرفين — كلها حتمية ولا تحتمل التأويل، فتُمنع. أما توازن الأرقام بين
#:    العربي والإنجليزي فقد يختلف بحقّ (ملخّص إنجليزي يذكر مراجع لا ترد في العربية)،
#:    فيُطلب مراجعةً لا يُمنع تسليماً.
_QUALITY_BLOCKING = {"internal_marker", "invalid_date", "reversed_range", "contract_term"}


def _quality_issues(text, document_type=""):
    from quality_gate import audit_quality

    contract = any(word in str(document_type) for word in ("عقد", "اتفاق", "contract", "agreement"))
    report = audit_quality(text, profile="contract" if contract else "general")
    return [
        {"code": f"quality_{finding.kind}",
         "severity": "blocking" if finding.kind in _QUALITY_BLOCKING else "requires_review",
         "sample": finding.sample}
        for finding in report.findings
    ]
