"""Asks the runtime's model for a judge or a simulated caller, with a permit for this request.

A permit is bound to the conversation and the request body and is never used again, so every
attempt signs a new one. A failure carries one fixed code, never what the runtime answered.
"""

import asyncio
import hashlib
import json
import secrets
from collections.abc import AsyncIterator, Callable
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
LISTEN_PATH: Final = "/v1/evaluation/listen"
WRITTEN_PATH: Final = "/v1/evaluation/written-caller"
REVIEW_PATH: Final = "/v1/evaluation/prompt-review"
MAX_BYTES: Final = 1024 * 1024
# The runtime gives the model 30 seconds.
CALL_SECONDS: Final = 40
# It takes up to 20 seconds of sound and gives the model two minutes.
LISTEN_SECONDS: Final = 150
PIECE_BYTES: Final = 256 * 1024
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
        return self.sign_hash(
            hashlib.sha256(body).hexdigest(),
            actor_id=actor_id,
            conversation_id=conversation_id,
            purpose=purpose,
        )

    def sign_hash(
        self,
        digest: str,
        *,
        actor_id: str,
        conversation_id: str,
        purpose: Literal["judge", "caller", "speech", "listen"],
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
                "bodySha256": digest,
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

    async def listen(
        self,
        rubric: str,
        turns: int,
        sound: bytearray,
        *,
        actor_id: str,
        conversation_id: str,
    ) -> Finding:
        """The score for how the agent sounds, or `JudgeFailed`."""
        line = json.dumps({"rubric": rubric, "turns": turns}, ensure_ascii=False)
        head = line.encode() + b"\n"

        async def pieces() -> AsyncIterator[bytes]:
            yield head
            for start in range(0, len(sound), PIECE_BYTES):
                yield bytes(sound[start : start + PIECE_BYTES])

        digest = hashlib.sha256()
        async for piece in pieces():
            digest.update(piece)
            # Ten minutes of sound take a moment, in which no call may stop.
            await asyncio.sleep(0)

        def permit() -> str:
            return self._permits.sign_hash(
                digest.hexdigest(),
                actor_id=actor_id,
                conversation_id=conversation_id,
                purpose="listen",
            )

        headers = {
            "Content-Type": "application/octet-stream",
            "Content-Length": str(len(head) + len(sound)),
        }
        content = await self._sent(
            LISTEN_PATH, "Listen", permit, headers, pieces(), seconds=LISTEN_SECONDS
        )
        try:
            finding = Finding.model_validate_json(content)
        except ValueError:
            finding = None
        if finding is None or finding.outcome != "score":
            raise JudgeFailed("unusable_answer")
        return finding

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
        return await self._document(
            WRITTEN_PATH, request, actor_id=actor_id, conversation_id=conversation_id
        )

    async def prompt_review(self, request: dict[str, Any]) -> dict[str, Any]:
        """A review of a prompt, not checked yet, or `JudgeFailed`. It reads no conversation."""
        return await self._document(
            REVIEW_PATH, request, actor_id="evaluation-1", conversation_id="prompt-review"
        )

    async def _document(self, path: str, request: dict[str, Any], **who: str) -> dict[str, Any]:
        content = await self._asked(path, request, **who)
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
        body = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()
        if len(body) > MAX_BYTES:
            raise JudgeFailed("too_long")

        def permit() -> str:
            return self._permits.sign(
                body, actor_id=actor_id, conversation_id=conversation_id, purpose=purpose
            )

        headers = {"Content-Type": "application/json"}
        return await self._sent(path, purpose.capitalize(), permit, headers, body)

    async def _sent(
        self,
        path: str,
        purpose: str,
        permit: Callable[[], str],
        headers: dict[str, str],
        content: bytes | AsyncIterator[bytes],
        *,
        seconds: int = CALL_SECONDS,
    ) -> bytes:
        try:
            async with asyncio.timeout(seconds):
                token = await self._credential.get_token(self._scope)
                headers |= {
                    "Authorization": "Bearer " + token.token,
                    f"X-{purpose}-Permit": permit(),
                }
                async with httpx.AsyncClient(
                    transport=self._transport,
                    follow_redirects=False,
                    trust_env=False,
                    timeout=httpx.Timeout(seconds, connect=10),
                ) as client:
                    response = await client.post(
                        self._origin + path, headers=headers, content=content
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
