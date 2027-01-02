"""What still ends a running call at once, and what the log says about its checks (issue 709).

`test_slow_state_read.py` holds the proof that a bad check itself doesn't end the call.
"""

import asyncio
import json
import time

import pytest

from tests.contract.test_voice_endpoint import authority_slots, refusal, release_model, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_answer_delivery import (
    REQUEST,
    given_text,
    long_reply,
)
from tests.integration.test_answer_delivery import quick_delivery as quick_delivery
from tests.integration.test_answer_delivery import results as results
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_slow_state_read import (
    PRIVATE,
    disturbed,
    outdated,
    text_call,
    voice_call,
)
from tests.integration.test_slow_state_read import patient_clients as patient_clients
from tests.integration.test_slow_state_read import text_endpoint as text_endpoint
from tests.integration.test_voice_session_end import caller_says, speak, start
from tests.integration.test_voice_wait_feedback import asked, commentary, hang_up
from tests.unit.test_admission import AUTHORITY
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case


def in_runtime(endpoint, operation):
    async def run():
        return operation()

    return endpoint.client.portal.call(run)


def refuse(endpoint, kind):
    """Let another replica release or fence the slot of the only call."""
    (slot,) = authority_slots(endpoint)
    admission, clock = endpoint.runtime.admission, endpoint.clock

    def change():
        # Each write of the call puts a new document in its place, so fetch it only now.
        document = admission.repository._container.records[AUTHORITY]
        now = clock.utc_now()
        document["utcHighWater"] = now.isoformat()
        fenced = admission._ending(slot, now).model_dump(mode="json", by_alias=True)
        document["slots"] = [] if kind == "released" else [fenced]
        # A write of the call that is under way right now conflicts, as in the real store.
        document["_etag"] = '"another-replica"'

    in_runtime(endpoint, change)


@pytest.mark.parametrize("refusal_kind", ["released", "identity"])
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_confirmed_refusal_after_a_slow_check_ends_a_call_at_once(
    endpoint, monkeypatch, kind, refusal_kind
):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        store.bad = ["slow"]
        wait_for(lambda: store.began is not None)
        if refusal_kind == "released":
            refuse(endpoint, "released")
        else:
            identity = endpoint.runtime._workload_identity

            async def another(*arguments, **options):
                return "another-workload"

            monkeypatch.setattr(identity, "require_runtime", another)
        errors, _ = refusal(socket)
        # The slow check used 0.9 seconds, and the next one begins 0.25 seconds later.
        assert time.monotonic() - store.began < 2
    finally:
        socket.__exit__(None, None, None)
    reason = "session_stale" if refusal_kind == "released" else "permit_invalid"
    assert [error["reason"] for error in errors] == [reason]


@pytest.mark.parametrize("kind", ["released", "fenced"])
def test_a_confirmed_refusal_ends_a_text_call_while_the_model_is_silent(
    text_endpoint, monkeypatch, kind
):
    store = disturbed(text_endpoint, monkeypatch)
    with text_call(text_endpoint) as writing:
        store.always = "failed"
        outdated()
        writing.until("bravo")
        wait_for(lambda: store.reads >= 2)
        refuse(text_endpoint, kind)
        store.always, answered = None, time.monotonic()
        events = writing.events()
        assert time.monotonic() - answered < 1
    assert events[-1][0] == "error"
    assert events[-1][1]["reason"] == (
        "session_stale" if kind == "released" else "session_terminal"
    )


@pytest.mark.parametrize("fault", [None, "failed"])
def test_a_failure_of_the_model_has_the_same_error_during_a_disturbance(
    text_endpoint, monkeypatch, fault
):
    store = disturbed(text_endpoint, monkeypatch)
    with text_call(text_endpoint) as writing:
        store.always = fault
        outdated()
        writing.until("bravo", fails=True)
        writing.reached()
        if fault:
            wait_for(lambda: store.reads >= 2)
        writing.go()
        name, data = writing.events()[-1]
    assert (name, data["code"], data["reason"]) == (
        "error",
        "upstream_unavailable",
        "runtime_unavailable",
    )


def test_the_end_of_the_time_ends_a_call_while_the_store_is_silent(endpoint, monkeypatch):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, "voice")
    try:
        store.always = "slow"
        wait_for(lambda: store.began is not None)
        (slot,) = authority_slots(endpoint)

        def over():
            clock = endpoint.clock
            clock.advance((slot.idle_expires_at - clock.utc_now()).total_seconds() + 0.1)

        in_runtime(endpoint, over)
        moved = time.monotonic()
        errors, code = refusal(socket)
        # No longer than the check that waits for the store right now.
        assert time.monotonic() - moved < 1.5
    finally:
        socket.__exit__(None, None, None)
    assert (code, [error["reason"] for error in errors]) == (4401, ["session_expired"])


def test_an_interruption_during_a_disturbance_drops_the_later_parts(endpoint, monkeypatch, results):
    store = disturbed(endpoint, monkeypatch)
    reply = long_reply(20)
    endpoint.controls.update(stream_block=True, reply=reply)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        wait_for(lambda: any(body.get("stream") for body in endpoint.requests))
        store.always = "failed"
        wait_for(lambda: store.began is not None)
        release_model(endpoint)
        wait_for(lambda: commentary(provider, REQUEST))
        speak(endpoint, "This sentence")
        caller_says(endpoint, " about my invoice", end_ms=1000)
        wait_for(lambda: len(results()) == 2, timeout=15)
        # Without the caller's words, the next part would follow after 2 s.
        time.sleep(2.2)
        assert time.monotonic() - store.began < 4.5
        store.always = None
        sent = given_text(provider)
        assert reply.startswith(sent) and len(sent) < len(reply)
        assert results()[1] == f"[Not delivered] {reply[len(sent) :]}"
        assert hang_up(browser)["code"] == "stopped"


def check_lines(endpoint):
    events = endpoint.client.app.state.telemetry.events
    assert PRIVATE not in json.dumps(events)
    return [event for event in events if event["event"] == "test.check"]


def own_ids(endpoint):
    """The IDs of the calls, as their other entries have them."""
    return {
        session_id: controller.policy.correlation_id
        for session_id, controller in endpoint.runtime._sessions.items()
    }


def expect_line(endpoint, identifier, reason, cause, seconds):
    """Exactly one line, which says how the disturbance ended and how long it lasted."""
    wait_for(lambda: check_lines(endpoint))
    (line,) = check_lines(endpoint)
    failed = reason == "unavailable"
    assert (line["reason_code"], line["cause"]) == (reason, cause)
    assert (line["outcome"], line["severity"]) == (
        ("failure", "ERROR") if failed else ("success", "INFO")
    )
    assert line["correlation_id"] == identifier
    low, high = seconds
    assert low <= float(line["check_seconds"]) <= high
    return line


def disturb_checks(admission, monkeypatch, store, bad):
    """Let the next once-per-second checks and their repeats go wrong, not the other reads."""
    check, left = admission._check, list(bad)

    async def checked(*arguments, **options):
        if left:
            store.bad.insert(0, left.pop(0))
        return await check(*arguments, **options)

    monkeypatch.setattr(admission, "_check", checked)


@pytest.mark.parametrize(
    ("bad", "cause", "seconds"),
    [
        (["slow"], "state_slow", (0.9, 2)),
        (["failed"], "state_refused", (0.2, 1)),
        (["slow", "failed"], "state_refused", (1.3, 2.5)),
        (["failed", "slow"], "state_slow", (1.3, 2.5)),
    ],
)
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_survived_disturbance_has_one_line(endpoint, monkeypatch, kind, bad, cause, seconds):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        (identifier,) = own_ids(endpoint).values()
        disturb_checks(endpoint.runtime.admission, monkeypatch, store, bad)
        line = expect_line(endpoint, identifier, "recovered", cause, seconds)
        assert line["kind"] == "voice"
        # The next checks succeed within their limit and write nothing.
        reads = store.reads
        wait_for(lambda: store.reads >= reads + 2)
        assert len(check_lines(endpoint)) == 1
    finally:
        socket.__exit__(None, None, None)


@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_call_that_ends_after_five_seconds_has_one_line(endpoint, monkeypatch, kind):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        (identifier,) = own_ids(endpoint).values()
        store.always = "failed"
        refusal(socket)
    finally:
        socket.__exit__(None, None, None)
    expect_line(endpoint, identifier, "unavailable", "state_refused", (4.9, 6))


def test_a_sign_in_service_without_an_answer_has_its_own_cause(endpoint, monkeypatch):
    disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, "voice")
    try:
        (identifier,) = own_ids(endpoint).values()
        identity = endpoint.runtime._workload_identity
        require, silent = identity.require_runtime, [True]

        async def once(*arguments, **options):
            if silent:
                silent.pop()
                await asyncio.sleep(1.5)
            return await require(*arguments, **options)

        monkeypatch.setattr(identity, "require_runtime", once)
        expect_line(endpoint, identifier, "recovered", "sign_in_unavailable", (0.9, 2))
    finally:
        socket.__exit__(None, None, None)


@pytest.mark.parametrize("first_step", [True, False])
def test_a_call_that_stops_during_a_disturbance_has_one_line(
    text_endpoint, monkeypatch, first_step
):
    store = disturbed(text_endpoint, monkeypatch)
    admission = text_endpoint.runtime.admission
    with text_call(text_endpoint) as writing:
        ((session_id, identifier),) = own_ids(text_endpoint).items()
        if not first_step:
            begin = admission._unanswered

            def stopped_at_once(*arguments):
                begin(*arguments)
                admission.fence_local(session_id)

            monkeypatch.setattr(admission, "_unanswered", stopped_at_once)
        store.always = "failed"
        outdated()
        writing.until("bravo")
        if first_step:
            wait_for(lambda: store.reads >= 2)
            in_runtime(text_endpoint, lambda: admission.fence_local(session_id))
        writing.events()
    line = expect_line(text_endpoint, identifier, "stopped", "state_refused", (0, 2))
    assert line["kind"] == "text"


@pytest.mark.parametrize(
    ("end", "reason", "seconds"),
    [
        ("recovered", "recovered", (0.2, 2)),
        ("released", "stopped", (0.2, 2)),
        ("silent", "unavailable", (4.9, 6)),
    ],
)
def test_a_disturbance_of_a_text_call_has_one_line(
    text_endpoint, monkeypatch, end, reason, seconds
):
    store = disturbed(text_endpoint, monkeypatch)
    with text_call(text_endpoint) as writing:
        (identifier,) = own_ids(text_endpoint).values()
        store.always = "failed"
        outdated()
        writing.until("bravo")
        wait_for(lambda: store.reads >= 2)
        if end == "released":
            refuse(text_endpoint, "released")
        if end != "silent":
            store.always = None
        if end == "recovered":
            wait_for(lambda: check_lines(text_endpoint))
            writing.go()
        last = writing.events()[-1][0]
    assert (last == "error") == (end != "recovered")
    line = expect_line(text_endpoint, identifier, reason, "state_refused", seconds)
    assert line["kind"] == "text"


def test_two_calls_that_share_a_failed_read_have_one_line_each(endpoint, monkeypatch):
    from opentelemetry import context, trace

    store = disturbed(endpoint, monkeypatch)
    admission = endpoint.runtime.admission
    sockets = [voice_call(endpoint, "voice", number)[0] for number in (1, 2)]
    try:
        identifiers = own_ids(endpoint)
        assert len(set(identifiers.values())) == 2
        traces = {session_id: place for place, session_id in enumerate(identifiers, start=1)}

        async def ask(session_id):
            parent = trace.SpanContext(
                trace_id=traces[session_id], span_id=7, is_remote=False, trace_flags=1
            )
            context.attach(trace.set_span_in_context(trace.NonRecordingSpan(parent)))
            reading = admission._join(session_id)
            await asyncio.wait({reading.task})
            return reading

        async def both():
            admission._kept = None
            store.bad = ["failed"]
            return await asyncio.gather(*(asyncio.create_task(ask(key)) for key in traces))

        first, second = endpoint.client.portal.call(both)
        assert first is second
        wait_for(lambda: len(check_lines(endpoint)) == 2)
        assert {line["correlation_id"]: line["trace_id"] for line in check_lines(endpoint)} == {
            identifiers[key]: format(place, "032x") for key, place in traces.items()
        }
    finally:
        for socket in sockets:
            socket.__exit__(None, None, None)


def test_a_healthy_call_has_no_line(endpoint, monkeypatch):
    store = disturbed(endpoint, monkeypatch)
    store.slow = 0.3
    socket, _ = voice_call(endpoint, "voice")
    try:
        # Within the limit of 0.9 seconds.
        store.bad = ["slow"] * 2
        wait_for(lambda: store.reads >= 4 and not store.bad)
    finally:
        socket.__exit__(None, None, None)
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    assert check_lines(endpoint) == []
