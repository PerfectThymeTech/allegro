"""Probe P1 (feature 008): does the new text deployment accept today's calls unchanged?

Each run sends one streamed Responses call the way the runtime calls the text model: low
reasoning effort, one synthetic function tool, one synthetic handoff tool, `max_output_tokens`
and `store=False`. It records whether the call was accepted and the time to its first output
event. The summary gives the acceptance count and the first-output p50 and p90 next to the
`gpt-6.1-sol` baseline (p50 3.1 s, p90 11.6 s). Any refused call means the model change is rolled
back (research R1).
"""

import asyncio
import statistics
import sys
import time
from collections.abc import Sequence
from typing import Any

import common

PROBE = "P1"
EFFORT = "low"
FIRST_OUTPUT_EVENTS = frozenset(
    {
        "response.output_text.delta",
        "response.function_call_arguments.delta",
        "response.output_item.added",
    }
)


def _function(name: str, description: str) -> dict[str, Any]:
    return {
        "type": "function",
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": {"order": {"type": "string"}},
            "required": ["order"],
            "additionalProperties": False,
        },
        "strict": True,
    }


def request(deployment: str) -> dict[str, Any]:
    return {
        "model": deployment,
        "instructions": common.TEXT_INSTRUCTIONS,
        "input": common.TEXT_PROMPT,
        "tools": [
            _function(common.TOOL_NAME, common.TOOL_DESCRIPTION),
            _function(common.HANDOFF_NAME, common.HANDOFF_DESCRIPTION),
        ],
        "reasoning": {"effort": EFFORT},
        "store": False,
        "max_output_tokens": 256,
        "stream": True,
    }


async def run_once(client: Any, deployment: str) -> dict[str, Any]:
    started = time.monotonic()
    first: float | None = None
    stream = await client.responses.create(**request(deployment))
    async for event in stream:
        if first is None and getattr(event, "type", None) in FIRST_OUTPUT_EVENTS:
            first = time.monotonic() - started
    return {"accepted": True, "first_output_seconds": None if first is None else round(first, 3)}


def summary(runs: int, accepted: int, errors: int, firsts: Sequence[float]) -> dict[str, Any]:
    ordered = sorted(firsts)
    p90 = ordered[min(len(ordered) - 1, round(0.9 * (len(ordered) - 1)))] if ordered else None
    return {
        "runs": runs,
        "accepted": accepted,
        "errors": errors,
        "first_output_p50": round(statistics.median(ordered), 3) if ordered else None,
        "first_output_p90": None if p90 is None else round(p90, 3),
        "baseline_p50": 3.1,
        "baseline_p90": 11.6,
        "keep_model": accepted == runs and errors == 0,
    }


async def run_all(runs: int) -> int:
    from openai import AsyncOpenAI

    settings = common.settings()
    credential = common.credential()
    accepted = errors = 0
    firsts: list[float] = []
    try:
        token = await credential.get_token(common.TOKEN_SCOPE)
        client = AsyncOpenAI(
            api_key=token.token, base_url=settings.text_endpoint + "/openai/v1/", max_retries=0
        )
        try:
            for index in range(runs):
                try:
                    value = await run_once(client, settings.text_deployment)
                except Exception as error:
                    outcome = "failed" if common.refused(error) else "error"
                    errors += outcome == "error"
                    common.result(PROBE, index, outcome, {"code": common.failure_code(error)})
                    continue
                accepted += 1
                if value["first_output_seconds"] is not None:
                    firsts.append(value["first_output_seconds"])
                common.result(PROBE, index, "passed", value)
        finally:
            await client.close()
    finally:
        await credential.close()
    value = summary(runs, accepted, errors, firsts)
    common.result(PROBE, "total", "summary", value)
    return 0 if value["keep_model"] else 1


def main(argv: Sequence[str] | None = None) -> int:
    options = common.arguments(__doc__ or PROBE, argv, default_runs=10)
    if options.preview:
        return common.preview(PROBE, ["responses.create.low_tools_handoff"])
    return asyncio.run(run_all(options.runs))


if __name__ == "__main__":
    sys.exit(main())
