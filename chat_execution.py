"""Process-local duplicate admission for the existing single Fly web machine.

Only opaque digests and monotonic timestamps are retained. RLS and optimistic
conversation append remain authoritative; this is a cost guard, not access control.
"""
import hashlib
import json
import threading
import time
from contextlib import contextmanager

_lock = threading.Lock()
_active = set()
_recent = {}


class DuplicateGeneration(RuntimeError):
    pass


@contextmanager
def admit(access, session_id, prompt):
    scope = access.scope
    key = hashlib.sha256(json.dumps([str(access.subject), str(scope.organization),
        str(scope.entity), str(scope.matter), session_id, prompt], ensure_ascii=False).encode()).digest()
    with _lock:
        now = time.monotonic()
        for old in list(_recent):
            if _recent[old] <= now:
                del _recent[old]
        if key in _active or key in _recent or len(_active) + len(_recent) >= 4096:
            raise DuplicateGeneration()
        _active.add(key)
    try:
        yield
    finally:
        with _lock:
            _active.discard(key)
            # Covers rapid resubmission after an ambiguous disconnect/failure.
            _recent[key] = time.monotonic() + 30
