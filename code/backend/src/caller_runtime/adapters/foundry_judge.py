"""One answer of the runtime's text model to a judge, without tools and without storage there."""

import asyncio
from collections.abc import Callable
from typing import Any, NamedTuple, cast

import httpx2
from openai import APIStatusError, APITimeoutError

from caller_runtime.adapters.foundry_text import bounded_client, quiet_model_diagnostics
from caller_runtime.domain.judging import JudgeRefused
from caller_runtime.domain.ports import CredentialPort

ANSWER_SECONDS = 30.0
MAX_OUTPUT_TOKENS = 2048


class Tokens(NamedTuple):
    question: int = 0
    answer: int = 0


class FoundryJudge:
    def __init__(
        self,
        *,
        endpoint: str,
        deployment: str,
        credential: Callable[[], CredentialPort | None],
        max_input_tokens: int,
        reasoning_effort: str,
        transport: httpx2.AsyncBaseTransport | None,
    ) -> None:
        self._endpoint, self.deployment, self._credential = endpoint, deployment, credential
        self._max_input_tokens, self._effort = max_input_tokens, reasoning_effort
        self._transport = transport

    async def answer(
        self,
        instructions: str,
        document: str,
        answer_format: dict[str, Any],
        max_output_tokens: int = MAX_OUTPUT_TOKENS,
    ) -> str:
        """The text of the answer, empty when the model refused; it is asked exactly once."""
        return (
            await self.counted_answer(instructions, document, answer_format, max_output_tokens)
        )[0]

    async def counted_answer(
        self,
        instructions: str,
        document: str,
        answer_format: dict[str, Any],
        max_output_tokens: int = MAX_OUTPUT_TOKENS,
    ) -> tuple[str, Tokens]:
        """The same answer with what it cost."""
        # A token has at least one byte, so this is never too low. The rest is for the format.
        size = len(instructions.encode("utf-8")) + len(document.encode("utf-8"))
        if size + 4096 > self._max_input_tokens:
            raise JudgeRefused("too_long")
        credential = self._credential()
        if credential is None:
            raise JudgeRefused("upstream_unavailable")
        quiet_model_diagnostics()
        try:
            async with asyncio.timeout(ANSWER_SECONDS):
                token = await credential.get_token("https://ai.azure.com/.default")
                async with bounded_client(
                    self._endpoint, token.token, self._transport, ANSWER_SECONDS
                ) as client:
                    response = await client.responses.create(
                        model=self.deployment,
                        instructions=instructions,
                        input=document,
                        store=False,
                        reasoning=cast(Any, {"effort": self._effort}),
                        max_output_tokens=max_output_tokens,
                        text=cast(Any, {"format": answer_format}),
                    )
            usage = response.usage
            tokens = Tokens(usage.input_tokens, usage.output_tokens) if usage else Tokens()
            return response.output_text if response.status == "completed" else "", tokens
        except TimeoutError, APITimeoutError:
            raise JudgeRefused("unusable_answer") from None
        except APIStatusError as error:
            if error.status_code == 429:
                raise JudgeRefused("capacity_unavailable") from None
            # The provider's content filter refuses with 400; asking for an hour wouldn't help.
            if error.status_code == 400:
                raise JudgeRefused("unusable_answer") from None
            raise JudgeRefused("upstream_unavailable") from None
        except Exception:
            raise JudgeRefused("upstream_unavailable") from None
