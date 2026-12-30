"""A voice client that asks learns when a request starts and ends (feature 585)."""

import asyncio
import json
import struct
import threading
from datetime import timedelta
from functools import partial
from types import SimpleNamespace

import pytest

from caller_runtime.adapters.gpt_live import GptLiveSession
from caller_runtime.api.voice import server_control
from caller_runtime.services.conversation import ConversationExecutor
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import release_model, wait_for
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import GOODBYE, general_commentary, speak, start
from tests.integration.test_voice_wait_feedback import asked, delegate
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = pytest.mark.usefixtures("answers_are_spoken")

ONE_REQUEST = ["started", "ended"]


@pytest.fixture
def work(monkeypatch):
    """The requests that are being worked on. Each one goes on until the test finishes it."""
    running = []

    async def execute(self, item, emit):
        done, loop = asyncio.Event(), asyncio.get_running_loop()
        step = SimpleNamespace(finish=partial(loop.call_soon_threadsafe, done.set), error=None)
        running.append(step)
        await done.wait()
        if step.error is not None:
            raise step.error
        await self._gate(item)

    monkeypatch.setattr(ConversationExecutor, "_execute", execute)
    return running


@pytest.fixture
def while_accepting(monkeypatch):
    """What happens while a request's acceptance still waits for the voice model."""
    append, actions = GptLiveSession.append_context, {}

    async def appended(self, delegation_id, content, **options):
        if options.get("quiet") and delegation_id in actions:
            await actions.pop(delegation_id)()
        return await append(self, delegation_id, content, **options)

    monkeypatch.setattr(GptLiveSession, "append_context", appended)
    return actions


class Call:
    """One voice call, with everything that its client received."""

    def __init__(self, endpoint, socket, *, ask=True, **options):
        settings = {"settings": {"requestStatus": True}} if ask else {}
        endpoint.controls.update(greeting="Unused", greeting_block=True)
        self.endpoint, self.received = endpoint, []
        self.browser, self.provider = start(endpoint, socket, **settings, **options)
        self.executor = endpoint.runtime._sessions[self.browser.ready["sessionId"]]

    @property
    def states(self):
        return [event["state"] for event in self.received if event["type"] == "request.status"]

    def until(self, *states):
        """Read until the client has exactly these states."""
        while self.states != list(states):
            assert self.states == list(states)[: len(self.states)], self.received
            frame = self.browser.socket.receive()
            if frame.get("bytes") is None:
                self.received.append(json.loads(frame["text"]))
                assert self.received[-1]["type"] != "ended", self.received
                continue
            _protocol, generation, sequence = struct.unpack(">BII", frame["bytes"][:9])
            self.browser.command(
                {"type": "audio.played", "generation": generation, "audioSequence": sequence}
            )

    def finish(self, *, stop=True):
        """End the call and return every state that the client got."""
        release_model(self.endpoint)
        if stop:
            self.browser.command({"type": "stop"})
        while not self.received or self.received[-1]["type"] != "ended":
            self.received += self.browser.until_ended()
        return self.states


def answered(call, work):
    work[0].finish()


def failed(call, work):
    work[0].error = PermissionError("model_unavailable")
    work[0].finish()


def out_of_time(call, work):
    work[0].error = TimeoutError()
    work[0].finish()


def goodbye(call, work):
    call.executor.begin_closing()
    work[0].finish()


@pytest.mark.parametrize("over", [answered, failed, out_of_time, goodbye])
def test_a_request_has_one_start_and_one_end(endpoint, work, over):
    with endpoint.connect() as socket:
        call = Call(endpoint, socket)
        delegate(endpoint, "delegation-1")
        call.until("started")
        wait_for(lambda: work)
        over(call, work)
        call.until(*ONE_REQUEST)
        assert call.finish() == ONE_REQUEST
    first = next(event for event in call.received if event["type"] == "request.status")
    assert first.keys() == {"type", "sessionId", "sequence", "generation", "state"}
    assert "request.status" not in str(endpoint.client.app.state.telemetry.events)


def test_an_answer_with_a_handover_is_one_request(endpoint):
    endpoint.controls.update(stream_block=True, handover=True)
    with endpoint.connect() as socket:
        call = Call(endpoint, socket)
        asked(endpoint, call.browser, call.provider, "delegation-1")
        release_model(endpoint)
        call.until(*ONE_REQUEST)
        assert call.finish() == ONE_REQUEST
    assert "agent.changed" in [event["type"] for event in call.received]


def test_a_client_that_does_not_ask_gets_no_event(endpoint, work):
    with endpoint.connect() as socket:
        call = Call(endpoint, socket, ask=False)
        delegate(endpoint, "delegation-1")
        wait_for(lambda: work)
        work[0].finish()
        wait_for(lambda: not call.executor.working)
        assert call.finish() == []


def test_a_goodbye_of_the_service_ends_the_request_before_the_call(endpoint, work, admission_case):
    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    signed_in_until = clock.utc_now() + timedelta(seconds=40)
    with endpoint.connect() as socket:
        call = Call(endpoint, socket, permit={"authExpiresAt": signed_in_until.isoformat()})
        delegate(endpoint, "delegation-1")
        call.until("started")
        wait_for(lambda: work)
        clock.advance((signed_in_until - clock.utc_now()).total_seconds() - 24.5)
        wait_for(lambda: call.executor._closing_started)
        work[0].finish()
        call.until(*ONE_REQUEST)
        wait_for(lambda: general_commentary(call.provider))
        speak(endpoint, "I could not finish that in this call. Goodbye!")
        assert call.finish(stop=False) == ONE_REQUEST
    assert call.received[-1]["code"] == "ended_by_server"


def test_a_call_stopped_during_a_request_ends_as_always(endpoint, work):
    with endpoint.connect() as socket:
        call = Call(endpoint, socket)
        delegate(endpoint, "delegation-1")
        call.until("started")
        assert call.finish() in (["started"], ONE_REQUEST)
    assert call.received[-1]["code"] == "stopped"


def test_a_repeated_message_starts_nothing(endpoint, work):
    with endpoint.connect() as socket:
        call = Call(endpoint, socket)
        delegate(endpoint, "delegation-1")
        delegate(endpoint, "delegation-1")
        delegate(endpoint, "delegation-2")
        # The third message has its start, so the second one was handled.
        call.until("started", "started")
        wait_for(lambda: work)
        work[0].finish()
        wait_for(lambda: len(work) == 2)
        work[1].finish()
        call.until("started", *ONE_REQUEST)
        assert call.finish() == ["started", *ONE_REQUEST]


def test_a_request_whose_time_ran_out_while_it_waited_is_over(endpoint, work, admission_case):
    clock = admission_case[3]
    with endpoint.connect() as socket:
        call = Call(endpoint, socket)
        delegate(endpoint, "delegation-1")
        delegate(endpoint, "delegation-2")
        call.until("started", "started")
        wait_for(lambda: work)
        waiting = call.executor.queue._pending.receipt.work
        clock.advance((waiting.work_deadline_utc - clock.utc_now()).total_seconds())
        work[0].finish()
        call.until("started", *ONE_REQUEST)
        assert len(work) == 1
        assert call.finish() == ["started", *ONE_REQUEST]


@pytest.mark.parametrize("over", [True, False], ids=["over", "goes on"])
def test_a_request_can_be_over_before_its_acceptance_is(endpoint, work, while_accepting, over):
    with endpoint.connect() as socket:
        call = Call(endpoint, socket)

        async def worked_on():
            work[0].finish()
            await asyncio.to_thread(wait_for, lambda: len(work) == 2)
            if over:
                work[1].finish()
                await asyncio.to_thread(wait_for, lambda: not call.executor.working)

        while_accepting["delegation-2"] = worked_on
        delegate(endpoint, "delegation-1")
        call.until("started")
        wait_for(lambda: work)
        delegate(endpoint, "delegation-2")
        if not over:
            call.until("started", "started")
            work[1].finish()
        expected = ONE_REQUEST if over else ["started", *ONE_REQUEST]
        call.until(*expected)
        # Neither a start nor an end is still to come, and the next request has both.
        wait_for(lambda: not call.executor.working)
        delegate(endpoint, "delegation-3")
        call.until(*expected, "started")
        wait_for(lambda: len(work) == 3)
        work[2].finish()
        call.until(*expected, *ONE_REQUEST)
        assert call.finish() == [*expected, *ONE_REQUEST]


@pytest.mark.parametrize("earlier", [False, True], ids=["alone", "after another"])
def test_a_close_during_the_acceptance_leaves_no_state_behind(
    endpoint, work, while_accepting, earlier
):
    closed = threading.Event()
    with endpoint.connect() as socket:
        call = Call(endpoint, socket)

        async def close():
            call.executor.begin_closing()
            closed.set()

        while_accepting["delegation-2"] = close
        if earlier:
            delegate(endpoint, "delegation-1")
            call.until("started")
            wait_for(lambda: work)
        delegate(endpoint, "delegation-2")
        wait_for(closed.is_set)
        if earlier:
            work[0].finish()
            call.until(*ONE_REQUEST)
        assert call.finish() == (ONE_REQUEST if earlier else [])


@pytest.mark.parametrize(
    "fields", [{"state": "paused"}, {"state": None}, {}, {"state": "ended", "text": "words"}]
)
def test_the_endpoint_sends_only_the_two_states(fields):
    with pytest.raises(PermissionError, match="invalid_server_control"):
        server_control({"type": "request.status"} | fields)
    assert server_control({"type": "request.status", "state": "ended"})["state"] == "ended"
