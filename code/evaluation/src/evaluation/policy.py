"""Authenticate a single management request and authorize its effective data policy."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Any, Protocol

import jwt

from evaluation.settings import ADMIN, EDITOR, READER, Settings
from evaluation.validation import Refusal

type Document = dict[str, Any]
type Batch = dict[str, tuple[str | None, Document]]
type Clock = Callable[[], datetime]


class ConditionalWriter(Protocol):
    async def commit(self, partition: str, writes: Batch) -> None: ...


@dataclass(frozen=True, slots=True)
class Actor:
    subject: str
    roles: frozenset[str]
    caller_origin: str | None = None


@dataclass(frozen=True)
class Verifier:
    settings: Settings
    control: ConditionalWriter
    now: Clock

    async def verify(self, token: str, method: str, target: str, body: bytes) -> Actor:
        denied = Refusal("authentication_required", status=401)
        if not token or len(token) > 16384:
            raise denied
        try:
            header = jwt.get_unverified_header(token)
            if header.get("typ") != "evaluation+jwt" or header.get("crit"):
                raise denied
            claims = jwt.decode(
                token,
                self.settings.keys[header["kid"]],
                algorithms=["RS256"],
                audience=self.settings.audience,
                issuer=self.settings.issuer,
                options={
                    "require": ["iat", "exp", "iss", "aud", "sub", "jti"],
                    "strict_aud": True,
                    # Use the same injected UTC clock for all three temporal checks below.
                    "verify_iat": False,
                    "verify_exp": False,
                    "verify_nbf": False,
                },
            )
        except jwt.PyJWTError, KeyError, ValueError, TypeError, RecursionError:
            raise denied from None
        now = self.now().timestamp()
        issued, expires = claims["iat"], claims["exp"]
        start = claims.get("nbf", issued)
        roles = claims.get("roles")
        origin = claims.get("caller_origin")
        if "caller_origin" in claims and origin not in ("session", "recording"):
            raise denied
        if (
            any(type(value) is not int for value in (issued, expires, start))
            or not issued <= now < expires <= issued + 60
            or start > now
            or claims.get("tid") != self.settings.tenant
            or claims.get("idtyp") != "user"
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", claims["sub"])
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", claims["jti"])
            or not isinstance(roles, list)
            or not all(isinstance(role, str) for role in roles)
            or claims.get("method") != method
            or claims.get("target") != target
            or claims.get("sha256") != sha256(body).hexdigest()
        ):
            raise denied
        try:
            await self.control.commit(
                self.settings.tenant, {"nonce:" + claims["jti"]: (None, {"ttl": 120})}
            )
        except FileExistsError:
            raise denied from None
        return Actor(claims["sub"], frozenset(roles), origin)


def authorize(
    settings: Settings, actor: Actor, action: str, *, real: bool = False, owner: str | None = None
) -> None:
    editor = EDITOR in actor.roles
    tester = settings.tester_role in actor.roles
    protected = bool(actor.roles & {ADMIN, READER})
    permitted = {
        "read": protected if real else editor or tester or ADMIN in actor.roles,
        "write": editor,
        "delete": editor,
        "draft": editor and owner == actor.subject and (not real or protected),
        "discard": editor and owner == actor.subject,
        "rate": (editor or tester) and (not real or protected),
    }
    if not permitted.get(action, False):
        raise Refusal("permission_denied", status=403)
    if real and action not in {"delete", "discard"} and not settings.allow_real_personal_data:
        raise Refusal("real_data_disabled", status=403)
