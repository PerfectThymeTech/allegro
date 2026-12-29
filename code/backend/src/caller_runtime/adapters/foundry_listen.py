"""One answer of the runtime's speech model to a sound, without tools and without storage there."""

import asyncio
import base64
import struct
from collections.abc import Callable

import httpx2
from openai import APIStatusError, APITimeoutError

from caller_runtime.adapters.foundry_text import bounded_client, quiet_model_diagnostics
from caller_runtime.domain.judging import JudgeRefused
from caller_runtime.domain.listening import ANNOUNCEMENT, SAMPLES_A_SECOND
from caller_runtime.domain.ports import CredentialPort

# A long call takes the model longer than a text. The ingress ends a request after 240 seconds.
ANSWER_SECONDS = 120.0
MAX_OUTPUT_TOKENS = 512
# No access, no such deployment, or too much sound: asking again can't help.
REFUSED_FOR_GOOD = frozenset({401, 403, 404, 413})


def as_wav(sound: memoryview) -> str:
    """Base64 of a WAV file with this sound: one channel, 16 bits a sample."""
    form = struct.pack(
        "<4sIHHIIHH", b"fmt ", 16, 1, 1, SAMPLES_A_SECOND, SAMPLES_A_SECOND * 2, 2, 16
    )
    head = b"RIFF" + struct.pack("<I", 36 + len(sound)) + b"WAVE" + form
    data = struct.pack("<4sI", b"data", len(sound))
    return base64.b64encode(b"".join((head, data, sound))).decode("ascii")


class FoundryListener:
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

    async def answer(self, instructions: str, sound: memoryview) -> str:
        """The text of the answer, empty when it isn't complete; it is asked exactly once."""
        credential = self._credential()
        if credential is None:
            raise JudgeRefused("upstream_unavailable")
        quiet_model_diagnostics()
        encoded = await asyncio.to_thread(as_wav, sound)
        try:
            async with asyncio.timeout(ANSWER_SECONDS):
                token = await credential.get_token("https://ai.azure.com/.default")
                async with bounded_client(
                    self._endpoint, token.token, self._transport, ANSWER_SECONDS
                ) as client:
                    response = await client.chat.completions.create(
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
                        max_completion_tokens=MAX_OUTPUT_TOKENS,
                    )
            if not response.choices or response.choices[0].finish_reason != "stop":
                return ""
            return response.choices[0].message.content or ""
        except TimeoutError, APITimeoutError:
            raise JudgeRefused("unusable_answer") from None
        except APIStatusError as error:
            if error.status_code == 429:
                raise JudgeRefused("capacity_unavailable") from None
            # The provider's content filter refuses with 400; asking again wouldn't help.
            if error.status_code == 400:
                raise JudgeRefused("unusable_answer") from None
            if error.status_code in REFUSED_FOR_GOOD:
                raise JudgeRefused("refused") from None
            raise JudgeRefused("upstream_unavailable") from None
        except Exception:
            raise JudgeRefused("upstream_unavailable") from None
