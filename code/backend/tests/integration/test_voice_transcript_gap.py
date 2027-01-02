"""A short silence before the handover is no gap in the caller's words (feature 715)."""

import pytest

from tests.integration.test_voice_delegation_context import anyio_backend as anyio_backend
from tests.integration.test_voice_delegation_context import caller_lines, delegate, say, voice
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("answers_are_spoken")]


@pytest.mark.parametrize("wait_seconds", [0.0, 2.0], ids=["no wait configured", "wait configured"])
async def test_a_short_silence_before_the_handover_is_no_gap(
    live_case, text_execution_case, wait_seconds
):
    # FR-001 and FR-002: the last word ends 0.7 seconds before the handover.
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller, segment, socket = await voice(
        live_case, text_execution_case, transcription_wait_seconds=wait_seconds
    )
    waits = []
    heard = controller._caller_heard.wait

    async def waiting():
        waits.append(True)
        return await heard()

    controller._caller_heard.wait = waiting
    await say(controller, "caller", "The order number is twelve.", 0, 1000)
    await delegate(controller, segment, socket, 1700, "Order twelve.")
    await controller.process_next(emit=emit)
    assert caller_lines(requests) == ["[Caller, spoken] The order number is twelve."]
    assert waits == []
    await segment.close()
    await adapter.close()
