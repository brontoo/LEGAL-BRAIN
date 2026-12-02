"""Declarative corporate governance records and operational transitions."""
from datetime import date as Date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator
from clm.domain import Currency, Label, Model, Short, Text
from workpapers.domain import decimal

KINDS=("profile","ownership","shareholder","license","appointment","signatory","moa","aoa","authentication","poa","obligation")
SENSITIVE={"ownership","shareholder","signatory","authentication","poa"}
FORMS=("holding","subsidiary","branch","llc","single_owner","free_zone","representative_office","other")

class Evidence(Model):
    document: UUID
    version: UUID
    page: int = Field(ge=1,le=120)
    position: int = Field(ge=0,le=250000)
    quotation: Label

class Instrument(Model):
    details: Text = ""

class Profile(Instrument):
    name_ar: Label
    name_en: Label
    legal_form: Literal[*FORMS]
    trade_name: Short = ""
    internal_reference: Short = ""
    registration_number: Label
    license_number: Short = ""
    authority: Label
    jurisdiction: Label
    address: Text = ""
    incorporation: Date | None = None
    legal_status: Literal["active","dormant","dissolved","unverified"] = "unverified"
    capital_shares: int | None = Field(default=None,gt=0,le=10**12)

class Ownership(Instrument):
    relationship: Literal["parent","subsidiary","branch","direct_ownership","control","commercial_affiliation"]
    percentage: str | None = None

    @model_validator(mode="after")
    def measure(self):
        if self.percentage is not None and (self.relationship!="direct_ownership" or not 0<decimal(self.percentage)<=100):
            raise ValueError("invalid_ownership_percentage")
        return self

class Shareholder(Instrument):
    person: Label
    shareholder_type: Literal["individual","corporate"]
    percentage: str
    shares: int | None = Field(default=None,gt=0,le=10**12)
    share_class: Short = "Ordinary"
    nominal_value: str | None = None
    contribution: str | None = None
    currency: Currency | None = None
    acquired: Date | None = None

    @model_validator(mode="after")
    def measure(self):
        if not 0<=decimal(self.percentage)<=100:
            raise ValueError("invalid_shareholding")
        for amount in (self.nominal_value,self.contribution):
            if amount is not None and (decimal(amount)<0 or self.currency is None):
                raise ValueError("invalid_capital_amount")
        return self

class License(Instrument):
    number: Label
    license_kind: Literal["trade_license","commercial_registration","activity_approval","authority_approval","branch_permit","other"]
    authority: Label
    activities: Text = ""
    issue: Date | None = None
    renewal: Literal["unknown","review","applied","renewed"] = "unknown"

class Appointment(Instrument):
    person: Label
    position: Label
    source_type: Label
    appointed: Date | None = None
    restrictions: Text = ""

class Authority(Instrument):
    person: Label
    source_type: Label
    scope: Label
    revoked: bool = False
    joint_with: Short = ""
    delegation: Short = ""

class Signatory(Authority):
    authority_type: Label
    signature_mode: Literal["individual","joint","unknown"]
    transaction_category: Short = ""
    limit: str | None = None
    currency: Currency | None = None

    @model_validator(mode="after")
    def monetary(self):
        if (self.limit is None)!=(self.currency is None) or (self.limit is not None and decimal(self.limit)<0):
            raise ValueError("invalid_authority_limit")
        if self.signature_mode=="joint" and not self.joint_with:
            raise ValueError("joint_signer_required")
        return self

class POA(Authority):
    principal: Label
    power_type: Literal["general","specific","litigation","property","corporate","financial","other"]
    issue: Date | None = None
    authentication_reference: Short = ""
    matter: UUID | None = None

class Constitution(Instrument):
    instrument: Literal["original","amendment","restatement","replacement","cancellation"]
    earlier_document: UUID | None = None
    earlier_version: UUID | None = None

    @model_validator(mode="after")
    def prior(self):
        if (self.earlier_document is None)!=(self.earlier_version is None):
            raise ValueError("prior_document_version_required")
        return self

class Authentication(Instrument):
    authority: Label
    instrument_number: Label
    authentication_code: Short = ""
    authenticated: Date
    kind: Literal["original","amendment","cancellation","replacement","receipt"]
    earlier_instrument: Short = ""

class Obligation(Instrument):
    basis: Literal["internal_action","regulatory_candidate","reviewed_requirement","contractual","verified_external"]
    owner: Short = ""

MODELS={"profile":Profile,"ownership":Ownership,"shareholder":Shareholder,"license":License,"appointment":Appointment,
        "signatory":Signatory,"moa":Constitution,"aoa":Constitution,"authentication":Authentication,"poa":POA,"obligation":Obligation}
TRANSACTIONS=("incorporation","share_transfer","shareholder_admission","shareholder_withdrawal","manager_appointment",
 "manager_replacement","director_appointment","signatory_change","capital_restructuring","name_amendment","activity_amendment",
 "branch_establishment","branch_manager_change","license_renewal","dissolution","cancellation","reversal","record_review")
TRANSITIONS={
 "requested":("document_review","cancelled"),"document_review":("drafting","pending_approval","cancelled"),
 "drafting":("document_review","pending_approval","cancelled"),"pending_approval":("approved","returned","rejected"),
 "approved":("pending_notarization","submitted","cancelled"),"pending_notarization":("notarized","returned","cancelled"),
 "notarized":("submitted","cancelled"),"submitted":("pending_external","returned","registration_confirmed","rejected"),
 "pending_external":("registration_confirmed","returned","rejected"),"returned":("document_review","cancelled"),
 "registration_confirmed":("effective","returned"),"effective":("closed",),
 "closed":(),"cancelled":(),"rejected":(),
}

class Transaction(Model):
    title: Label
    kind: Literal[*TRANSACTIONS]
    instructions: Text = ""
    sensitive: bool = False

class Record(Model):
    kind: Literal[*KINDS]
    title: Label
    transaction: UUID
    payload: dict
    source: Evidence
    id: UUID | None = None
    prior_version: int | None = Field(default=None,ge=1)
    related_entity: UUID | None = None
    expiry: Date | None = None

    @model_validator(mode="after")
    def shape(self):
        if (self.id is None)!=(self.prior_version is None):
            raise ValueError("previous_record_version_required")
        if (self.kind=="ownership")!=(self.related_entity is not None) and self.kind not in ("license","shareholder"):
            raise ValueError("invalid_related_entity")
        return self

class Transition(Model):
    expected: int = Field(ge=1)
    state: Label
    reason: Text = Field(min_length=1)
    source: Evidence | None = None
    effective: Date | None = None

class Review(Model):
    decision: Literal["confirmed","rejected"]

class LinkMail(Model):
    mailbox: UUID
    message: UUID
    revision: int = Field(ge=1)

class Assembly(Model):
    type: Literal["board","shareholder","memorandum_amendment","authorization","power_of_attorney","corporate_letter","corporate_undertaking"]
    title: Label
    language: Literal["ar","en","bilingual"]
    objective: Text = ""

class AuthorityCheck(Model):
    person: Label
    contract: UUID | None = None
    matter: UUID | None = None
    as_of: Date
    category: Short = ""
    amount: str | None = None
    currency: Currency | None = None

    @model_validator(mode="after")
    def amount_basis(self):
        if (self.amount is None)!=(self.currency is None) or (self.amount is not None and decimal(self.amount)<0):
            raise ValueError("invalid_requested_amount")
        return self

def capital_check(shares,profile):
    if not shares:
        return
    total=sum((Decimal(item["percentage"]) for item in shares),Decimal(0))
    if total!=100:
        raise ValueError("share_total_must_equal_100")
    count=profile.get("capital_shares") if profile else None
    if count is not None and (any(item["shares"] is None for item in shares) or sum(item["shares"] for item in shares)!=count):
        raise ValueError("unit_total_does_not_match_capital")

def authority_findings(row,query):
    payload=row["payload"]
    findings=[]
    if payload.get("revoked"):
        findings.append("revoked")
    if row["expiry"] and row["expiry"]<query.as_of:
        findings.append("expired")
    if payload.get("signature_mode")=="joint":
        findings.append("joint_signature_required")
    if payload.get("signature_mode")=="unknown":
        findings.append("signature_mode_unverified")
    if payload.get("transaction_category") and query.category!=payload["transaction_category"]:
        findings.append("scope_review_required")
    if payload.get("limit") is not None:
        if not query.currency or query.currency!=payload["currency"]:
            findings.append("currency_or_amount_review_required")
        elif decimal(query.amount)>decimal(payload["limit"]):
            findings.append("recorded_limit_exceeded")
    return findings
