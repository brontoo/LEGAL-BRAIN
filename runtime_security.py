"""Enterprise deployment guard. Diagnostics omit configuration values."""

import os
from collections.abc import Mapping


def authentication_required(environ: Mapping[str, str] | None = None) -> bool:
    env = os.environ if environ is None else environ
    return (any(env.get(name, "").strip().lower() in {"production", "prod"}
                for name in ("APP_ENV", "ENVIRONMENT", "NODE_ENV"))
            or env.get("REQUIRE_API_TOKEN", "").strip().lower() == "true")


def validate_enterprise_configuration(environ: Mapping[str, str] | None = None) -> None:
    env = os.environ if environ is None else environ
    if not authentication_required(env):
        return
    required = ("LEGAL_BRAIN_DATABASE_URL", "LEGAL_BRAIN_AUTH_ISSUER", "LEGAL_BRAIN_AUTH_PUBLISHABLE_KEY")
    if any(not env.get(name, "").strip() for name in required) or len(env.get("LEGAL_BRAIN_INGRESS_KEY", "")) < 32:
        raise RuntimeError("Backend authentication required: configure enterprise identity and restricted database")
