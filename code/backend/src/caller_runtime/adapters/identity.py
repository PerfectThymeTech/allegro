"""Verifies the signed permits minted by the management console, one kind per verifier.

Input: the compact RS256 JWT. Output: a validated `StartPermit` or `JudgePermit`. The kinds have
different audiences and claims, so neither verifier accepts the other's permit. Keys are fixed at
construction (1-4 RSA keys of 2,048-8,192 bits); the key id must name one of them and the algorithm
is not negotiated. Duplicate JSON keys, unknown header fields, oversized tokens and a clock that
moves backwards are rejected. Every failure raises the same code of its kind, so callers learn
nothing about why.
"""

import hashlib
import hmac
import json
import math
import re
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from jwt.utils import base64url_decode

from caller_runtime.adapters.strict_json import unique_object
from caller_runtime.domain.conversation import RecordingRequest, StartPermit, utc
from caller_runtime.domain.judging import JudgePermit

# Far more than two requests at a time can use up while their permits are valid.
MAX_USED_PERMITS = 1000


class _PermitVerifier:
    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        keys: Mapping[str, bytes],
        utc_now: Callable[[], datetime],
        max_clock_skew_seconds: float,
    ) -> None:
        try:
            if (
                not issuer
                or len(issuer) > 512
                or not audience
                or len(audience) > 512
                or not 1 <= len(keys) <= 4
                or utc_now is None
                or type(max_clock_skew_seconds) not in (int, float)
                or not math.isfinite(max_clock_skew_seconds)
                or not 0 <= max_clock_skew_seconds <= 1
            ):
                raise ValueError("invalid_binding")
            self._keys: dict[str, RSAPublicKey] = {}
            for name, encoded in keys.items():
                if (
                    not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", name)
                    or not isinstance(encoded, bytes)
                    or len(encoded) > 16384
                ):
                    raise ValueError("invalid_verification_key")
                key = serialization.load_pem_public_key(encoded)
                if not isinstance(key, RSAPublicKey) or not 2048 <= key.key_size <= 8192:
                    raise ValueError("invalid_verification_key")
                self._keys[name] = key
        except Exception:
            raise ValueError("invalid_test_permit_configuration") from None
        self._issuer, self._audience, self._utc_now = issuer, audience, utc_now
        self._skew = timedelta(seconds=max_clock_skew_seconds)
        self._last_observed: datetime | None = None

    def _claims(self, raw: str) -> dict[str, Any]:
        if not isinstance(raw, str) or not raw or len(raw.encode("utf-8")) > 6144:
            raise ValueError("invalid_permit")
        segments = raw.split(".")
        if len(segments) != 3:
            raise ValueError("invalid_permit")
        header = json.loads(base64url_decode(segments[0]), object_pairs_hook=unique_object)
        payload = json.loads(base64url_decode(segments[1]), object_pairs_hook=unique_object)
        if (
            not isinstance(header, dict)
            or set(header) != {"alg", "typ", "kid"}
            or header["alg"] != "RS256"
            or header["typ"] != "JWT"
            or not isinstance(header["kid"], str)
            or header["kid"] not in self._keys
            or not isinstance(payload, dict)
        ):
            raise ValueError("invalid_permit")
        claims: dict[str, Any] = jwt.decode(
            raw,
            key=self._keys[header["kid"]],
            algorithms=["RS256"],
            audience=self._audience,
            issuer=self._issuer,
            options={
                # Each verifier checks time claims against the injected clock and its skew bound.
                "verify_exp": False,
                "verify_iat": False,
                "verify_nbf": False,
                "require": ["iss", "aud", "iat", "exp"],
            },
        )
        if claims != payload:
            # The signed payload must equal what was parsed with strict duplicate-key checks.
            raise ValueError("invalid_permit")
        return claims

    def _now(self) -> datetime:
        now = utc(self._utc_now())
        if self._last_observed is not None and now < self._last_observed:
            raise ValueError("clock_unavailable")
        self._last_observed = now
        return now


class TestPermitVerifier(_PermitVerifier):
    __test__ = False

    async def verify(self, raw: str) -> StartPermit:
        try:
            claims = self._claims(raw)
            recording = "recording" in claims
            extension = claims.pop("recording", None)
            permit = StartPermit.model_validate_json(json.dumps(claims, allow_nan=False))
            now = self._now()
            if (
                permit.issued_at > now + self._skew
                or now + self._skew < permit.admission_started_at
                or now + self._skew >= min(permit.admission_deadline_utc, permit.auth_expires_at)
                or (now + self._skew).timestamp() >= permit.expires_epoch
            ):
                raise ValueError("expired_permit")
            if recording and permit.caller_sha256 is not None:
                # Only the side that answers a simulated call records it, with both voices.
                raise PermissionError("invalid_test_permit")
            if recording:
                if permit.mode != "speech":
                    raise ValueError("invalid_permit")
                try:
                    request = RecordingRequest.model_validate(extension)
                except ValueError:
                    request = None
                return permit.model_copy(update={"recording": request})
            return permit
        except Exception:
            raise PermissionError("invalid_test_permit") from None


class JudgePermitVerifier(_PermitVerifier):
    """Accepts a permit once, and only together with the request body that it was signed for."""

    def __init__(self, **binding: Any) -> None:
        super().__init__(**binding)
        self._used: dict[str, int] = {}

    def verify(self, raw: str, body: bytes) -> JudgePermit:
        return self._accept(raw, body)

    def open(self, raw: str) -> JudgePermit:
        """For a body that is too large to read before the permit is known to be good.

        It uses up the permit. The caller has to compare the body with `body_sha256`.
        """
        return self._accept(raw, None)

    def _accept(self, raw: str, body: bytes | None) -> JudgePermit:
        try:
            permit = JudgePermit.model_validate_json(json.dumps(self._claims(raw)))
            earliest = self._now().timestamp()
            latest = earliest + self._skew.total_seconds()
            if permit.issued_epoch > latest or latest >= permit.expires_epoch:
                raise ValueError("expired_permit")
            if body is not None and not hmac.compare_digest(
                permit.body_sha256, hashlib.sha256(body).hexdigest()
            ):
                raise ValueError("other_body")
            self._used = {key: end for key, end in self._used.items() if end > earliest}
            if permit.nonce in self._used or len(self._used) >= MAX_USED_PERMITS:
                raise ValueError("used_permit")
            self._used[permit.nonce] = permit.expires_epoch
            return permit
        except Exception:
            raise PermissionError("invalid_test_permit") from None
