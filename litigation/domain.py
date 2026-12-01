"""Bounded litigation records and procedural calculations."""
from datetime import date as Date
from decimal import Decimal
import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from clm.domain import CalendarRule, Currency, Label, Language, Model, Money, Short, Text, calculate_date

CATEGORIES = (
    "commercial", "civil", "labour", "rental", "real_estate", "brokerage", "debt_recovery", "contract",
    "corporate", "administrative", "corporate_criminal", "immigration", "execution", "enforcement_objection",
    "interim_application", "appeal", "cassation", "investigation",
)
FORUMS = ("federal", "abu_dhabi", "dubai", "other_emirate", "rental", "labour", "adgm", "difc", "arbitration",
          "other", "unknown", "disputed")
LEVELS = ("complaint", "first_instance", "appeal", "cassation", "remand", "interim", "enforcement", "objection")
MATTER_STATES = {
    "intake": ("pre_litigation", "active", "closed"),
    "pre_litigation": ("active", "settlement_review", "closed"),
    "active": ("settlement_review", "enforcement", "closed"),
    "settlement_review": ("active", "settled", "closed"),
    "settled": ("enforcement", "closed"),
    "enforcement": ("active", "settlement_review", "closed"),
    "closed": ("reopened",),
    "reopened": ("pre_litigation", "active", "settlement_review"),
}
PROCEEDING_STATES = {
    "planned": ("complaint_submitted", "registered", "closed"),
    "complaint_submitted": ("registered", "closed"),
    "registered": ("awaiting_service", "active", "enforcement_initiated", "closed"),
    "awaiting_service": ("active", "closed"),
    "active": ("awaiting_memorandum", "awaiting_expert", "adjourned", "reserved", "judgment_issued", "closed"),
    "awaiting_memorandum": ("active", "adjourned", "reserved"),
    "awaiting_expert": ("active", "adjourned", "reserved"),
    "adjourned": ("active", "awaiting_expert", "reserved", "judgment_issued"),
    "reserved": ("active", "judgment_issued"),
    "judgment_issued": ("appeal_review", "cassation_review", "closed"),
    "appeal_review": ("appealed", "closed"),
    "cassation_review": ("cassation_filed", "closed"),
    "appealed": ("remanded", "closed"),
    "cassation_filed": ("remanded", "closed"),
    "remanded": ("active", "closed"),
    "enforcement_initiated": ("enforcement_suspended", "enforcement_completed", "closed"),
    "enforcement_suspended": ("enforcement_initiated", "closed"),
    "enforcement_completed": ("closed",),
    "closed": (),
}
SOURCE_REQUIRED = {"filing", "judgment", "deadline", "expert_report", "authority", "evidence", "opponent_analysis"}
FINANCIAL = {"exposure", "fee", "recovery", "settlement"}

class Intake(Model):
    title: Annotated[str, Field(min_length=1, max_length=160)]
    shared_matter: UUID | None = None
    category: Label
    department: Short = ""
    description: Text
    represented: Short = ""
    opponent: Short = ""
    requested_outcome: Text = ""
    urgency: Literal["routine", "urgent", "critical"] = "routine"
    confidentiality: Literal["matter_scope", "assigned_only"] = "matter_scope"
    advisor: UUID | None = None
    trigger_date: Date | None = None

    @field_validator("category")
    @classmethod
    def valid_category(cls, value):
        if value not in CATEGORIES:
            raise ValueError("unknown_category")
        return value

class Proceeding(Model):
    level: Label
    forum: Label
    reference: Label
    year: int | None = Field(None, ge=1900, le=2200)
    circuit: Short = ""
    jurisdiction: Short = ""
    applicable_law: Short = ""
    position: Short = ""
    registered: Date | None = None
    parent: UUID | None = None
    restricted: bool = False
    viewer: UUID | None = None

    @model_validator(mode="after")
    def valid(self):
        if self.level not in LEVELS or self.forum not in FORUMS:
            raise ValueError("unknown_forum_or_level")
        if self.level in ("appeal", "cassation", "remand", "enforcement", "objection") and not self.parent:
            raise ValueError("parent_proceeding_required")
        if self.viewer and not self.restricted:
            raise ValueError("restricted_proceeding_required")
        return self

class Transition(Model):
    expected: int = Field(ge=1)
    target: Label
    effective: Date
    reason: Label
    record: UUID | None = None

class Source(Model):
    document: UUID
    version: UUID
    page: int = Field(ge=1, le=120)
    printed_page: Short = ""
    bundle_page: Short = ""
    start: int = Field(ge=0, le=1_048_576)
    quote: Annotated[str, Field(min_length=1, max_length=1500)]

class Narrative(Model):
    title: Label
    details: Text = ""
    date: Date | None = None

class Party(Narrative):
    role: Literal["represented", "opponent", "claimant", "respondent", "intervener", "guarantor", "witness"]
    capacity: Short = ""
    standing: Literal["unknown", "asserted", "disputed", "reviewed"] = "unknown"
    representative: Short = ""

class Proposition(Narrative):
    position: Literal["alleged", "disputed", "admitted", "candidate", "unsupported", "supported"] = "candidate"
    issue: Short = ""
    relief: Short = ""

class Hearing(Narrative):
    date: Date
    time: Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")] | None = None
    timezone: Literal["Asia/Dubai", "UTC"] = "Asia/Dubai"
    location: Short = ""
    outcome: Short = ""

class Judgment(Narrative):
    date: Date
    finality: Literal["unknown", "disputed", "reported_final", "not_final"] = "unknown"
    eligibility: Literal["unknown", "under_review", "reported_eligible", "ineligible"] = "unknown"
    relief: Short = ""
    service_date: Date | None = None

class Deadline(Narrative):
    jurisdiction: Label
    rule_version: Label
    calendar_version: Label
    rule: CalendarRule
    include_trigger: bool = False
    suspended: bool = False
    purpose: Literal["appeal", "cassation", "memorandum", "expert", "hearing", "settlement", "enforcement", "other"]
    interpretation: Literal["synthetic", "internal", "unverified"] = "unverified"

class Financial(Narrative):
    amount: Money
    currency: Currency
    basis: Literal["estimate", "claimed", "awarded", "received", "invoiced", "paid", "proposed", "agreed"]
    direction: Literal["payable", "receivable"] = "payable"
    component: Literal["principal", "interest", "court_cost", "legal_fee", "expert_fee", "other"] = "other"
    transaction_reference: Short = ""

    @model_validator(mode="after")
    def require_payment_reference(self):
        if self.basis in ("received","paid") and not self.transaction_reference:
            raise ValueError("receipt_identity_required")
        return self

    @field_validator("amount", mode="before")
    @classmethod
    def exact_amount(cls, value):
        if isinstance(value, (float, bool)):
            raise ValueError("decimal_string_required")
        return value

class Counsel(Narrative):
    firm: Short = ""
    assignment: Short = ""
    conflicts: Literal["pending", "declared", "reviewed"] = "pending"

class Filing(Narrative):
    date: Date
    receipt: Label
    channel: Short = ""

class Authority(Narrative):
    jurisdiction: Label
    source_class: Literal["legislation","judicial_decision","commentary","internal","synthetic"] = "synthetic"
    relevant_date: Date | None = None
    applicability: Literal["unknown", "disputed", "review_required"] = "review_required"

class Strategy(Narrative):
    order: int = Field(1, ge=1, le=100)
    position: Literal["primary", "alternative", "procedural", "opposing", "risk", "research"] = "primary"

TYPES = {
    "party": Party, "evidence": Narrative, "chronology": Proposition, "fact": Proposition,
    "claim": Proposition, "defence": Proposition, "authority": Authority, "strategy": Strategy,
    "filing": Filing, "hearing": Hearing, "expert_report": Narrative, "expert": Counsel, "judgment": Judgment,
    "appeal_ground": Proposition, "deadline": Deadline, "enforcement_action": Narrative,
    "exposure": Financial, "fee": Financial, "recovery": Financial, "settlement": Financial,
    "counsel": Counsel, "intake_activity": Narrative, "task": Narrative, "correspondence": Narrative,
}

class Entry(Model):
    kind: Label
    payload: dict
    proceeding: UUID | None = None
    source: Source | None = None
    related: UUID | None = None

class Review(Model):
    decision: Literal["confirmed", "rejected", "clarify"]
    reason: Label

class Analyze(Model):
    evidence: UUID
    purpose: Literal["opponent_analysis", "judgment_analysis"]

class Draft(Model):
    title: Annotated[str, Field(min_length=1, max_length=160)]
    document_type: Label
    language: Language
    objective: Text = ""
    proceeding: UUID | None = None

class ContractLink(Model):
    contract: UUID
    version: UUID
    reason: Label

def deadline_result(value):
    if value.suspended or value.interpretation == "unverified":
        return {"status": "requires_clarification", "reason": "suspended_or_unverified"}
    rule = value.rule
    if value.include_trigger and rule.trigger_date and rule.offset and rule.units != "months":
        eligible = rule.units == "calendar_days" or (
            rule.trigger_date.weekday() not in rule.weekend and rule.trigger_date not in rule.holidays
        )
        if eligible:
            step = 1 if rule.offset > 0 else -1
            result = calculate_date(rule.model_copy(update={"offset": rule.offset - step}))
            if result.get("date"):
                result["count_convention"] = "INCLUDE_TRIGGER"
            return result
    return calculate_date(rule)

_MARKERS = {
    "claim": re.compile(r"\b(?:claim(?:s|ed)?|allege[sd]?|seeks?|requests?|breach|damages)\b|يدّعي|يدعي|يطالب|يطلب|إخلال", re.I),
    "defence": re.compile(r"\b(?:denies|defen[cs]e|limitation|inadmissible|dispute[sd]?)\b|يدفع|تدفع|ينكر|عدم (?:ال)?قبول|تقادم", re.I),
    "procedure": re.compile(r"\b(?:jurisdiction|service|filed|appeal|dismissed|ordered|judgment)\b|اختصاص|إعلان|استئناف|حكم|رفض", re.I),
}

def candidates(text):
    results = []
    for match in re.finditer(r"[^\n.!?؟]+(?:[.!?؟]|$)", text):
        passage = match.group().strip()
        labels = [key for key, pattern in _MARKERS.items() if pattern.search(passage)]
        if labels and len(passage) <= 1500:
            results.append({"labels": labels, "text": passage, "offset": match.start() + len(match.group()) - len(match.group().lstrip()),
                            "assessment": "human_review_required"})
        if len(results) >= 24:
            break
    return results

def finance_totals(rows):
    totals = {}
    for row in rows:
        if row["status"] != "confirmed" or row["kind"] not in FINANCIAL:
            continue
        item = row["payload"]
        bucket = totals.setdefault(item["currency"], {})
        key = f'{row["kind"]}.{item["basis"]}.{item["direction"]}'
        if item.get("component","other")!="other":
            key += "."+item["component"]
        bucket[key] = bucket.get(key, Decimal(0)) + Decimal(item["amount"])
    return {currency: {key: str(amount) for key, amount in bucket.items()} for currency, bucket in totals.items()}
