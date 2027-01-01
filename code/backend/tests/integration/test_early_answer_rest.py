"""GPT-Live gets the rest of an answer while it still says the first sentence (issue 675)."""

import asyncio
import time
from types import SimpleNamespace

import pytest

from tests.integration.test_early_answer import AGAIN, FIRST, ONCE, REST, SPOKEN, until
from tests.integration.test_early_answer import admission_case as admission_case
from tests.integration.test_early_answer import anyio_backend as anyio_backend
from tests.integration.test_early_answer import authority_store as authority_store
from tests.integration.test_early_answer import call as call
from tests.integration.test_early_answer import live_case as live_case
from tests.integration.test_early_answer import quick as quick
from tests.integration.test_early_answer import (
    reviewed_runtime_options as reviewed_runtime_options,
)
from tests.integration.test_early_answer import signed_test_permit as signed_test_permit
from tests.integration.test_early_answer import text_execution_case as text_execution_case

pytestmark = pytest.mark.anyio

# When the breath and the "okay" of the caller come, after GPT-Live got the rest.
BREATHS = {
    "the okay after the breath": ("breath", "okay", "words"),
    "the okay before the breath": ("okay", "breath", "words"),
    "the okay after the sentence": ("breath", "words", "okay"),
}


@pytest.mark.parametrize("confirmed", ["quick", "late"])
@pytest.mark.parametrize("case", BREATHS)
async def test_a_breath_inside_the_first_sentence_does_not_hide_a_lost_rest(
    live_case, call, monkeypatch, case, confirmed
):
    """GPT-Live gets the rest while it still says the first sentence, and the "okay" drops it."""
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.3)
    before = asyncio.all_tasks()
    if confirmed == "late":
        call.acked.clear()
    await call.open(live_case)
    pause = call.write()
    await call.ask()
    call.read()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await call.sent.wait()
    pause.go.set()
    await call.hear(FIRST[:10])
    await until(lambda: call.given == ONCE)
    for step in BREATHS[case]:
        if step == "breath":
            # Longer than the gap after which GPT-Live speaks its next line.
            await asyncio.sleep(0.15)
        elif step == "okay":
            await call.hear("Okay.", "input")
        else:
            await call.hear(FIRST[10:])
    call.acked.set()
    await until(lambda: call.given == AGAIN)
    await call.hear(REST)
    await asyncio.wait_for(work, 4)
    assert call.given == AGAIN and call.results() == SPOKEN
    delivery = [(event["outcome"], event["reason_code"]) for event in call.events("test.delivery")]
    assert delivery == [("success", "caller_spoke")]
    await call.finish(before)


@pytest.mark.parametrize("heard", ["at the first attempt", "at the second attempt"])
async def test_the_log_shows_the_wait_and_the_pause_before_the_rest(
    live_case, call, monkeypatch, heard
):
    """Issue 675 (FR-008, FR-009): a breath inside the first sentence doesn't end the turn."""
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.3)
    before = asyncio.all_tasks()
    await call.open(live_case)
    pause, timing = call.write(), call.controller.timing
    await call.ask()
    clock = SimpleNamespace(now=time.monotonic())
    timing.clock = lambda: clock.now

    def sound(after):
        clock.now += after
        timing.audio_sent(timing.audio_received())

    call.read()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await call.sent.wait()
    pause.go.set()
    await until(lambda: timing._turn.written is not None)
    sound(0.75)
    await call.hear(FIRST[:10])
    await until(lambda: call.given == ONCE)
    sound(0.3)
    await call.hear(FIRST[10:])
    if heard == "at the second attempt":
        await call.hear("Okay.", "input")
        await until(lambda: call.given == AGAIN)
    sound(1.5)
    sound(0.02)
    assert not call.events("test.turn")
    await call.hear(REST)
    await asyncio.wait_for(work, 4)
    assert not call.events("test.turn")
    sound(0.02)
    (logged,) = call.events("test.turn")
    assert (logged["reason_code"], logged["early"]) == ("completed", "true")
    assert (logged["rest_wait_seconds"], logged["pause_seconds"]) == ("0.75", "1.5")
    assert call.results() == SPOKEN
    await call.finish(before)
