"""Asks the runtime's model for a judge or a simulated caller, with a permit for this request.

A permit is bound to the conversation and the request body and is never used again, so every
attempt signs a new one. A failure carries one fixed code, never what the runtime answered.
"""

import asyncio
import hashlib
import json
import secrets
from collections.abc import Callable
from datetime import datetime
from typing import Any, Final, Literal, get_args

import httpx
import jwt
from azure.core.exceptions import AzureError
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey

from management_app.adapters.test_session_client import WorkloadCredential
from management_app.models.evaluation_runs import CallerTurn
from management_app.models.judging import Cause, Finding

PATH: Final = "/v1/evaluation/judge"
CALLER_PATH: Final = "/v1/evaluation/caller-turn"
WRITTEN_PATH: Final = "/v1/evaluation/written-caller"
MAX_BYTES: Final = 1024 * 1024
# The runtime gives the model 30 seconds.
CALL_SECONDS: Final = 40
PERMIT_SECONDS: Final = 30
# The runtime is full or out of reach, so the model wasn't asked.
WAITING: Final = frozenset({"capacity_unavailable", "upstream_unavailable"})


class JudgeFailed(Exception):
    """No result: `unusable_answer`, one of `WAITING`, or the cause of an error."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class JudgePermits:
    """Signs with the key of the start permits, for an audience per purpose."""

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        tenant_id: str,
        key_id: str,
        signing_key: RSAPrivateKey,
        utc_now: Callable[[], datetime],
    ) -> None:
        self._claims = {"iss": issuer, "tenantId": tenant_id}
        self._audience = audience
        self._key_id, self._key, self._utc_now = key_id, signing_key, utc_now

    def sign(
        self,
        body: bytes,
        *,
        actor_id: str,
        conversation_id: str,
        purpose: Literal["judge", "caller", "speech"] = "judge",
    ) -> str:
        now = int(self._utc_now().timestamp())
        return jwt.encode(
            self._claims
            | {
                "aud": f"{self._audience}/{purpose}",
                "iat": now,
                "exp": now + PERMIT_SECONDS,
                "jti": secrets.token_hex(32),
                "actorId": actor_id,
                "conversationId": conversation_id,
                "bodySha256": hashlib.sha256(body).hexdigest(),
            },
            self._key,
            algorithm="RS256",
            headers={"kid": self._key_id, "typ": "JWT"},
        )


class JudgeClient:
    def __init__(
        self,
        *,
        origin: str,
        audience: str,
        credential: WorkloadCredential,
        permits: JudgePermits,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._origin, self._scope = f"https://{origin}", f"api://{audience}/.default"
        self._credential, self._permits, self._transport = credential, permits, transport

    async def judge(
        self, request: dict[str, Any], *, actor_id: str, conversation_id: str
    ) -> Finding:
        """The verdict, or `JudgeFailed`."""
        content = await self._asked(
            PATH, request, actor_id=actor_id, conversation_id=conversation_id
        )
        try:
            return Finding.model_validate_json(content)
        except ValueError:
            raise JudgeFailed("unusable_answer") from None

    async def caller_turn(
        self, request: dict[str, Any], *, actor_id: str, conversation_id: str
    ) -> CallerTurn:
        """The next message of a simulated caller, or `JudgeFailed`."""
        content = await self._asked(
            CALLER_PATH, request, actor_id=actor_id, conversation_id=conversation_id
        )
        try:
            return CallerTurn.model_validate_json(content)
        except ValueError:
            raise JudgeFailed("unusable_answer") from None

    async def written_caller(
        self, request: dict[str, Any], *, actor_id: str, conversation_id: str
    ) -> dict[str, Any]:
        """A caller written from a conversation, not checked yet, or `JudgeFailed`."""
        content = await self._asked(
            WRITTEN_PATH, request, actor_id=actor_id, conversation_id=conversation_id
        )
        try:
            answer = json.loads(content)
        except ValueError:
            answer = None
        if not isinstance(answer, dict):
            raise JudgeFailed("unusable_answer")
        return answer

    async def _asked(
        self,
        path: str,
        request: dict[str, Any],
        *,
        actor_id: str,
        conversation_id: str,
    ) -> bytes:
        purpose: Literal["judge", "caller"] = "judge" if path == PATH else "caller"
        header = f"X-{purpose.capitalize()}-Permit"
        body = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()
        if len(body) > MAX_BYTES:
            raise JudgeFailed("too_long")
        try:
            async with asyncio.timeout(CALL_SECONDS):
                token = await self._credential.get_token(self._scope)
                permit = self._permits.sign(
                    body, actor_id=actor_id, conversation_id=conversation_id, purpose=purpose
                )
                async with httpx.AsyncClient(
                    transport=self._transport,
                    follow_redirects=False,
                    trust_env=False,
                    timeout=httpx.Timeout(CALL_SECONDS, connect=10),
                ) as client:
                    response = await client.post(
                        self._origin + path,
                        headers={
                            "Authorization": "Bearer " + token.token,
                            "Content-Type": "application/json",
                            header: permit,
                        },
                        content=body,
                    )
        except httpx.HTTPError, AzureError, TimeoutError:
            raise JudgeFailed("upstream_unavailable") from None
        if response.status_code != 200:
            raise JudgeFailed(_code(response))
        return response.content


def _code(response: httpx.Response) -> str:
    try:
        code = response.json()["error"]["code"]
    except ValueError, KeyError, TypeError:
        code = None
    if code in {"unusable_answer", *WAITING, *get_args(Cause)}:
        return str(code)
    # An older runtime doesn't know the path, and a gateway answers for one that is down.
    if response.status_code == 404 or response.status_code >= 500:
        return "upstream_unavailable"
    return "refused"
