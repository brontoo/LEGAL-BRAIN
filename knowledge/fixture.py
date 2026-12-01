"""Reproducible Drive simulation. All authorities and contents are explicitly fictional."""

from dataclasses import replace
from hashlib import md5

from .provider import Change, Feed, File, FOLDER, ProviderError


class FixtureDrive:
    def __init__(self, drive="synthetic-shared-drive", *, page_size=2):
        self.drive = drive
        self.page_size = page_size
        self.files = {}
        self.contents = {}
        self.acls = {}
        self.events = []
        self.minimum_cursor = 0
        self.failed_download = set()

    def folder(self, identity, parent=None):
        self.files[identity] = File(identity, identity, FOLDER, (parent,) if parent else (), self.drive)
        return identity

    def add(self, identity, parent, content, *, mime="text/plain", title=None, labels=("advisor@example.invalid",)):
        prior = self.files.get(identity)
        revision = int(prior.version) + 1 if prior else 1
        self.files[identity] = File(identity, title or identity, mime, (parent,), self.drive, str(revision),
                                    size=len(content), checksum=md5(content, usedforsecurity=False).hexdigest())
        self.contents[identity] = content
        self.acls[identity] = [{"type": "user", "role": "reader", "emailAddress": label} for label in labels]
        self.events.append(Change(identity))
        return identity

    def update(self, identity, **changes):
        file = self.info(identity)
        self.files[identity] = replace(file, **changes)
        self.events.append(Change(identity, reconcile=file.mime == FOLDER))

    def delete(self, identity):
        removed = self.files.pop(identity, None)
        self.events.append(Change(identity, removed=True, reconcile=bool(removed and removed.mime == FOLDER)))

    def start(self):
        return str(len(self.events))

    def info(self, identity):
        try:
            return self.files[identity]
        except KeyError:
            raise ProviderError("unreachable") from None

    def children(self, folder, token=None):
        offset = int(token or 0)
        data = sorted((file for file in self.files.values() if file.parents == (folder,)), key=lambda row: row.id)
        nxt = offset + self.page_size
        return tuple(data[offset:nxt]), str(nxt) if nxt < len(data) else None

    def changes(self, cursor):
        offset = int(cursor)
        if offset < self.minimum_cursor:
            raise ProviderError("cursor_expired")
        nxt = min(len(self.events), offset + self.page_size)
        return Feed(tuple(self.events[offset:nxt]), str(nxt), nxt < len(self.events))

    def permissions(self, identity):
        return self.acls.get(identity, ())

    def download(self, file):
        content = self.contents[file.id]
        if file.id in self.failed_download:
            content = content[:1]
        return file.mime, content


def archive():
    drive = FixtureDrive()
    drive.folder("fixture-laws")
    drive.folder("fixture-judgments")
    drive.folder("fixture-unapproved")
    drive.folder("nested", "fixture-laws")
    drive.add("fixture-law-historical", "nested",
              "SYNTHETIC — مثال تعليمي غير رسمي\nالمادة ١٢\nتسجل الأجور في دفتر افتراضي.\nالمادة ١٣\nهذه أحكام مختلقة للتجربة.".encode(),
              title="SYNTHETIC — قانون تاريخي ٨٧")
    drive.add("fixture-law-current", "nested",
              "SYNTHETIC — نص تجريبي\nArticle 12\nA fictional payment register is required.\nالمادة ١٤\nاستثناء تجريبي للأجور.".encode(),
              title="SYNTHETIC — Bilingual provision")
    drive.add("fixture-judgment", "fixture-judgments",
              "SYNTHETIC — حكم اصطناعي، ليس صادراً عن محكمة\nالطعن ٩٩/٢٠٩٩\nأسباب الحكم\nالعمولة مبينة في هذه المحاكاة فقط.\nمنطوق الحكم\nرفض الطلب التجريبي.".encode(),
              title="SYNTHETIC — حكم غير رسمي")
    drive.add("fixture-unauthorized", "nested", b"SYNTHETIC confidential test sentinel", title="SYNTHETIC hidden title",
              labels=("reviewer@example.invalid",))
    drive.add("fixture-outside", "fixture-unapproved", b"SYNTHETIC outside boundary")
    return drive
