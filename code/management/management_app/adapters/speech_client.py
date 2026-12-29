"""Asks the runtime's model to read a text aloud, with a permit for this request."""

import asyncio
import json
from typing import Final, get_args

import httpx
from azure.core.exceptions import AzureError

from management_app.adapters.judge_client import WAITING, JudgePermits
from management_app.adapters.test_session_client import WorkloadCredential
from management_app.models.evaluation_speech import Difference

PATH: Final = "/v1/evaluation/speech"
# The runtime gives the model 180 seconds.
CALL_SECONDS: Final = 200
MAX_BYTES: Final = 30 * 1024 * 1024


class SpeechFailed(Exception):
    """No speech: `unusable_answer`, `refused` or one of `WAITING`."""

    def __init__(self, code: str, difference: Difference | None = None) -> None:
        super().__init__(code)
        self.code, self.difference = code, difference


class SpeechClient:
    def __init__(
        self,
        *,
        origin: str,
        audience: str,
        credential: WorkloadCredential,
        permits: JudgePermits,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url, self._scope = f"https://{origin}{PATH}", f"api://{audience}/.default"
        self._credential, self._permits, self._transport = credential, permits, transport

    async def speak(self, request: dict[str, str], *, conversation_id: str) -> bytes:
        """The speech as PCM with 24 kHz and 16 bits, or `SpeechFailed`."""
        body = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()
        try:
            async with asyncio.timeout(CALL_SECONDS):
                token = await self._credential.get_token(self._scope)
                permit = self._permits.sign(
                    body,
                    actor_id="evaluation-1",
                    conversation_id=conversation_id,
                    purpose="speech",
                )
                headers = {
                    "Authorization": "Bearer " + token.token,
                    "Content-Type": "application/json",
                    "X-Speech-Permit": permit,
                }
                async with (
                    httpx.AsyncClient(
                        transport=self._transport,
                        follow_redirects=False,
                        trust_env=False,
                        timeout=httpx.Timeout(CALL_SECONDS, connect=10),
                    ) as client,
                    client.stream("POST", self._url, headers=headers, content=body) as response,
                ):
                    content = bytearray()
                    async for part in response.aiter_bytes():
                        content += part
                        if len(content) > MAX_BYTES:
                            raise SpeechFailed("unusable_answer")
        except httpx.HTTPError, AzureError, TimeoutError:
            raise SpeechFailed("upstream_unavailable") from None
        if response.status_code != 200:
            raise _failure(response.status_code, bytes(content))
        if not content or len(content) % 2:
            raise SpeechFailed("unusable_answer")
        return bytes(content)


def _failure(status: int, content: bytes) -> SpeechFailed:
    try:
        error = json.loads(content)["error"]
        code, difference = error["code"], error.get("difference")
    except ValueError, KeyError, TypeError, AttributeError:
        code = difference = None
    if code == "unusable_answer":
        return SpeechFailed(code, difference if difference in get_args(Difference) else None)
    if code in WAITING:
        return SpeechFailed(code)
    # An older runtime doesn't know the path, and a gateway answers for one that is down.
    return SpeechFailed("upstream_unavailable" if status == 404 or status >= 500 else "refused")
