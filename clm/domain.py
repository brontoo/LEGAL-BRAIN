"""Contract policy, calendar and exact monetary calculations."""

from calendar import monthrange
from datetime import date as Date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Label = Annotated[str, Field(min_length=1, max_length=180)]
Short = Annotated[str, Field(max_length=180)]
Text = Annotated[str, Field(max_length=4000)]
Currency = Literal["AED", "USD", "EUR", "GBP", "SAR", "OMR", "KWD", "QAR", "BHD", "JPY"]
Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=6)]
Language = Literal["ar", "en", "bilingual"]
Risk = Literal["pending", "low", "medium", "high"]

# Existing template identifiers are fallback structures for related contract types.
CATEGORIES = {
    "nda": "nda", "referral": "referral", "brokerage": "brokerage", "property_management": "service",
    "office_lease": "lease", "retail_lease": "lease", "residential_lease": "lease", "commercial_lease": "lease",
    "service": "service", "marketing": "service", "recruitment": "service", "outsourcing": "service",
    "consultancy": "service", "procurement": "commercial", "technology": "commercial",
    "settlement": "settlement", "mou": "commercial", "loi": "commercial", "undertaking": "undertaking",
    "amendment": "amendment", "termination": "termination", "commercial": "commercial",
}
CATEGORY_FIELDS = {
    "brokerage": ["property", "introduced_party", "commission_basis", "commission_rate", "exclusivity", "protection_period"],
    "referral": ["property", "introduced_party", "commission_basis", "commission_rate", "exclusivity", "protection_period"],
    "lease": ["premises", "handover", "fit_out", "rent_free", "service_charges", "security_deposit", "escalation", "reinstatement"],
    "service": ["scope", "deliverables", "milestones", "service_levels", "acceptance", "insurance"],
}
TRANSITIONS = {
    "request": ("intake", "cancelled"),
    "intake": ("drafting", "pending_execution", "cancelled", "rejected"),
    "drafting": ("legal_review", "cancelled", "intake"),
    "legal_review": ("negotiation", "internal_approval", "drafting", "rejected"),
    "negotiation": ("legal_review", "drafting", "cancelled", "expired"),
    "internal_approval": ("pending_execution", "negotiation", "rejected", "drafting"),
    "pending_execution": ("executed", "negotiation", "cancelled"),
    "executed": ("active", "disputed", "terminated"),
    "active": ("renewal_review", "suspended", "expired", "terminated", "disputed"),
    "renewal_review": ("renewed", "active", "expired", "terminated"),
    "renewed": ("active", "renewal_review", "terminated"),
    "expired": ("closeout", "disputed"),
    "terminated": ("closeout", "disputed"),
    "disputed": ("active", "suspended", "terminated", "closeout"),
    "suspended": ("active", "terminated", "disputed"),
    "cancelled": ("archived",),
    "rejected": ("archived",),
    "closeout": ("archived",),
    "archived": (),
}

DEPARTMENTS = ("sales", "marketing", "human_resources", "finance", "property_management", "leasing",
               "procurement", "business_development", "executive_management", "legal")
INTAKE_TYPES = ("draft", "review", "amend", "renew", "terminate", "register_signed")
OBLIGATION_KINDS = ("payment", "deliverable", "reporting", "insurance", "guarantee", "confidentiality",
                    "maintenance", "performance", "handover", "notice", "renewal", "return", "submission", "survival")
RELATION_KINDS = ("parent", "amendment", "addendum", "extension", "renewal", "statement_of_work",
                  "side_letter", "guarantee", "settlement", "undertaking", "superseding")
STAGES = ("legal", "commercial", "finance", "department", "executive")
# Synthetic policies. Same order is parallel, different order is sequential.
POLICIES = {
    "standard": {"legal": 1, "commercial": 2},
    "financial": {"legal": 1, "commercial": 2, "finance": 2},
    "escalated": {"legal": 1, "commercial": 2, "finance": 2, "department": 2, "executive": 3},
}


class Representative(Model):
    name: Label
    capacity: Label
    role: Literal["signatory", "guarantor", "agent", "broker", "beneficiary", "representative"]
    verification_note: Short = ""


class Counterparty(Model):
    name: Label
    kind: Literal["individual", "corporate"]
    registration: Short = ""
    jurisdiction: Short = ""
    contact: Short = ""
    representatives: list[Representative] = Field(default_factory=list, max_length=12)


class Request(Model):
    title: Label
    category: Label
    department: Label
    request_kind: Label
    objective: Annotated[str, Field(min_length=1, max_length=4000)]
    commercial_terms: Text = ""
    proposed_party: Short = ""
    desired_date: Date | None = None
    priority: Literal["normal", "urgent", "low"] = "normal"
    instructions: Text = ""

    @model_validator(mode="after")
    def catalog(self):
        if self.category not in CATEGORIES or self.department not in DEPARTMENTS or self.request_kind not in INTAKE_TYPES:
            raise ValueError("invalid_catalog_value")
        return self


class RequestAction(Model):
    action: Literal["assign", "accept", "clarify", "return", "cancel", "convert"]
    revision: int = Field(ge=1)
    note: Text = ""
    advisor: UUID | None = None
    priority: Literal["normal", "urgent", "low"] | None = None
    counterparty: UUID | None = None


class ContractTerms(Model):
    external_reference: Short = ""
    represented_party: Short = ""
    governing_law: Short = ""
    jurisdiction: Short = ""
    currency: Currency | None = None
    basis: Literal["fixed", "recurring", "variable", "contingent", "nonmonetary", "unknown"] = "unknown"
    nominal_value: Money | None = None
    tax_treatment: Short = ""
    effective: Date | None = None
    commencement: Date | None = None
    expiry: Date | None = None
    renewal: Literal["fixed", "indefinite", "automatic", "optional", "agreement", "unknown"] = "unknown"
    confidentiality: Literal["restricted", "standard"] = "restricted"
    approval_policy: Literal["standard", "financial", "escalated"] = "standard"
    category_fields: dict[Short, Short] = Field(default_factory=dict, max_length=24)

    @field_validator("nominal_value", mode="before")
    @classmethod
    def exact(cls, value):
        if isinstance(value, (float, bool)):
            raise ValueError("decimal_string_required")
        return value

    @model_validator(mode="after")
    def consistent(self):
        if self.nominal_value is not None and (not self.currency or self.basis in ("nonmonetary", "unknown")):
            raise ValueError("currency_and_value_basis_required")
        if self.expiry and self.commencement and self.expiry < self.commencement:
            raise ValueError("expiry_before_commencement")
        return self


class Change(Model):
    revision: int = Field(ge=1)
    state: Label
    reason: Label


class TermsChange(Model):
    revision: int = Field(ge=1)
    terms: ContractTerms
    counterparty: UUID | None = None


class Passage(Model):
    version: UUID
    section: Label
    quote: Annotated[str, Field(min_length=1, max_length=1200)]
    start: int | None = Field(default=None, ge=0)
    method: Literal["studio_section", "text_original"]


class Obligation(Model):
    source: Passage
    kind: Label
    description: Label
    obligated: Label
    beneficiary: Short = ""
    owner: UUID | None = None
    due: Date | None = None
    recurrence: Literal["none", "monthly", "annual"] = "none"
    trigger: Short = ""
    condition: Short = ""
    escalation: Literal["none", "needs_attention", "escalated"] = "none"

    @field_validator("kind")
    @classmethod
    def known_kind(cls, value):
        if value not in OBLIGATION_KINDS:
            raise ValueError("unknown_obligation_type")
        return value


class Financial(Model):
    source: Passage
    kind: Literal["fixed", "installment", "rent", "fee", "commission", "revenue", "deposit", "retention",
                  "guarantee", "penalty", "tax", "milestone"]
    currency: Currency
    basis: Money
    percentage: Money | None = None
    escalation: Money = Decimal(0)
    periods: int = Field(1, ge=1, le=120)
    condition: Short = ""
    due: Date | None = None

    @field_validator("basis", "percentage", "escalation", mode="before")
    @classmethod
    def exact_inputs(cls,value):
        return ContractTerms.exact(value)

    @model_validator(mode="after")
    def valid_percent(self):
        if any(value is not None and value > 100 for value in (self.percentage, self.escalation)):
            raise ValueError("percentage_out_of_range")
        if self.kind in ("commission","revenue") and self.percentage is None:
            raise ValueError("percentage_required")
        return self


class CalendarRule(Model):
    trigger_date: Date | None = None
    trigger_event: Label
    units: Literal["calendar_days", "business_days", "months"]
    offset: int = Field(ge=-730, le=730)
    end_of_month: bool = False
    calendar_confirmed: bool = False
    weekend: list[int] = Field(default_factory=list, max_length=6)
    holidays: list[Date] = Field(default_factory=list, max_length=180)
    timezone: Literal["Asia/Dubai", "UTC"] = "Asia/Dubai"
    conditional: bool = False


class DateRule(Model):
    source: Passage
    purpose: Literal["renewal_decision", "notice", "expiry", "termination", "cure", "grace", "survival", "obligation"]
    basis: Literal["contract", "internal", "statutory_unverified"]
    rule: CalendarRule


def financial_amount(item):
    places = {"OMR": 3, "KWD": 3, "BHD": 3, "JPY": 0}.get(item.currency, 2)
    quantum = Decimal(1).scaleb(-places)
    base = item.basis * (item.percentage / 100 if item.percentage is not None else 1)
    per_period = [(base * (1 + item.escalation / 100) ** offset).quantize(quantum, ROUND_HALF_UP)
                  for offset in range(item.periods)]
    total = sum(per_period)
    if total.adjusted() > 19:
        raise ValueError("financial_total_limit")
    return {"currency": item.currency, "rounding": "HALF_UP_PER_PERIOD", "scheduled": [str(n) for n in per_period],
            "nominal": str(total), "committed": None if item.condition else str(total),
            "conditional": str(total) if item.condition else None, "confirmed_payment": None}


def calculate_date(rule):
    if not rule.trigger_date or rule.conditional:
        return {"status": "requires_clarification", "reason": "trigger_unconfirmed"}
    if rule.units == "business_days" and (
           not rule.calendar_confirmed or not rule.weekend or set(rule.weekend) - set(range(7))):
        return {"status": "requires_clarification", "reason": "calendar_unconfirmed"}
    result = rule.trigger_date
    try:
        if rule.units == "months":
            months = result.year*12 + result.month-1 + rule.offset
            year, month = divmod(months, 12)
            last = monthrange(year, month+1)[1]
            result = Date(year, month+1, last if rule.end_of_month else min(result.day, last))
        elif rule.units == "calendar_days":
            result += timedelta(days=rule.offset)
        else:
            step = 1 if rule.offset >= 0 else -1
            for _ in range(abs(rule.offset)):
                result += timedelta(days=step)
                while result.weekday() in rule.weekend or result in rule.holidays:
                    result += timedelta(days=step)
        instant = datetime.combine(result, time(9), tzinfo=ZoneInfo(rule.timezone))
    except (ValueError, OverflowError):
        return {"status":"requires_clarification", "reason":"calendar_limit"}
    return {"status":"calculated_candidate","date":result.isoformat(),"internal_reminder_at":instant.isoformat(),
            "count_convention":"EXCLUDE_TRIGGER", "timezone":rule.timezone}


def register_cell(value):
    text = "" if value is None else str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text
