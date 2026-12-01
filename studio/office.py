"""Presentation metadata and typed delegation allowlist for the shared office."""

from functools import lru_cache
import json
from pathlib import Path

REGISTRY = Path(__file__).resolve().parents[1] / "frontend/lib/intelligent-office.json"


@lru_cache(maxsize=1)
def registry():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def office_operations(character, operation):
    return operation in registry().get(character, {}).get("operations", ())
