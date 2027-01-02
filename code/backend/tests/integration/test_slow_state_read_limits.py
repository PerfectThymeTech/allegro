"""What a running call survives, what still ends it, and what the log says (issue 709).

`test_slow_state_read.py` holds the proof that one bad check itself doesn't end the call.
"""

import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from caller_runtime.adapters.admission_repository import AUTHORITY_ID
from caller_runtime.adapters.workload_identity import IdentityUnavailable
from tests.contract import test_caller_voice_endpoint as caller_voice
from tests.contract import test_text_endpoint as text_contract
from tests.contract.test_voice_endpoint import authority_slots, provider_event, refusal, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_slot_release_failures import slot_events
from tests.integration.test_slow_state_read import PRIVATE, SOUND, disturbed, piece, voice_call
from tests.integration.test_slow_state_read import patient_clients as patient_clients
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

text_endpoint = text_contract.endpoint


def in_runtime(endpoint, operation):
    async def run():
        return operation()

    return endpoint.client.portal.call(run)


def refuse(endpoint, kind):
    """Let another replica release or fence the slot of the only call."""
    (slot,) = authority_slots(endpoint)
    admission, clock = endpoint.runtime.admission, endpoint.clock

    def change():
        document = admission.repository._container.records[AUTHORITY_ID]
        now = clock.utc_now()
        document["utcHighWater"] = now.isoformat()
        fenced = admission._ending(slot, now).model_dump(mode="json", by_alias=True)
        document["slots"] = [] if kind == "released" else [fenced]
        # A write of the call that is under way right now conflicts, as in the real store.
        document["_etag"] = '"another-replica"'

    in_runtime(endpoint, change)


def successes(endpoint, monkeypatch):
    """When each successful check of the store began."""
    repository = endpoint.runtime.admission.repository
    read, began = repository.read, []

    async def timed(*, deadline):
        started = time.monotonic()
        check = deadline - asyncio.get_running_loop().time() <= 1.05
        current = await read(deadline=deadline)
        if check:
            began.append(started)
        return current

    monkeypatch.setattr(repository, "read", timed)
    return began


@pytest.mark.parametrize("fault", ["slow", "failed"])
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_call_without_a_successful_check_ends_after_five_seconds(
    endpoint, monkeypatch, kind, fault
):
    store = disturbed(endpoint, monkeypatch)
    began = successes(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        wait_for(lambda: began)
        store.always = fault
        errors, _ = refusal(socket)
        assert 4.9 <= time.monotonic() - began[-1] <= 6.5
    finally:
        socket.__exit__(None, None, None)
    assert [(error["code"], error["reason"]) for error in errors] == [
        ("upstream_unavailable", "authority_unavailable")
    ]
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    wait_for(lambda: slot_events(endpoint))
    assert [event["failure"] for event in slot_events(endpoint)] == ["state_store"]


@pytest.mark.parametrize(
    ("refused", "reason"),
    [
        ("released", "session_stale"),
        ("fenced", "session_terminal"),
        ("identity", "permit_invalid"),
    ],
)
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_confirmed_refusal_after_a_slow_check_ends_a_call_at_once(
    endpoint, monkeypatch, kind, refused, reason
):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        store.bad = ["slow"]
        wait_for(lambda: store.began is not None)
        if refused == "identity":

            async def another(*arguments, **options):
                return "another-workload"

            monkeypatch.setattr(endpoint.runtime._workload_identity, "require_runtime", another)
        else:
            refuse(endpoint, refused)
        errors, _ = refusal(socket)
        # The slow check used 0.9 seconds, and the next one begins 0.25 seconds later.
        assert time.monotonic() - store.began < 2
    finally:
        socket.__exit__(None, None, None)
    assert [error["reason"] for error in errors] == [reason]


def test_the_end_of_the_time_ends_a_call_while_the_store_gives_no_answer(endpoint, monkeypatch):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, "voice")
    try:
        store.always = "slow"
        wait_for(lambda: store.began is not None)
        # The next bad check begins with a state that is still confirmed.
        (slot,) = authority_slots(endpoint)
        admission = endpoint.runtime.admission

        def over():
            # Without the minutes in between: the state stays as old as it is.
            current, _, writes = admission._confirmed
            clock = endpoint.clock
            clock.advance((slot.idle_expires_at - clock.utc_now()).total_seconds() + 0.1)
            admission._confirmed = (current, admission._monotonic(), writes)

        in_runtime(endpoint, over)
        moved = time.monotonic()
        errors, code = refusal(socket)
        # No longer than the check that waits for the store right now.
        assert time.monotonic() - moved < 1.5
    finally:
        socket.__exit__(None, None, None)
    assert (code, [error["reason"] for error in errors]) == (4401, ["session_expired"])


def test_the_sound_goes_on_while_the_store_gives_no_answer(endpoint, monkeypatch):
    store = disturbed(endpoint, monkeypatch)
    began = successes(endpoint, monkeypatch)
    socket, ready = voice_call(endpoint, "voice")
    try:
        wait_for(lambda: began)
        store.always = "slow"
        waits, first = [], time.monotonic()
        while time.monotonic() - first < 3:
            sent = time.monotonic()
            provider_event(endpoint, SOUND)
            piece(socket)
            waits.append(time.monotonic() - sent)
            number = len(waits)
            caller_voice.send(
                socket, ready, number, "audio.played", audioSequence=number, generation=1
            )
            time.sleep(max(0, 0.1 - waits[-1]))
        store.always, known = None, len(began)
        assert max(waits) < 0.6
        # Only the pieces that asked the store themselves waited for it.
        assert sum(wait > 0.2 for wait in waits) <= 5
        wait_for(lambda: len(began) > known + 1)
        provider_event(endpoint, SOUND)
        piece(socket)
    finally:
        socket.__exit__(None, None, None)


@pytest.mark.parametrize("fault", ["slow", "failed"])
def test_one_bad_check_leaves_the_whole_text(text_endpoint, monkeypatch, fault):
    reply = "Synthetic alpha then bravo then charlie at last."
    store, controls = disturbed(text_endpoint, monkeypatch), text_endpoint.controls

    def written(word):
        """The model writes its answer up to this word and is silent there."""
        pause = SimpleNamespace(
            after=word, reached=asyncio.Event(), go=asyncio.Event(), fails=False
        )
        controls["pause"] = pause
        return pause

    alpha = written("alpha")
    controls["reply"] = reply
    with ThreadPoolExecutor(1) as pool:
        turn = pool.submit(text_endpoint.post, 1)
        bravo = None
        try:
            wait_for(alpha.reached.is_set, timeout=10)
            # The last confirmed state is now too old to be used without a read.
            time.sleep(0.6)
            store.bad = [fault]
            bravo = written("bravo")
            in_runtime(text_endpoint, alpha.go.set)
            wait_for(lambda: bravo.reached.is_set() and not store.bad)
        finally:
            controls.pop("pause", None)
            for pause in (alpha, bravo):
                if pause is not None:
                    in_runtime(text_endpoint, pause.go.set)
        events = parse_sse(turn.result(timeout=10).text)
    assert events[-1][0] == "text.completed"
    assert "".join(data["text"] for _, data in events if "text" in data).endswith(reply)
    assert not authority_slots(text_endpoint)


@pytest.mark.parametrize("fault", ["silent", "no keys"])
def test_one_missing_answer_of_the_sign_in_service_leaves_the_call(endpoint, monkeypatch, fault):
    disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, "voice")
    try:
        identity = endpoint.runtime._workload_identity
        require, asked, confirmed = identity.require_runtime, [], []

        async def once(*arguments, **options):
            asked.append(True)
            if len(asked) == 1:
                if fault == "silent":
                    await asyncio.sleep(1.5)
                raise IdentityUnavailable("unverified_workload")
            principal = await require(*arguments, **options)
            confirmed.append(True)
            return principal

        monkeypatch.setattr(identity, "require_runtime", once)
        wait_for(lambda: len(confirmed) >= 2)
        provider_event(endpoint, SOUND)
        piece(socket)
    finally:
        socket.__exit__(None, None, None)


def check_lines(endpoint):
    events = endpoint.client.app.state.telemetry.events
    assert PRIVATE not in json.dumps(events)
    return [event for event in events if event["event"] == "test.check"]


def only_watch(endpoint, monkeypatch):
    """Output also checks about once per second. Here only the other check meets the store."""
    admission = endpoint.runtime.admission

    async def confirmed():
        return admission._confirmed[0]

    monkeypatch.setattr(admission, "_media_snapshot", confirmed)


def own_id(endpoint):
    """The ID of the only call, as its other entries have it."""
    (controller,) = endpoint.runtime._sessions.values()
    return controller.policy.correlation_id


def expect_line(endpoint, identifier, reason, cause, seconds):
    """Exactly one line, which says how the disturbance ended and how long it lasted."""
    wait_for(lambda: check_lines(endpoint))
    (line,) = check_lines(endpoint)
    assert (line["reason_code"], line["cause"], line["kind"]) == (reason, cause, "voice")
    assert line["outcome"] == ("success" if reason == "recovered" else "failure")
    assert line["correlation_id"] == identifier
    low, high = seconds
    assert low <= float(line["check_seconds"]) <= high


@pytest.mark.parametrize(
    ("bad", "cause", "seconds"),
    [
        (["slow"], "state_slow", (1.1, 2)),
        (["failed"], "state_refused", (0.2, 1)),
        (["slow", "failed"], "state_slow", (1.3, 2.5)),
        (["failed", "slow"], "state_refused", (1.3, 2.5)),
    ],
)
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_survived_disturbance_has_one_line(endpoint, monkeypatch, kind, bad, cause, seconds):
    store = disturbed(endpoint, monkeypatch)
    began = successes(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        identifier = own_id(endpoint)
        only_watch(endpoint, monkeypatch)
        store.bad = list(bad)
        expect_line(endpoint, identifier, "recovered", cause, seconds)
        # The next checks succeed and write nothing.
        known = len(began)
        wait_for(lambda: len(began) >= known + 2)
        assert len(check_lines(endpoint)) == 1
    finally:
        socket.__exit__(None, None, None)


@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_call_that_ends_because_of_the_disturbance_has_one_line(endpoint, monkeypatch, kind):
    store = disturbed(endpoint, monkeypatch)
    socket, ready = voice_call(endpoint, kind)
    try:
        identifier = own_id(endpoint)
        store.always = "failed"
        with pytest.raises(AssertionError, match="authority_unavailable"):
            for number in range(1, 100):
                # Sound that is running can notice first that the time of the last state is over.
                provider_event(endpoint, SOUND)
                piece(socket)
                caller_voice.send(
                    socket, ready, number, "audio.played", audioSequence=number, generation=1
                )
                time.sleep(0.1)
    finally:
        socket.__exit__(None, None, None)
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    expect_line(endpoint, identifier, "ended", "state_refused", (3.5, 6.5))


@pytest.mark.parametrize("end", ["stop", "hang up", "fence"])
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_call_that_ends_for_another_reason_has_one_line(endpoint, monkeypatch, kind, end):
    store = disturbed(endpoint, monkeypatch)
    socket, ready = voice_call(endpoint, kind)
    try:
        identifier = own_id(endpoint)
        only_watch(endpoint, monkeypatch)
        store.always = "failed"
        wait_for(lambda: store.began is not None)
        if end == "stop":
            caller_voice.send(socket, ready, 1, "stop")
        elif end == "fence":
            (slot,) = authority_slots(endpoint)
            in_runtime(endpoint, lambda: endpoint.runtime.admission.fence_local(slot.session_id))
        if end != "hang up":
            wait_for(lambda: check_lines(endpoint))
    finally:
        socket.__exit__(None, None, None)
    expect_line(endpoint, identifier, "ended", "state_refused", (0, 1.5))


def test_a_sign_in_service_without_an_answer_has_its_own_cause(endpoint, monkeypatch):
    disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, "voice")
    try:
        identity, identifier = endpoint.runtime._workload_identity, own_id(endpoint)
        require, asked = identity.require_runtime, []

        async def once(*arguments, **options):
            asked.append(True)
            if len(asked) == 1:
                await asyncio.sleep(1.5)
            return await require(*arguments, **options)

        monkeypatch.setattr(identity, "require_runtime", once)
        expect_line(endpoint, identifier, "recovered", "sign_in_unavailable", (1.1, 2))
    finally:
        socket.__exit__(None, None, None)


def test_a_healthy_call_has_no_line(endpoint, monkeypatch):
    disturbed(endpoint, monkeypatch)
    began = successes(endpoint, monkeypatch)
    socket, ready = voice_call(endpoint, "voice")
    try:
        wait_for(lambda: len(began) >= 3)
        caller_voice.send(socket, ready, 1, "stop")
        assert caller_voice.until(socket, "ended")["code"] == "stopped"
    finally:
        socket.__exit__(None, None, None)
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    assert not check_lines(endpoint)
