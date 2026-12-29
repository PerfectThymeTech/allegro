"""The runtime's speech model speaks one text or listens to one call, without tools and without
storage there."""

import asyncio
import base64
import struct
from collections.abc import Awaitable, Callable, Mapping
from typing import Final

import httpx2
from openai import APIStatusError, APITimeoutError, AsyncOpenAI
from openai.types.chat import ChatCompletion

from caller_runtime.adapters.foundry_text import bounded_client, quiet_model_diagnostics
from caller_runtime.domain.judging import JudgeRefused, RefusalCode
from caller_runtime.domain.listening import ANNOUNCEMENT, SAMPLES_A_SECOND
from caller_runtime.domain.ports import CredentialPort
from caller_runtime.domain.speech import MAX_SOUND_BYTES, Voice

# Below the 240 seconds after which the ingress ends a call.
ANSWER_SECONDS = 180.0
# The caller has already sent the sound of a whole call in this time.
LISTEN_SECONDS = 120.0
# The sound is Base64 inside the answer; the rest is for the transcript and the format.
MAX_ANSWER_BYTES = MAX_SOUND_BYTES * 4 // 3 + 1024 * 1024
MAX_HEARD_BYTES = 256 * 1024
MAX_HEARD_TOKENS = 512
# The provider's content filter refuses with 400; asking again later wouldn't help.
REFUSALS: Final[Mapping[int, RefusalCode]] = {
    400: "unusable_answer",
    429: "capacity_unavailable",
}
# No access, no such deployment, or too much sound: asking again can't help either.
LISTEN_REFUSALS: Final[Mapping[int, RefusalCode]] = {
    **REFUSALS,
    401: "refused",
    403: "refused",
    404: "refused",
    413: "refused",
}


def as_wav(sound: memoryview) -> str:
    """Base64 of a WAV file with this sound: one channel, 16 bits a sample."""
    form = struct.pack(
        "<4sIHHIIHH", b"fmt ", 16, 1, 1, SAMPLES_A_SECOND, SAMPLES_A_SECOND * 2, 2, 16
    )
    head = b"RIFF" + struct.pack("<I", 36 + len(sound)) + b"WAVE" + form
    data = struct.pack("<4sI", b"data", len(sound))
    return base64.b64encode(b"".join((head, data, sound))).decode("ascii")


class FoundrySpeech:
    def __init__(
        self,
        *,
        endpoint: str,
        deployment: str,
        credential: Callable[[], CredentialPort | None],
        transport: httpx2.AsyncBaseTransport | None,
    ) -> None:
        self._endpoint, self.deployment = endpoint, deployment
        self._credential, self._transport = credential, transport

    async def speak(self, instructions: str, document: str, voice: Voice) -> tuple[bytes, str]:
        """Raw sound (24 kHz, mono, 16 bits) and its words; the model is asked exactly once."""
        answer = await self._asked(
            lambda client: client.chat.completions.create(
                model=self.deployment,
                modalities=["text", "audio"],
                audio={"voice": voice, "format": "pcm16"},
                messages=[
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": document},
                ],
                store=False,
            ),
            seconds=ANSWER_SECONDS,
            limit=MAX_ANSWER_BYTES,
        )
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

    async def listen(self, instructions: str, sound: memoryview) -> str:
        """The text of the answer, empty when it isn't complete; the model is asked exactly once."""
        encoded = await asyncio.to_thread(as_wav, sound)
        answer = await self._asked(
            lambda client: client.chat.completions.create(
                model=self.deployment,
                modalities=["text"],
                messages=[
                    {"role": "system", "content": instructions},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": ANNOUNCEMENT},
                            {
                                "type": "input_audio",
                                "input_audio": {"data": encoded, "format": "wav"},
                            },
                        ],
                    },
                ],
                store=False,
                max_completion_tokens=MAX_HEARD_TOKENS,
            ),
            seconds=LISTEN_SECONDS,
            limit=MAX_HEARD_BYTES,
            refusals=LISTEN_REFUSALS,
            late="unusable_answer",
        )
        if not answer.choices or answer.choices[0].finish_reason != "stop":
            return ""
        return answer.choices[0].message.content or ""

    async def _asked(
        self,
        ask: Callable[[AsyncOpenAI], Awaitable[ChatCompletion]],
        *,
        seconds: float,
        limit: int,
        refusals: Mapping[int, RefusalCode] = REFUSALS,
        late: RefusalCode = "upstream_unavailable",
    ) -> ChatCompletion:
        credential = self._credential()
        if credential is None:
            raise JudgeRefused("upstream_unavailable")
        quiet_model_diagnostics()
        try:
            async with asyncio.timeout(seconds):
                token = await credential.get_token("https://ai.azure.com/.default")
                async with bounded_client(
                    self._endpoint, token.token, self._transport, seconds, limit=limit
                ) as client:
                    return await ask(client)
        except TimeoutError, APITimeoutError:
            raise JudgeRefused(late) from None
        except APIStatusError as error:
            code = refusals.get(error.status_code, "upstream_unavailable")
            raise JudgeRefused(code) from None
        except Exception:
            raise JudgeRefused("upstream_unavailable") from None
