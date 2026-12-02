"""Provider-neutral, deterministic mailbox fixtures. No network or credentials."""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Attachment:
    name: str
    media: str
    content: bytes


@dataclass(frozen=True)
class Message:
    identity: str
    thread: str
    revision: int
    sender: str
    recipients: tuple[str, ...]
    received: str
    subject: str
    body: str
    attachments: tuple[Attachment, ...] = ()
    deleted: bool = False


@dataclass(frozen=True)
class Batch:
    events: tuple[Message, ...]
    cursor: str
    more: bool


class Provider(Protocol):
    def delta(self, mailbox: str, cursor: str | None) -> Batch: ...


class Fixtures:
    provider: str

    def delta(self, mailbox: str, cursor: str | None) -> Batch:
        prefix = f"{self.provider}:{mailbox}:"
        pages = self.pages(mailbox)
        if cursor is None:
            position = 0
        elif cursor.startswith(prefix) and cursor[len(prefix):].isdigit():
            position = int(cursor[len(prefix):])
        else:
            raise ValueError("invalid_mailbox_cursor")
        if position > len(pages):
            raise ValueError("invalid_mailbox_cursor")
        if position == len(pages):
            return Batch((), prefix + str(position), False)
        return Batch(pages[position], prefix + str(position + 1), position + 1 < len(pages))

    def pages(self, mailbox: str) -> tuple[tuple[Message, ...], ...]:
        raise NotImplementedError


class Gmail(Fixtures):
    provider = "gmail"

    def pages(self, mailbox):
        served = Message("gmail-100", "gmail-thread-a", 1, "counsel@example.invalid", (mailbox,),
                         "2026-12-02T05:30:00Z", "Fictional Cedar dispute — response requested",
                         "Please review the attached fictional court notice and reply by 2026-12-10.",
                         (Attachment("fixture-notice.txt", "text/plain", b"Fictional notice. No court filing."),
                          Attachment("external.htm", "text/html", b"<img src='https://example.invalid/pixel'>")))
        updated = Message(**{**vars(served), "revision": 2, "body":
                             "Please review the corrected fictional court notice and reply by 2026-12-11."})
        transient = Message("gmail-101", "gmail-thread-b", 1, "archive@example.invalid", (mailbox,),
                            "2026-12-02T06:00:00Z", "Fictional duplicate correspondence", "Fixture withdrawal example.")
        return (served, transient), (served, updated, Message(**{**vars(transient), "revision": 2, "deleted": True}))


class Graph(Fixtures):
    provider = "graph"

    def pages(self, mailbox):
        first = Message("graph-immutable-200", "graph-conversation-x", 1, "contracts@example.invalid", (mailbox,),
                        "2026-12-02T06:30:00Z", "اتفاقية توريد اصطناعية — مراجعة العقد",
                        "يرجى مراجعة العقد والرد قبل 2026-12-15.\nReview the agreement before replying.",
                        (Attachment("fictional-terms.txt", "text/plain", "شروط اختبار اصطناعية".encode()),))
        reply = Message("graph-immutable-201", "graph-conversation-x", 1, "contracts@example.invalid", (mailbox,),
                        "2026-12-02T07:30:00Z", "متابعة اتفاقية التوريد الاصطناعية",
                        "يرجى تأكيد الاستلام. This fictional follow-up does not change the proposed date.")
        return (first,), (first, reply)


PROVIDERS: dict[str, Provider] = {"gmail": Gmail(), "graph": Graph()}
