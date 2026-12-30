"""Shared agent memory: validation, the anonymous session pin, source re-checks."""

import os
import sys
from contextlib import contextmanager

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from enterprise import memory  # noqa: E402
from enterprise.database import ResourceDenied, Scope  # noqa: E402

DIGEST = "a" * 64


class Result:
    def __init__(self, row=None, rows=None):
        self._row = row
        self._rows = rows or []

    def fetchone(self):
        return self._row

    def fetchall(self):
        return self._rows


class FakeConn:
    def __init__(self, *, open_profile=False, rows=None, issuer=None):
        self.open_profile = open_profile
        self.issuer = issuer
        self.rows = rows or []
        self.statements = []

    def execute(self, sql, params=None):
        text = " ".join(sql.split())
        self.statements.append((text.lower(), params))
        if "to_regprocedure" in text.lower():
            # The issuer is only visible when the database exposes session_issuer().
            return Result({"present": self.issuer is not None})
        if "legal_brain.session_issuer()" in text.lower():
            return Result({"issuer": self.issuer})
        if text.lower().startswith("select id, agent, kind"):
            return Result(rows=self.rows)
        if "insert into legal_brain.memory_entries" in text.lower():
            return Result({"id": "11111111-1111-1111-1111-111111111111", "created_at": "2026-12-30T00:00:00Z"})
        if text.lower().startswith("delete from legal_brain.memory_entries"):
            return Result({"id": params[0]})
        return Result({"set_config": ""})

    def inserted(self):
        for text, params in self.statements:
            if "insert into legal_brain.memory_entries" in text:
                return params
        return None

    def memory_session(self):
        for text, params in self.statements:
            if "legal_brain.memory_session" in text:
                return params[0]
        return None


class FakeAccess:
    def __init__(self, conn, *, digest=DIGEST, permitted=None, subject="22222222-2222-2222-2222-222222222222"):
        self.conn = conn
        self.digest = digest
        self.subject = subject
        self.scope = Scope()
        self.permitted = permitted
        self.audited = []

    @contextmanager
    def transaction(self):
        yield self.conn

    def check_sources(self, conn, sources):
        return True if self.permitted is None else set(sources) <= set(self.permitted)

    def audit(self, conn, operation, outcome="allow", target=None):
        self.audited.append((operation, target))


def test_write_rejects_empty_body():
    with pytest.raises(ResourceDenied):
        memory.write(FakeAccess(FakeConn()), "drafter", "note", "   ", [])


def test_write_rejects_unknown_kind_and_long_agent():
    access = FakeAccess(FakeConn())
    with pytest.raises(ResourceDenied):
        memory.write(access, "drafter", "gossip", "something", [])
    with pytest.raises(ResourceDenied):
        memory.write(access, "x" * 65, "note", "something", [])


def test_signed_in_write_is_durable():
    conn = FakeConn(open_profile=False)
    access = FakeAccess(conn)
    memory.write(access, "drafter", "fact", "الطرف الثاني شركة الأفق", [7, 7, 9])
    params = conn.inserted()
    assert params[-1] == [7, 9], "sources are de-duplicated and sorted"
    assert params[4] is None, "a signed-in profile keeps memory across sessions"
    assert conn.memory_session() == ""
    assert ("memory.write", "11111111-1111-1111-1111-111111111111") in access.audited


def test_anonymous_write_is_pinned_to_the_session(monkeypatch):
    monkeypatch.setattr(memory, "OPEN_ISSUER", "open-issuer")
    conn = FakeConn(open_profile=True)
    memory.write(FakeAccess(conn), "drafter", "note", "ملاحظة", [])
    params = conn.inserted()
    assert params[4] == DIGEST, "the shared open identity must not write a shared row"
    assert conn.memory_session() == DIGEST


def test_write_refuses_sources_the_caller_cannot_read():
    access = FakeAccess(FakeConn(), permitted={1, 2})
    with pytest.raises(ResourceDenied):
        memory.write(access, "drafter", "note", "مبني على مستند مسحوب", [3])


def test_read_drops_entries_whose_sources_were_revoked():
    rows = [
        {"id": "a", "agent": "drafter", "kind": "note", "body": "مسموح", "sources": [1], "created_at": "t2"},
        {"id": "b", "agent": "drafter", "kind": "note", "body": "مسحوب", "sources": [9], "created_at": "t1"},
    ]
    payload = memory.list_entries(FakeAccess(FakeConn(rows=rows), permitted={1}), limit=10)
    assert [entry["id"] for entry in payload["entries"]] == ["a"]
    assert payload["dropped"] == 1


def test_read_keeps_everything_when_all_sources_are_permitted():
    rows = [{"id": "a", "agent": "drafter", "kind": "note", "body": "x", "sources": [1], "created_at": "t"}]
    payload = memory.list_entries(FakeAccess(FakeConn(rows=rows), permitted={1}), limit=10)
    assert payload["dropped"] == 0
    assert len(payload["entries"]) == 1


def test_delete_refuses_when_nothing_was_removed():
    class Empty(FakeConn):
        def execute(self, sql, params=None):
            super().execute(sql, params)
            return Result(None)

    with pytest.raises(ResourceDenied):
        memory.delete(FakeAccess(Empty()), "33333333-3333-3333-3333-333333333333")


def test_signed_in_profile_gets_durable_memory(monkeypatch):
    """With session_issuer() present, a non-open identity is not session-pinned."""
    monkeypatch.setattr(memory, "OPEN_ISSUER", "legal-brain-open")
    conn = FakeConn(issuer="supabase-auth")
    memory.write(FakeAccess(conn), "drafter", "fact", "ملاحظة دائمة", [])
    assert conn.inserted()[4] is None, "a signed-in profile keeps memory across sessions"
    assert conn.memory_session() == ""


def test_open_identity_stays_pinned_even_with_the_function(monkeypatch):
    monkeypatch.setattr(memory, "OPEN_ISSUER", "legal-brain-open")
    conn = FakeConn(issuer="legal-brain-open")
    memory.write(FakeAccess(conn), "drafter", "note", "ملاحظة جلسة", [])
    assert conn.inserted()[4] == DIGEST
    assert conn.memory_session() == DIGEST
