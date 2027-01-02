"""Voice work items see the whole spoken conversation (feature 007, US2: FR-003, FR-024, A4)."""

import asyncio
import json

import pytest

from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("answers_are_spoken")]


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def voice(live_case, text_execution_case, **options):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy, SpeechSegments

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    original, segment = await opened()
    slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
    policy = ConversationPolicy(slot=slot, snapshot=service.configuration.pin(), admission=service)
    controller = ConversationExecutor(
        policy=policy,
        text_adapter=adapter,
        utc_now=clock.utc_now,
        speech_segments=SpeechSegments(current=segment),
        **options,
    )
    return controller, segment, socket


async def say(controller, speaker, text, start_ms, end_ms):
    await controller.accept_transcript(
        {
            "type": "session.input_transcript.delta"
            if speaker == "caller"
            else "session.output_transcript.delta",
            "delta": text,
            "start_ms": start_ms,
            "end_ms": end_ms,
        },
        generation=controller.policy.slot.generation,
        input_audio_accepted=False,
    )


async def delegate(controller, segment, socket, offset_ms, task):
    await socket.events.put(
        json.dumps(
            {
                "type": "session.delegation.created",
                "delegation": {
                    "id": f"delegation-{int(offset_ms)}",
                    "type": "delegation",
                    "target": "client",
                },
                "offset_ms": offset_ms,
            }
        )
    )
    event = await segment.next_event()
    return await controller.submit_delegation(segment, event, task_text=task)


def model_inputs(requests):
    return [request for request in requests if request.get("stream")]


def caller_deliveries(controller):
    return [e.delivery for e in controller.history.entries if e.kind == "caller_speech"]


def caller_lines(requests):
    sent = model_inputs(requests)[-1]["input"]
    return [i["content"] for i in sent if str(i.get("content")).startswith("[Caller, spoken]")]


async def test_transcripts_are_recorded_per_turn_and_a_fact_said_earlier_reaches_the_agent(
    live_case, text_execution_case
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller, segment, socket = await voice(live_case, text_execution_case)
    # A4: the caller's name is said to the voice assistant only, without any delegation.
    await say(controller, "caller", "My name ", 0, 100)
    await say(controller, "caller", "is Ada.", 100, 200)
    await say(controller, "assistant", "Nice to ", 300, 400)
    await say(controller, "assistant", "meet you.", 400, 500)
    await say(controller, "caller", "What is my balance?", 600, 710)
    await delegate(controller, segment, socket, 710, "What is my balance?")
    await controller.process_next(emit=emit)
    sent = model_inputs(requests)[-1]["input"]
    assert sent[:3] == [
        {"role": "user", "content": "[Caller, spoken] My name is Ada."},
        {"role": "assistant", "content": "[Voice assistant, spoken] Nice to meet you."},
        {"role": "user", "content": "[Caller, spoken] What is my balance?"},
    ]
    kinds = [(entry.kind, entry.at_ms) for entry in controller.history.entries]
    assert kinds == [
        ("caller_speech", 0.0),
        ("assistant_speech", 300.0),
        ("caller_speech", 600.0),
        ("delegation_result", 710.0),
    ]
    await segment.close()
    await adapter.close()


async def test_the_agent_gets_the_callers_reply_with_its_own_question_and_the_whole_history(
    live_case, text_execution_case
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["reply"] = "Which invoice do you mean?"
    controller, segment, socket = await voice(live_case, text_execution_case)
    await say(controller, "caller", "I have a problem with an invoice.", 0, 100)
    await delegate(controller, segment, socket, 100, "I have a problem with an invoice.")
    await controller.process_next(emit=emit)
    await say(controller, "assistant", "Which one is it?", 200, 300)
    await say(controller, "caller", "The second one.", 400, 510)
    await delegate(controller, segment, socket, 510, "The second one.")
    await controller.process_next(emit=emit)
    # One model call per request: nothing judges the caller's words before the agent does.
    assert [request["stream"] for request in requests] == [True, True]
    assert requests[-1]["input"] == [
        {"role": "user", "content": "[Caller, spoken] I have a problem with an invoice."},
        {
            "role": "assistant",
            "content": "[Result given to the voice assistant] I'm your digital assistant \u2013 "
            "Which invoice do you mean?",
        },
        {"role": "assistant", "content": "[Voice assistant, spoken] Which one is it?"},
        {"role": "user", "content": "[Caller, spoken] The second one."},
    ]
    await segment.close()
    await adapter.close()


async def test_the_transcription_wait_ends_early_when_the_transcript_catches_up(
    live_case, text_execution_case
):
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    telemetry = Telemetry("caller-runtime", "local")
    controller, segment, socket = await voice(
        live_case, text_execution_case, transcription_wait_seconds=2.0, telemetry=telemetry
    )
    await say(controller, "caller", "Check my ", 0, 400)
    await delegate(controller, segment, socket, 2000, "Check my order")
    loop = asyncio.get_running_loop()
    started = loop.time()
    work = asyncio.create_task(controller.process_next(emit=emit))
    await asyncio.sleep(0.05)
    assert not requests
    await say(controller, "caller", "order.", 400, 600)
    await asyncio.wait_for(work, 5)
    assert loop.time() - started < 1.0
    sent = model_inputs(requests)[-1]["input"]
    assert {"role": "user", "content": "[Caller, spoken] Check my order."} in sent
    entry = controller.history.entries[0]
    assert entry.kind == "caller_speech" and entry.delivery == "transcribed"
    waits = [
        float(event["value"])
        for event in telemetry.events
        if event.get("measurement") == "transcription_wait_seconds"
    ]
    assert len(waits) == 1 and waits[0] < 1.0
    telemetry.close()
    await segment.close()
    await adapter.close()


async def test_after_the_wait_the_work_starts_and_the_pending_speech_is_partial(
    live_case, text_execution_case, monkeypatch
):
    from caller_runtime.services import conversation

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    flagged = []
    original = conversation.ConversationExecutor._await_transcript

    async def observed(self, item):
        await original(self, item)
        flagged.append(item.untranscribed)

    monkeypatch.setattr(conversation.ConversationExecutor, "_await_transcript", observed)
    controller, segment, socket = await voice(
        live_case, text_execution_case, transcription_wait_seconds=0.2
    )
    await say(controller, "caller", "I want to change my", 0, 300)
    await delegate(controller, segment, socket, 2300, "I want to change my address")
    loop = asyncio.get_running_loop()
    started = loop.time()
    await controller.process_next(emit=emit)
    assert loop.time() - started >= 0.2
    assert flagged == [True]
    entry = controller.history.entries[0]
    assert entry.kind == "caller_speech" and entry.delivery == "partial"
    sent = model_inputs(requests)[-1]["input"]
    assert {
        "role": "user",
        "content": "[Caller, spoken] I want to change my [rest not transcribed]",
    } in sent
    await segment.close()
    await adapter.close()


FIRST = ("caller", "I moved.", 0, 100)
SURE = ("assistant", "Sure.", 200, 300)
PLEASE = ("caller", "Please", 400, 450)
CUT_OFF = ("caller", "Please change my", 400, 500)
GO_ON = ("assistant", "Go on.", 600, 700)
LATE = ("caller", "address.", 500, 550)
OKAY = ("assistant", "Okay.", 2120, 2180)
THANKS = ("caller", "Thanks.", 2200, 2310)


@pytest.mark.parametrize(
    ("spoken", "during_wait", "deliveries"),
    [
        # Several entries: only the last one is marked, still open or already recorded.
        ([FIRST, SURE, CUT_OFF], [], ["transcribed", "partial"]),
        ([FIRST, SURE, CUT_OFF, GO_ON], [], ["transcribed", "partial"]),
        ([FIRST, SURE, CUT_OFF], [GO_ON], ["transcribed", "partial"]),
        # The transcript catches up within the wait: nothing is marked.
        ([CUT_OFF, GO_ON], [("caller", "address.", 2400, 2510)], ["transcribed", "transcribed"]),
        # Only earlier words that never became a request: they count to this one.
        ([FIRST, SURE], [], ["partial"]),
        # The earliest words arrive last. Of two entries with the same start, the last recorded
        # one is the last.
        (
            [PLEASE, SURE, CUT_OFF, GO_ON, FIRST],
            [],
            ["transcribed", "transcribed", "partial"],
        ),
    ],
    ids=[
        "last open",
        "last recorded",
        "recorded in the wait",
        "caught up",
        "earlier words",
        "earliest words arrive last",
    ],
)
async def test_only_the_last_words_of_a_cut_off_request_are_partial(
    live_case, text_execution_case, spoken, during_wait, deliveries
):
    # Feature 556, FR-001 to FR-003: the request ends at 2500 ms.
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller, segment, socket = await voice(
        live_case, text_execution_case, transcription_wait_seconds=0.2
    )
    waits = asyncio.Event()
    heard = controller._caller_heard.wait

    async def waiting():
        waits.set()
        return await heard()

    controller._caller_heard.wait = waiting
    for words in spoken:
        await say(controller, *words)
    await delegate(controller, segment, socket, 2500, "Please change my address.")
    work = asyncio.create_task(controller.process_next(emit=emit))
    await asyncio.wait_for(waits.wait(), 5)
    for words in during_wait:
        await say(controller, *words)
    await work
    assert caller_deliveries(controller) == deliveries
    marked = [line.endswith(" [rest not transcribed]") for line in caller_lines(requests)]
    assert marked == [delivery == "partial" for delivery in deliveries]
    await segment.close()
    await adapter.close()


@pytest.mark.parametrize(
    ("handled", "spoken", "offset_ms", "missing", "gap"),
    [
        ([], [FIRST, SURE], 1600, False, 1.5),
        ([], [FIRST], 1601, True, 1.501),
        ([], [FIRST], 2100, True, 2.0),
        ([], [FIRST], 60, False, 0.0),
        # The log takes at most 600 seconds.
        ([], [FIRST], 700_100, True, 600.0),
        # Without a word of its own, the request waits after a short silence too.
        ([FIRST, SURE], [], 500, True, None),
    ],
    ids=[
        "at the limit",
        "just above the limit",
        "two seconds",
        "last word after the handover",
        "very long",
        "no words",
    ],
)
async def test_one_limit_decides_the_wait_the_mark_and_the_log(
    live_case, text_execution_case, handled, spoken, offset_ms, missing, gap
):
    # Feature 715, FR-001 to FR-005.
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    telemetry = Telemetry("caller-runtime", "local")
    controller, segment, socket = await voice(
        live_case, text_execution_case, transcription_wait_seconds=0.05, telemetry=telemetry
    )
    if handled:
        for words in handled:
            await say(controller, *words)
        await delegate(controller, segment, socket, 100, "First request.")
        await controller.process_next(emit=emit)
    waits = []
    heard = controller._caller_heard.wait

    async def waiting():
        waits.append(True)
        return await heard()

    controller._caller_heard.wait = waiting
    for words in spoken:
        await say(controller, *words)
    await delegate(controller, segment, socket, offset_ms, "Second request.")
    await controller.process_next(emit=emit)
    event = [e for e in telemetry.events if e["event"] == "test.delegation"][-1]
    assert bool(waits) is missing
    assert event["untranscribed"] == str(missing).lower()
    logged = event.get("transcript_gap_seconds")
    assert (None if logged is None else float(logged)) == gap
    # Only words of the request itself get the mark.
    marked = missing and bool(spoken)
    assert caller_deliveries(controller) == ["partial" if marked else "transcribed"]
    telemetry.close()
    await segment.close()
    await adapter.close()


async def test_condensing_releases_its_words_and_the_others_can_still_be_partial(
    live_case, text_execution_case, monkeypatch
):
    # Feature 556: the caller goes on before the first request's model step condenses the history.
    from caller_runtime.services import condensing

    monkeypatch.setattr(condensing, "CONDENSE_ABOVE", 2048)
    monkeypatch.setattr(condensing, "CONDENSE_BELOW", 1536)
    monkeypatch.setattr(condensing, "SUMMARY_BYTES", 64)
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller, segment, socket = await voice(
        live_case, text_execution_case, transcription_wait_seconds=0.2
    )
    long, okay = ("caller", "x" * 3000, 310, 350), ("assistant", "Okay.", 360, 390)
    for words in [FIRST, SURE, long, okay, CUT_OFF, GO_ON]:
        await say(controller, *words)
    await delegate(controller, segment, socket, 100, "First request.")
    await controller.process_next(emit=emit)
    assert len(controls["condense_requests"]) == 1
    assert [entry.content for entry in controller._request_speech] == ["Please change my"]
    await delegate(controller, segment, socket, 2500, "Second request.")
    await controller.process_next(emit=emit)
    assert caller_lines(requests) == ["[Caller, spoken] Please change my [rest not transcribed]"]
    await segment.close()
    await adapter.close()


HELLO = ("caller", "Hello?", 300, 400)
MOMENT = ("assistant", "One moment.", 410, 450)
CHANGE = ("caller", "Please change my", 500, 600)
GOING_ON = ("assistant", "Sure.", 610, 650)


async def speak_while_condensing(controller, segment, socket, emit, adapter, spoken):
    """Handle a request whose model step condenses the history, and speak during that call."""
    called, answer = asyncio.Event(), asyncio.Event()
    condense = adapter.condense

    async def held(*args, **kwargs):
        called.set()
        await answer.wait()
        return await condense(*args, **kwargs)

    adapter.condense = held
    await say(controller, "caller", "x" * 3000, 0, 100)
    await say(controller, "assistant", "Okay.", 110, 150)
    await delegate(controller, segment, socket, 100, "First request.")
    work = asyncio.create_task(controller.process_next(emit=emit))
    await asyncio.wait_for(called.wait(), 5)
    for words in spoken:
        await say(controller, *words)
    answer.set()
    await work


@pytest.fixture
def condense_early(monkeypatch):
    from caller_runtime.services import condensing

    monkeypatch.setattr(condensing, "CONDENSE_ABOVE", 2048)
    monkeypatch.setattr(condensing, "CONDENSE_BELOW", 1536)
    monkeypatch.setattr(condensing, "SUMMARY_BYTES", 64)


async def test_words_spoken_while_the_history_is_condensed_reach_the_agent(
    live_case, text_execution_case, condense_early
):
    # Feature 564, FR-001: the words are recorded while the model writes the account.
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller, segment, socket = await voice(live_case, text_execution_case)
    await speak_while_condensing(
        controller, segment, socket, emit, adapter, [HELLO, MOMENT, CHANGE, GOING_ON]
    )
    assert len(controls["condense_requests"]) == 1
    sent = [str(item.get("content")) for item in model_inputs(requests)[-1]["input"]]
    spoken = [line for line in sent if line.split("]")[0].endswith(", spoken")]
    # The last words are still being spoken, so they aren't recorded yet.
    assert spoken == [
        "[Voice assistant, spoken] Okay.",
        "[Caller, spoken] Hello?",
        "[Voice assistant, spoken] One moment.",
        "[Caller, spoken] Please change my",
    ]
    await segment.close()
    await adapter.close()


async def test_words_spoken_while_the_history_is_condensed_can_still_be_partial(
    live_case, text_execution_case, condense_early
):
    # Feature 564, FR-003: the next request ends at 2600 ms, and the transcript stops at 600 ms.
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller, segment, socket = await voice(
        live_case, text_execution_case, transcription_wait_seconds=0.2
    )
    await speak_while_condensing(
        controller, segment, socket, emit, adapter, [HELLO, MOMENT, CHANGE, GOING_ON]
    )
    await delegate(controller, segment, socket, 2600, "Second request.")
    await controller.process_next(emit=emit)
    assert caller_lines(requests) == [
        "[Caller, spoken] Hello?",
        "[Caller, spoken] Please change my [rest not transcribed]",
    ]
    await segment.close()
    await adapter.close()


@pytest.mark.parametrize(
    ("before_first", "after_first", "deliveries"),
    [
        # The second request has no words: the first one keeps its words as they are.
        ([FIRST, SURE], [], ["transcribed"]),
        # Its words were recorded before the first request was handled.
        ([FIRST, SURE, CUT_OFF, GO_ON], [], ["transcribed", "partial"]),
        # The missing words arrive after the wait: an entry of their own, and the mark stays.
        ([CUT_OFF, GO_ON], [LATE, OKAY, THANKS], ["partial", "transcribed", "transcribed"]),
    ],
    ids=["no words", "words before the first is handled", "late words"],
)
async def test_a_handled_request_keeps_its_words_as_they_are(
    live_case, text_execution_case, before_first, after_first, deliveries
):
    # Feature 556, FR-002 and FR-004.
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller, segment, socket = await voice(
        live_case, text_execution_case, transcription_wait_seconds=0.2
    )
    for words in before_first:
        await say(controller, *words)
    first, second = (100, 2500) if before_first[0] is FIRST else (2100, 2310)
    await delegate(controller, segment, socket, first, "First request.")
    await controller.process_next(emit=emit)
    for words in after_first:
        await say(controller, *words)
    await delegate(controller, segment, socket, second, "Second request.")
    await controller.process_next(emit=emit)
    assert caller_deliveries(controller) == deliveries
    await segment.close()
    await adapter.close()


async def test_the_voice_greeting_is_a_delegation_result_followed_by_its_speech(
    live_case, text_execution_case
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller, segment, socket = await voice(live_case, text_execution_case)
    controller.record_greeting("Hello and welcome. How can I help?")
    await say(controller, "assistant", "Hello and welcome. ", 50, 150)
    await say(controller, "assistant", "How can I help?", 150, 250)
    await say(controller, "caller", "Billing, please.", 400, 510)
    await delegate(controller, segment, socket, 510, "Billing, please.")
    await controller.process_next(emit=emit)
    sent = model_inputs(requests)[-1]["input"]
    assert sent[:3] == [
        {
            "role": "assistant",
            "content": "[Result given to the voice assistant] Hello and welcome. How can I help?",
        },
        {
            "role": "assistant",
            "content": "[Voice assistant, spoken] Hello and welcome. How can I help?",
        },
        {"role": "user", "content": "[Caller, spoken] Billing, please."},
    ]
    assert controller.history.entries[0].agent_id == "welcome"
    await segment.close()
    await adapter.close()


@pytest.mark.parametrize("untranscribed", [False, True])
async def test_each_voice_delegation_reports_its_roles_handover_and_transcription(
    live_case, text_execution_case, untranscribed
):
    # Feature 007, FR-019 and R9: one content-free `test.delegation` when its work item ends.
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    telemetry = Telemetry("caller-runtime", "local")
    controller, segment, socket = await voice(
        live_case, text_execution_case, telemetry=telemetry, transcription_wait_seconds=0.1
    )
    # Routing hands over to beta's entry, which answers.
    controls["initial_flow"] = True
    await say(controller, "caller", "Synthetic private billing request", 0, 100)
    await delegate(controller, segment, socket, 2100 if untranscribed else 100, "Billing.")
    await controller.process_next(emit=emit)
    # beta's entry answers the next one itself.
    await say(controller, "caller", "Synthetic private follow-up", 3000, 3100)
    await delegate(controller, segment, socket, 3100, "Follow-up.")
    await controller.process_next(emit=emit)
    try:
        events = [e for e in telemetry.events if e["event"] == "test.delegation"]
        assert [
            (
                e["outcome"],
                e["reason_code"],
                e["first_role"],
                e["handled_role"],
                e["handed_on"],
                e["untranscribed"],
            )
            for e in events
        ] == [
            ("success", "ready", "routing", "ordinary", "true", str(untranscribed).lower()),
            ("success", "ready", "ordinary", "ordinary", "false", "false"),
        ]
        assert all(e["kind"] == "voice" for e in events)
        assert len({e["correlation_id"] for e in events}) == 1
        assert "Synthetic private" not in json.dumps(telemetry.events)
        waits = [
            e for e in telemetry.events if e.get("measurement") == "transcription_wait_seconds"
        ]
        assert len(waits) == 2
    finally:
        telemetry.close()
        await segment.close()
        await adapter.close()


@pytest.mark.parametrize("model", ["gpt-live-1", "gpt-live-1.1"])
async def test_an_update_has_the_words_for_the_model(live_case, text_execution_case, model):
    from caller_runtime.services.delegation_update import FITS, UPDATE_HEADER

    adapter = text_execution_case[-1]
    controller, segment, socket = await voice(
        live_case, text_execution_case, delegation_updates=True, live_model=model
    )
    await controller.send_delegation_update()
    update = "".join(
        event["content"] for event in socket.sent if event["type"] == "session.instructions.append"
    )
    assert update.startswith(UPDATE_HEADER)
    assert (FITS in update) is (model == "gpt-live-1")
    assert ("Delegate to the backend when" in update) is (model == "gpt-live-1.1")
    assert ("<|SpawnThinking|>" in update) is (model == "gpt-live-1")
    await segment.close()
    await adapter.close()
