"""One text spoken by the runtime's speech model, without tools and without storage there."""

import asyncio
import base64
from collections.abc import Callable

import httpx2
from openai import APIStatusError

from caller_runtime.adapters.foundry_text import bounded_client, quiet_model_diagnostics
from caller_runtime.domain.judging import JudgeRefused
from caller_runtime.domain.ports import CredentialPort
from caller_runtime.domain.speech import MAX_SOUND_BYTES, Voice

# Below the 240 seconds after which the ingress ends a call.
ANSWER_SECONDS = 180.0
# The sound is Base64 inside the answer; the rest is for the transcript and the format.
MAX_ANSWER_BYTES = MAX_SOUND_BYTES * 4 // 3 + 1024 * 1024


class FoundrySpeech:
    def __init__(
        self,
        *,
        endpoint: str,
        deployment: str,
        credential: Callable[[], CredentialPort | None],
        transport: httpx2.AsyncBaseTransport | None,
    ) -> None:
        self._endpoint, self._deployment = endpoint, deployment
        self._credential, self._transport = credential, transport

    async def speak(self, instructions: str, document: str, voice: Voice) -> tuple[bytes, str]:
        """Raw sound (24 kHz, mono, 16 bits) and its words; the model is asked exactly once."""
        credential = self._credential()
        if credential is None:
            raise JudgeRefused("upstream_unavailable")
        quiet_model_diagnostics()
        try:
            async with asyncio.timeout(ANSWER_SECONDS):
                token = await credential.get_token("https://ai.azure.com/.default")
                async with bounded_client(
                    self._endpoint,
                    token.token,
                    self._transport,
                    ANSWER_SECONDS,
                    limit=MAX_ANSWER_BYTES,
                ) as client:
                    answer = await client.chat.completions.create(
                        model=self._deployment,
                        modalities=["text", "audio"],
                        audio={"voice": voice, "format": "pcm16"},
                        messages=[
                            {"role": "system", "content": instructions},
                            {"role": "user", "content": document},
                        ],
                        store=False,
                    )
        except APIStatusError as error:
            if error.status_code == 429:
                raise JudgeRefused("capacity_unavailable") from None
            # The provider's content filter refuses with 400; asking again later wouldn't help.
            if error.status_code == 400:
                raise JudgeRefused("unusable_answer") from None
            raise JudgeRefused("upstream_unavailable") from None
        except Exception:
            raise JudgeRefused("upstream_unavailable") from None
        try:
            audio = answer.choices[0].message.audio
            sound = base64.b64decode(audio.data, validate=True) if audio else b""
            words = audio.transcript if audio else ""
        except AttributeError, IndexError, TypeError, ValueError:
            # The client doesn't check that an answer has all its fields.
            raise JudgeRefused("unusable_answer") from None
        if not isinstance(words, str) or not sound or len(sound) % 2:
            raise JudgeRefused("unusable_answer")
        if len(sound) > MAX_SOUND_BYTES:
            raise JudgeRefused("unusable_answer")
        return sound, words
