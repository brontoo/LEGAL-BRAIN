"""Validated mail commands and bounded deterministic classification."""
from datetime import date
from hashlib import sha256
import json
import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator

from clm.domain import Label, Model, Short, Text

Address = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9.!_+-]{0,63}@example\.invalid$")]
ProviderName = Literal["gmail", "graph"]
ReferenceKind = Literal["matter", "proceeding", "contract"]


class Mailbox(Model):
    provider: ProviderName
    address: Address
    label: Label
    consent: Label


class Grant(Model):
    member: UUID
    role: Literal["reader", "operator", "reviewer", "revoke"]


class Review(Model):
    reason: Label
    decision: Literal["confirmed", "rejected"]


class Link(Model):
    kind: ReferenceKind
    target: UUID
    matter: UUID | None = None
    reason: Label


class Followup(Model):
    title: Label
    due: date | None = None
    notes: Text = ""


class Draft(Model):
    recipients: list[Address] = Field(min_length=1, max_length=12)
    subject: Annotated[str, Field(min_length=1, max_length=180)]
    body: Annotated[str, Field(min_length=1, max_length=12000)]
    language: Literal["ar", "en", "bilingual"]
    attachments: list[UUID] = Field(default_factory=list, max_length=8)
    supersedes: UUID | None = None

    @field_validator("recipients", "attachments")
    @classmethod
    def unique(cls, values):
        if len(set(values)) != len(values):
            raise ValueError("duplicate_envelope_entry")
        return values

    @field_validator("subject")
    @classmethod
    def no_header_controls(cls, value):
        if any(ord(char)<32 or ord(char)==127 for char in value):
            raise ValueError("invalid_subject")
        return value


class DraftTemplate(Model):
    language: Literal["ar", "en", "bilingual"]
    purpose: Literal["acknowledge", "request_documents", "follow_up"]


def canonical_digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


MARKERS = {
    "litigation": ("court", "dispute", "hearing", "محكمة", "دعوى", "جلسة"),
    "contract": ("agreement", "contract", "supply", "عقد", "اتفاقية"),
    "settlement": ("settlement", "تسوية"),
    "payment": ("payment", "invoice", "فاتورة", "سداد"),
}
ACTIONS = re.compile(r"\b(?:reply|review|provide|confirm|submit|respond)\b|يرجى|الرد|تأكيد|أرسل", re.I)
DATES = re.compile(r"(?<![\d-])\d{4}-\d{2}-\d{2}(?![\d-])")


def analyze(subject, body):
    joined = (subject+"\n"+body).casefold()
    classes = [category for category, markers in MARKERS.items() if any(marker in joined for marker in markers)]
    dates, actions = [], []
    start = 0
    for line in body.splitlines(keepends=True):
        if ACTIONS.search(line) and len(actions)<12:
            actions.append({"excerpt":line.strip()[:280],"start":start+len(line)-len(line.lstrip())})
        for match in DATES.finditer(line):
            try:
                normalized = date.fromisoformat(match.group()).isoformat()
            except ValueError:
                continue
            if len(dates)<12:
                dates.append({"date":normalized,"start":start+match.start(),"quote":match.group()})
        start += len(line)
    return {"categories":classes or ["general"],"actions":actions,"date_candidates":dates,
            "status":"human_review_required"}


REPLY = {
    "acknowledge": ("Thank you for your message. We acknowledge receipt and will respond after our review.",
                     "شكراً لرسالتكم. نؤكد الاستلام وسنوافيكم بالرد بعد المراجعة."),
    "request_documents": ("Please provide the supporting documents needed for our review. Thank you for your assistance.",
                          "نرجو تزويدنا بالمستندات المؤيدة اللازمة للمراجعة. نشكركم على تعاونكم."),
    "follow_up": ("We are following up on the correspondence below. Please confirm the current status.",
                  "نتابع مراسلتنا السابقة ونرجو تأكيد الوضع الحالي."),
}


def template(language, purpose):
    en, ar = REPLY[purpose]
    return {"en":f"Dear Counsel,\n\n{en}\n\nKind regards,\nLegal Department",
            "ar":f"السادة المحترمون،\n\n{ar}\n\nوتفضلوا بقبول فائق الاحترام،\nالإدارة القانونية",
            "bilingual":f"السادة المحترمون،\n\n{ar}\n\nالإدارة القانونية\n\nDear Counsel,\n\n{en}\n\nKind regards,\nLegal Department"}[language]
