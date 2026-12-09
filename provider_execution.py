"""Bounded provider invocation; diagnostics never contain model inputs or error text."""
from __future__ import annotations

import json
import logging
import time
import math
from contextvars import ContextVar
from functools import wraps
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

LOG = logging.getLogger("legal_brain.execution")
RETRYABLE = {429, 500, 502, 503, 504}
_deadline = ContextVar("provider_deadline", default=None)


class ExecutionBudgetExceeded(RuntimeError):
    pass


class IncompleteModelResponse(RuntimeError):
    pass


def bounded_execution(function):
    """A total model budget shared by generation, tools, review and redrafting."""
    @wraps(function)
    def run(*args, **kwargs):
        token = _deadline.set(time.monotonic() + 240)
        try:
            yield from function(*args, **kwargs)
        finally:
            _deadline.reset(token)
    return run


def error_details(exc):
    """Unwrap SDK errors without parsing messages (which can contain private text)."""
    current, seen = exc, set()
    category, status, headers = type(exc).__name__, None, {}
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        category = type(current).__name__
        response = getattr(current, "response", None)
        value = getattr(current, "status_code", None) or getattr(current, "code", None)
        if callable(value):
            value = value()
        value = value or getattr(response, "status_code", None)
        if isinstance(value, int) and not isinstance(value, bool) and status not in {400, 401, 403, 404, 422}:
            status = value
        headers = getattr(response, "headers", None) or getattr(current, "headers", None) or headers
        current = current.__cause__ or current.__context__
    return category, status, headers


def log_failure(exc, stage, started, attempt=1):
    from enterprise.database import current_access
    access = current_access.get()
    category, status, _ = error_details(exc)
    LOG.warning(json.dumps({"event": "execution_failure", "stage": stage,
        "category": type(exc).__name__, "cause_category": category,
        "provider_status": status, "request_id": str(access.request_id) if access else None,
        "duration_ms": round((time.monotonic() - started) * 1000), "attempt": attempt}))


def retry_delay(headers):
    value = headers.get("retry-after") or headers.get("Retry-After")
    if value is None:
        return 1.0
    try:
        seconds = float(value)
        return max(0.0, seconds) if math.isfinite(seconds) else None
    except (TypeError, ValueError):
        try:
            return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


def invoke(model, messages, *, stage, authorize=None):
    """Retry a single non-streamed call once, never replay a graph or completed tools.

    Unknown/network/timeout failures are ambiguous and are not retried: the provider
    may have completed them. SDK retries remain disabled. Long Retry-After values
    fail closed rather than sleeping beyond the request's budget.
    """
    started = time.monotonic()
    for attempt in (1, 2):
        deadline = _deadline.get()
        if deadline is not None and time.monotonic() + 30 > deadline:
            raise ExecutionBudgetExceeded("provider_budget_exhausted")
        if authorize:
            authorize()
        try:
            result = model.invoke(messages)
            metadata = getattr(result, "response_metadata", {}) or {}
            if metadata.get("finish_reason") in {"MAX_TOKENS", "SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT"}:
                LOG.warning(json.dumps({"event": "incomplete_response", "stage": stage,
                    "finish_reason": str(metadata.get("finish_reason"))}))
                raise IncompleteModelResponse("provider_output_incomplete")
            return result
        except Exception as exc:
            log_failure(exc, stage, started, attempt)
            _, status, headers = error_details(exc)
            delay = retry_delay(headers)
            if (attempt == 2 or status not in RETRYABLE or delay is None or delay > 5
                    or deadline is not None and time.monotonic() + delay + 30 > deadline):
                raise
            time.sleep(delay)
