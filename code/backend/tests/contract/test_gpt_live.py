"""Foundry Live client-delegation events, not Realtime or Responses envelopes."""

import base64
import json

import pytest

from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_agent_composition import layered


@pytest.fixture
def protocol():
    from caller_runtime.adapters.gpt_live import GptLiveProtocol

    return GptLiveProtocol(instructions="Synthetic approved voice instructions", voice="marin")


def started(protocol):
    event = protocol.start_event()
    return {"type": "session.started", "session": {"id": "sess-fixture", **event["session"]}}


def test_start_is_exact_foundry_client_delegation_without_provider_reasoning(protocol):
    assert protocol.start_event() == {
        "type": "session.start",
        "session": {
            "model": "gpt-live-1",
            "instructions": "Synthetic approved voice instructions",
            "audio": {"output": {"voice": "marin"}},
            "delegation": {"type": "client"},
        },
    }
    protocol.accept(json.dumps(started(protocol)))
    assert protocol.provider_session_id == "sess-fixture"


@pytest.mark.parametrize(
    "corruption", ["model", "delegation", "voice", "instructions", "duplicate-start"]
)
def test_readiness_rejects_changed_provider_configuration(protocol, corruption):
    event = started(protocol)
    if corruption == "model":
        event["session"]["model"] = "legacy-realtime"
    elif corruption == "delegation":
        event["session"]["delegation"] = {"type": "responses"}
    elif corruption == "voice":
        event["session"]["audio"]["output"]["voice"] = "unapproved-voice"
    elif corruption == "instructions":
        event["session"]["instructions"] = "Synthetic changed instructions"
    else:
        protocol.accept(json.dumps(event))
    with pytest.raises(ValueError, match="invalid_live_event"):
        protocol.accept(json.dumps(event))


@pytest.mark.parametrize(
    ("deployment", "model"),
    [
        ("gpt-live-1", "gpt-live-1"),
        ("gpt-live-1.1", "gpt-live-1.1"),
        ("voice-next", "gpt-live-1.1"),
        ("gpt-live-1.2", "gpt-live-1.2"),
    ],
)
def test_a_start_names_the_deployment_and_has_the_words_for_its_model(
    runtime_revision_v2, deployment, model
):
    from caller_runtime.adapters.gpt_live import GptLiveProtocol
    from caller_runtime.composition import live_instructions
    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.modality_defaults import VOICE_INSTRUCTIONS

    document = layered(runtime_revision_v2(), voiceInstructions=VOICE_INSTRUCTIONS)
    snapshot = RevisionSnapshot.validate(document, etag='"live-fixture"')
    instructions = live_instructions(snapshot, live_model=model)
    choice = {"instructions": instructions, "voice": "marin"}
    if model != "gpt-live-1":
        choice |= {"deployment": deployment, "model": model}
    session = GptLiveProtocol(**choice).start_event()["session"]
    assert session == {
        "model": deployment,
        "instructions": instructions,
        "audio": {"output": {"voice": "marin"}},
        "delegation": {"type": "client"},
    }
    first = model == "gpt-live-1"
    assert ("Generate <|SpawnThinking|>" in session["instructions"]) is first
    assert ("Delegate to the backend" in session["instructions"]) is not first
    # Foundry may answer with the name of the deployment or of the model, but no other one.
    for answered, accepted in ((deployment, True), (model, True), ("gpt-live-3", False)):
        protocol = GptLiveProtocol(**choice)
        event = started(protocol)
        event["session"]["model"] = answered
        if accepted:
            protocol.accept(json.dumps(event))
            assert protocol.provider_session_id == "sess-fixture"
        else:
            with pytest.raises(ValueError, match="invalid_live_event"):
                protocol.accept(json.dumps(event))


def test_timed_pcm_and_transcript_fragments_keep_distinct_source_events(protocol):
    protocol.accept(json.dumps(started(protocol)))
    pcm = b"\x01\x00" * 480
    audio = protocol.accept(
        json.dumps(
            {
                "type": "session.output_audio.delta",
                "delta": base64.b64encode(pcm).decode(),
                "start_ms": 0,
                "end_ms": 20,
            }
        )
    )
    assert audio["pcm"] == pcm and audio["start_ms"] == 0 and audio["end_ms"] == 20
    fragment = protocol.accept(
        json.dumps(
            {
                "type": "session.input_transcript.delta",
                "delta": "Synthetic fragment",
                "start_ms": 600,
                "end_ms": 800,
            }
        )
    )
    assert fragment["delta"] == "Synthetic fragment"
    assert fragment["type"] == "session.input_transcript.delta" and "task" not in fragment


def test_client_delegation_is_metadata_only_and_append_keeps_exact_id(protocol):
    protocol.accept(json.dumps(started(protocol)))
    event = protocol.accept(
        json.dumps(
            {
                "type": "session.delegation.created",
                "offset_ms": 1000,
                "delegation": {"id": "item-fixture", "type": "delegation", "target": "client"},
            }
        )
    )
    assert event["delegation"]["id"] == "item-fixture" and "task" not in event
    appended = protocol.context_event("item-fixture", "Synthetic reviewed result")
    assert appended == {
        "type": "session.commentary.append",
        "delegation_id": "item-fixture",
        "content": "Synthetic reviewed result",
    }
    assert (
        protocol.context_event("item-fixture", "Quiet facts", quiet=True)["type"]
        == "session.thinking.append"
    )
    assert protocol.context_event("item-fixture", "\u00e9" * 250)["content"] == "\u00e9" * 250
    with pytest.raises(ValueError):
        protocol.context_event("item-fixture", "\u00e9" * 251)


def test_instructions_append_carries_no_delegation_and_at_most_500_bytes(protocol):
    with pytest.raises(ValueError):
        protocol.instructions_event("Delegation update.", event_id="update_1")
    protocol.accept(json.dumps(started(protocol)))
    assert protocol.instructions_event("Delegation update.", event_id="update_1") == {
        "type": "session.instructions.append",
        "delegation_id": None,
        "content": "Delegation update.",
        "event_id": "update_1",
    }
    assert len(protocol.instructions_event("\u00e9" * 250, event_id="update_2")["content"]) == 250
    for content, event_id in (("\u00e9" * 251, "update_3"), (" ", "update_4"), ("x", "bad id")):
        with pytest.raises(ValueError):
            protocol.instructions_event(content, event_id=event_id)
    acknowledged = protocol.accept(
        json.dumps({"type": "session.instructions.appended", "client_event_id": "update_1"})
    )
    assert acknowledged["client_event_id"] == "update_1"
    # The start event still sends no conversation input (`session.input` stays `[]`).
    assert "input" not in protocol.start_event()["session"]


@pytest.mark.parametrize(
    "event",
    [
        {"type": "response.event", "event": {"type": "response.completed"}},
        {"type": "response.create"},
        {
            "type": "session.delegation.created",
            "offset_ms": 0,
            "delegation": {"id": "item-fixture", "type": "delegation", "target": "responses"},
        },
    ],
)
def test_responses_and_legacy_events_never_become_client_work(protocol, event):
    protocol.accept(json.dumps(started(protocol)))
    with pytest.raises(ValueError, match="invalid_live_event"):
        protocol.accept(json.dumps(event))


def test_usage_snapshots_are_not_summed_and_close_uses_exact_session(protocol):
    protocol.accept(json.dumps(started(protocol)))
    for seconds in (12, 12, 10, 20):
        protocol.accept(
            json.dumps({"type": "session.usage.updated", "usage": {"seconds": seconds}})
        )
    assert protocol.voice_seconds == 20
    closed = protocol.accept(
        json.dumps(
            {"type": "session.closed", "reason": "close_requested", "usage": {"seconds": 21}}
        )
    )
    assert protocol.voice_seconds == 21 and closed["provider_session_id"] == "sess-fixture"
    assert closed["reason"] == "close_requested" and protocol.closed
    with pytest.raises(ValueError, match="invalid_live_event"):
        protocol.accept(json.dumps({"type": "session.usage.updated", "usage": {"seconds": 22}}))


def live_session(protocol, **changes):
    """The session object exactly as the int Foundry Live endpoint returned it (2026-11-10)."""
    session = {
        "id": "live_EihyXYtDy5OAyOLPfdFzq",
        "expires_at": 1794327781,
        "model": "gpt-live-1",
        "instructions": "Synthetic approved voice instructions",
        "audio": {"format": {"type": "audio/pcm", "rate": 24000}, "output": {"voice": "marin"}},
        "delegation": {"type": "client"},
        "status": "active",
        "input": [],
        "context_management": {"type": "compaction"},
    }
    session.update(changes)
    return session


def test_recorded_live_session_events_are_accepted(protocol):
    protocol.accept(
        json.dumps(
            {
                "event_id": "event_EihyX6W6og1rjHH2Q7awu",
                "type": "session.started",
                "session": live_session(protocol),
            }
        )
    )
    assert protocol.provider_session_id == "live_EihyXYtDy5OAyOLPfdFzq"
    pcm = b"\x01\x00" * 2400
    audio = protocol.accept(
        json.dumps({"type": "session.output_audio.delta", "delta": base64.b64encode(pcm).decode()})
    )
    assert audio["pcm"] == pcm
    fragment = protocol.accept(
        json.dumps(
            {
                "type": "session.input_transcript.delta",
                "start_ms": 1600,
                "end_ms": 1800,
                "delta": " have a",
                "event_id": "event_Eii7LIEao4tRD7hwIG3GX",
            }
        )
    )
    assert fragment["delta"] == " have a"
    protocol.accept(
        json.dumps(
            {
                "type": "session.delegation.created",
                "offset_ms": 4200,
                "delegation": {
                    "id": "item_Eii7OkDECS0gSEtamtmrF",
                    "type": "delegation",
                    "target": "client",
                },
                "event_id": "event_Eii7OE5YA2yI7ut6QokWs",
            }
        )
    )
    protocol.accept(
        json.dumps(
            {
                "type": "session.commentary.appended",
                "start_ms": 4400,
                "end_ms": 4600,
                "event_id": "event_Eii7ODHoHOuvEmhjFa1ut",
            }
        )
    )
    closed = protocol.accept(
        json.dumps(
            {
                "type": "session.closed",
                "usage": {"seconds": 12.4},
                "reason": "close_requested",
                "session": live_session(protocol),
                "event_id": "event_Eii81uJbXJ8PC7eXmkkOj",
            }
        )
    )
    assert closed["provider_session_id"] == "live_EihyXYtDy5OAyOLPfdFzq"
    assert protocol.voice_seconds == 12.4 and protocol.closed


@pytest.mark.parametrize(
    "changes",
    [
        {"audio": {"format": {"type": "audio/pcm", "rate": 16000}, "output": {"voice": "marin"}}},
        {"audio": {"format": {"type": "audio/pcm", "rate": 24000}, "output": {"voice": "other"}}},
        {"audio": {"output": {"voice": "marin"}, "input": {"voice": "marin"}}},
        {"status": "closed"},
        {"input": [{"type": "message"}]},
        {"context_management": "compaction"},
        {"tools": []},
    ],
)
def test_recorded_live_start_still_rejects_changed_configuration(protocol, changes):
    with pytest.raises(ValueError, match="invalid_live_event"):
        protocol.accept(
            json.dumps({"type": "session.started", "session": live_session(protocol, **changes)})
        )
    assert protocol.provider_session_id is None


@pytest.mark.parametrize(
    "event",
    [
        {"type": "session.output_audio.delta", "delta": "AQA=", "start_ms": 0},
        {"type": "session.input_transcript.delta", "delta": " I"},
        {
            "type": "session.closed",
            "usage": {"seconds": 1},
            "reason": "close_requested",
            "session": {"id": "live_another"},
        },
    ],
)
def test_live_events_keep_timeline_and_session_binding(protocol, event):
    protocol.accept(json.dumps({"type": "session.started", "session": live_session(protocol)}))
    with pytest.raises(ValueError, match="invalid_live_event"):
        protocol.accept(json.dumps(event))
    assert not protocol.closed


@pytest.mark.parametrize(
    "raw",
    [
        " " * (256 * 1024 + 1),
        '{"type":"session.closed","type":"session.started"}',
        '{"type":"session.usage.updated","usage":{"seconds":NaN}}',
        json.dumps(
            {"type": "session.output_audio.delta", "delta": "AQ==", "start_ms": 0, "end_ms": 20}
        ),
    ],
    ids=["oversized", "duplicate-key", "nonfinite", "odd-pcm"],
)
def test_invalid_oversized_or_odd_pcm_events_reject_without_raw_details(protocol, raw):
    protocol.accept(json.dumps(started(protocol)))
    with pytest.raises(ValueError, match="^invalid_live_event$"):
        protocol.accept(raw)


def serve_live(handler=None, *, process_request=None):
    import contextlib

    from websockets.asyncio.server import serve

    @contextlib.asynccontextmanager
    async def running():
        async def default(connection):
            await connection.send(json.dumps({"type": "session.started"}))
            async for _message in connection:
                pass

        async with serve(
            handler or default, "127.0.0.1", 0, process_request=process_request
        ) as server:
            yield server.sockets[0].getsockname()[1]

    return running()


def test_sdk_socket_connects_on_live_path_with_bearer_and_enforces_frame_limit():
    import asyncio

    from websockets.exceptions import ConnectionClosedError

    from caller_runtime.adapters.gpt_live import EVENT_LIMIT, sdk_socket

    seen = {}

    def inspect(connection, request):
        seen["path"] = request.path
        seen["authorization"] = request.headers.get("Authorization")

    async def handler(connection):
        await connection.send(json.dumps({"type": "session.started"}))
        await connection.send("x" * (EVENT_LIMIT + 1))
        await connection.wait_closed()

    async def scenario():
        async with serve_live(handler, process_request=inspect) as port:
            socket = await sdk_socket(
                f"http://127.0.0.1:{port}/openai/v1",
                token="synthetic-token",
                max_size=EVENT_LIMIT,
                compression=None,
                proxy=None,
            )
            assert json.loads(await socket.recv()) == {"type": "session.started"}
            with pytest.raises(ConnectionClosedError):
                await socket.recv()
            await socket.close()

    asyncio.run(scenario())
    assert seen == {
        "path": "/openai/v1/live/sessions",
        "authorization": "Bearer synthetic-token",
    }


def test_sdk_socket_refuses_cross_origin_redirects_so_the_token_stays_on_the_origin():
    import asyncio

    from websockets.datastructures import Headers
    from websockets.exceptions import SecurityError
    from websockets.http11 import Response

    from caller_runtime.adapters.gpt_live import sdk_socket

    async def scenario():
        async with serve_live() as target:

            def redirect(connection, request):
                location = f"ws://localhost:{target}/openai/v1/live/sessions"
                return Response(302, "Found", Headers([("Location", location)]), b"")

            async with serve_live(process_request=redirect) as origin:
                with pytest.raises(SecurityError):
                    await sdk_socket(
                        f"http://127.0.0.1:{origin}/openai/v1",
                        token="synthetic-token",
                        proxy=None,
                    )

    asyncio.run(scenario())


def test_the_connection_pings_every_ten_seconds_with_a_five_second_timeout():
    """A dead GPT-Live connection is noticed within 15 s (feature 008, R7.4)."""
    import inspect

    from caller_runtime.adapters import gpt_live

    source = inspect.getsource(gpt_live.GptLiveAdapter.start)
    assert "ping_interval=10," in source and "ping_timeout=5," in source


def test_close_waits_at_most_five_seconds_for_session_closed_then_reports_unconfirmed(
    live_case, monkeypatch
):
    import asyncio

    from caller_runtime.adapters import gpt_live

    service, repository, clock, socket, opened = live_case
    assert gpt_live.CLOSE_CONFIRM_SECONDS == 5.0
    monkeypatch.setattr(gpt_live, "CLOSE_CONFIRM_SECONDS", 0.2)

    async def scenario():
        _slot, session = await opened()
        socket.close_reply = False
        started = asyncio.get_running_loop().time()
        assert await session.close() is None
        assert asyncio.get_running_loop().time() - started < 2
        # The socket is closed locally; the attempt is left for the release (FR-016).
        assert socket.closed == 1 and session.unconfirmed and session.disposed
        assert any(event["type"] == "session.close" for event in socket.sent)

    asyncio.run(scenario())


def words(protocol, speaker, text):
    kind = f"session.{speaker}_transcript.delta"
    event = {"type": kind, "delta": text, "start_ms": 20, "end_ms": 40}
    return protocol.accept(json.dumps(event))["delta"]


def test_marks_for_sounds_are_removed_for_each_speaker_on_its_own(protocol):
    protocol.accept(json.dumps(started(protocol)))
    for speaker, spoken, written in (
        ("output", "Okay. [lip ", "Okay. "),
        ("input", "smack] is what I said [cou", "smack] is what I said "),
        ("output", "smack] Lemme check that.", "Lemme check that."),
        ("input", "gh] twice [inaudible]", "twice [inaudible]"),
        ("input", " [Sighs]", " "),
    ):
        assert words(protocol, speaker, spoken) == written


def test_a_piece_keeps_its_limit_whatever_is_held_from_the_one_before(protocol):
    protocol.accept(json.dumps(started(protocol)))
    longest = "x" * 8192
    assert words(protocol, "input", "[lip") == ""
    assert words(protocol, "input", longest) == "[lip" + longest
    with pytest.raises(ValueError, match="invalid_live_event"):
        words(protocol, "input", longest + "x")
