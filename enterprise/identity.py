"""Provider exchange for pre-provisioned identities and short-lived application sessions."""

import hashlib
import os
import re
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


@dataclass(frozen=True)
class Principal:
    issuer: str
    subject: str
    expires_at: datetime


class InvalidIdentity(Exception):
    pass


class SupabaseIdentity:
    def __init__(self, issuer: str, public_key: str):
        import jwt

        parsed = urlsplit(issuer)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.path != "/auth/v1" or parsed.query or parsed.fragment or not public_key):
            raise ValueError("Configure an HTTPS Supabase Auth issuer and publishable key")
        self.issuer = issuer
        self.public_key = public_key
        self.keys = jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", timeout=5, lifespan=60)

    def verify(self, token: str) -> Principal:
        import jwt

        try:
            if not isinstance(token, str) or len(token) > 8192:
                raise InvalidIdentity()
            header = jwt.get_unverified_header(token)
            algorithm = header.get("alg")
            if algorithm not in ("ES256", "RS256") or not isinstance(header.get("kid"), str):
                raise InvalidIdentity()
            key = self.keys.get_signing_key_from_jwt(token)
            if key.algorithm_name != algorithm:
                raise InvalidIdentity()
            claims = jwt.decode(token, key.key, algorithms=[algorithm], issuer=self.issuer,
                                audience="authenticated", options={"require": ["exp", "iat", "sub", "iss", "aud"]})
            if claims.get("role") != "authenticated" or not claims["sub"] or len(claims["sub"]) > 256:
                raise InvalidIdentity()
            return Principal(self.issuer, claims["sub"], datetime.fromtimestamp(claims["exp"], UTC))
        except (jwt.PyJWTError, ValueError, OverflowError, TypeError) as exc:
            raise InvalidIdentity() from exc

    def login(self, email: str, password: str) -> Principal:
        import httpx

        response = httpx.post(
            f"{self.issuer}/token",
            params={"grant_type": "password"},
            headers={"apikey": self.public_key},
            json={"email": email, "password": password},
            timeout=8,
            follow_redirects=False,
        )
        if response.status_code in (400, 401, 403):
            raise InvalidIdentity()
        response.raise_for_status()
        return self.verify(response.json()["access_token"])


def configured_identity():
    issuer = os.environ.get("LEGAL_BRAIN_AUTH_ISSUER", "")
    key = os.environ.get("LEGAL_BRAIN_AUTH_PUBLISHABLE_KEY", "")
    return SupabaseIdentity(issuer, key) if issuer and key else None


def new_token():
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    if not TOKEN.fullmatch(token):
        raise InvalidIdentity()
    return hashlib.sha256(token.encode("ascii")).hexdigest()


class LoginBudget:
    """Small process-wide budget. Production needs a distributed ingress limit."""

    def __init__(self):
        self._attempts = deque()
        self._lock = threading.Lock()

    def allow(self):
        with self._lock:
            now = time.monotonic()
            while self._attempts and self._attempts[0] <= now - 60:
                self._attempts.popleft()
            if len(self._attempts) >= 30:
                return False
            self._attempts.append(now)
            return True
