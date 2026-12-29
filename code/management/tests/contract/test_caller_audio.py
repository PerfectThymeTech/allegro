"""`WS /v1/console/caller-calls/{number}/audio`: who may listen to a call, and what they hear."""

import asyncio
import json
import logging
import struct
import time
from contextlib import suppress
from functools import partial
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from management_app.api.caller_audio import PROTOCOL, create_router
from management_app.models.evaluation import EvaluationRefused
from management_app.observability import Telemetry
from management_app.security import Principal
from management_app.services.caller_background import noise_steps
from management_app.services.caller_tries import CallerTries
from management_app.services.voice_conversation import (
    LISTENER_STEPS,
    LISTENERS,
    Listeners,
    _mixed,
)
from tests.evaluation_double import CALLER
from tests.integration.test_evaluation_runs import EDITOR, NOBODY, TESTER, play
from tests.integration.test_voice_calls import Calls
from tests.unit.test_security import ORIGIN, security, signing_key  # noqa: F401
from tests.voice_double import LOUD, written

ADDRESS = "wss://management.example.invalid/v1/console/caller-calls/7/audio"
MANAGER, CONVERSATIONS = "Configuration.Manager", "Conversation.Tester"


def sound(*samples):
    return struct.pack("<2h", *samples) * 240


class Desk:
    """The socket of the app in front of one running call, number 7."""

    def __init__(self, identity, *roles, calls=None):
        principal = Principal(
            "made-up-listener", identity.policy.tenant_id, int(time.time()) + 900, roles
        )
        ticket = identity.sessions.issue(principal)
        self.sign_out = lambda: identity.sessions.revoke(ticket.cookie)
        self.listeners, self.looked_up = Listeners(), []
        self.telemetry = Telemetry("management", "local")
        permit = SimpleNamespace(permit=SimpleNamespace(mode="speech"))
        held = {7: SimpleNamespace(talk=permit, listeners=self.listeners)}
        tries = object.__new__(CallerTries)
        tries._held = SimpleNamespace(items=lambda: self.looked_up.append(1) or held.items())
        self.app = app = FastAPI()
        app.include_router(
            create_router(
                identity=identity,
                test_role=CONVERSATIONS,
                tries=calls or tries,
                telemetry=self.telemetry,
                check_seconds=0.05,
            )
        )
        self.client = TestClient(app)
        self.headers = httpx.Headers(
            {"Origin": ORIGIN, "Cookie": f"{identity.cookie_name}={ticket.cookie}"}
        )

    def open(self, address=ADDRESS, protocols=(PROTOCOL,)):
        return self.client.websocket_connect(
            address, subprotocols=list(protocols), headers=self.headers
        )

    def closed(self, socket):
        with pytest.raises(WebSocketDisconnect) as end:
            while True:
                socket.receive_bytes()
        return end.value.code


@pytest.mark.parametrize(
    ("roles", "changes", "options"),
    [
        ((), {}, {}),
        (("Configuration.Approver",), {}, {}),
        ((MANAGER,), {"Origin": None}, {}),
        ((MANAGER,), {"Origin": "https://foreign.example.invalid"}, {}),
        ((MANAGER,), {"Origin": ORIGIN}, {}),
        ((MANAGER,), {"Cookie": None}, {}),
        ((MANAGER,), {"Cookie": "made_up=1"}, {}),
        ((MANAGER,), {"Authorization": "******"}, {}),
        ((MANAGER,), {}, {"address": ADDRESS + "?number=7"}),
        ((MANAGER,), {}, {"address": ADDRESS.replace("wss:", "ws:")}),
        ((MANAGER,), {}, {"protocols": ()}),
    ],
)
def test_others_are_refused_before_the_number_is_looked_up(
    security,  # noqa: F811
    roles,
    changes,
    options,
):
    desk = Desk(security[0], *roles)
    for name, value in changes.items():
        kept = [] if value is None else [*desk.headers.get_list(name), value]
        others = [pair for pair in desk.headers.multi_items() if pair[0] != name.lower()]
        desk.headers = httpx.Headers(others + [(name, each) for each in kept])
    with pytest.raises(WebSocketDisconnect) as refusal, desk.open(**options):
        pytest.fail("a stranger listens")
    assert refusal.value.code == 1008 and desk.looked_up == []


@pytest.mark.parametrize("role", [MANAGER, CONVERSATIONS])
def test_one_of_the_two_roles_hears_both_sides_until_the_call_is_over(
    security,  # noqa: F811
    role,
    caplog,
):
    caplog.set_level(logging.DEBUG)
    desk = Desk(security[0], role)
    with desk.client, desk.open() as socket:
        assert socket.accepted_subprotocol == PROTOCOL
        step = desk.listeners.step
        desk.client.portal.call(step, sound(1000, 30000), sound(-3000, 30000))
        assert socket.receive_bytes() == sound(-2000, 32767)
        desk.client.portal.call(desk.listeners.end)
        assert desk.closed(socket) == 1000
    with desk.client, desk.open() as late:
        assert desk.closed(late) == 4404
    assert "7" not in "".join(str(event.get("event")) for event in desk.telemetry.events)
    # What was heard is in no log, span or event. Listening writes no audit record.
    assert len(desk.telemetry.spans) == 2
    noted = caplog.text + json.dumps(desk.telemetry.events)
    noted += "".join(span.to_json() for span in desk.telemetry.spans)
    for pcm in (sound(1000, 30000), sound(-3000, 30000), sound(-2000, 32767)):
        assert not [private for private in written(pcm) if private in noted]


def test_a_listener_hears_the_noise_with_the_caller_also_in_silence():
    async def scenario():
        calls, heard = Calls([("go_on", "A card"), ("goal_reached", "")], ["Ordered"]), []
        await calls.add_voice(persona=CALLER["persona"] | {"background": "Street"})
        async with calls.working():
            number = await calls.start()
            with calls.tries._held[number].listeners.listen() as sound:
                with suppress(asyncio.QueueShutDown):
                    while True:
                        heard.append(await sound.get())
            await calls.over()
        # In silence and in speech, as the made-up voices sound, there is always noise.
        for voices, least in ({0, 34, 2 * 34}, 25), ({4000, 4034}, 100):
            tones = [struct.pack("<h", voice) * 480 for voice in voices]
            noisy = {_mixed(step, tone) for step in noise_steps("Street") for tone in tones}
            assert sum(pcm in noisy for pcm in heard) >= least

    play(scenario)


def test_a_sign_out_a_message_a_full_call_and_an_unknown_one_end_the_sound(security):  # noqa: F811
    desk = Desk(security[0], CONVERSATIONS)
    with desk.client:
        with desk.open() as talking:
            talking.send_text("made-up")
            assert desk.closed(talking) == 1008
        with desk.open(ADDRESS.replace("/7/", "/8/")) as unknown:
            assert desk.closed(unknown) == 4404
        rows = [desk.listeners.listen() for _ in range(LISTENERS)]
        assert all(row.__enter__() is not None for row in rows)
        with desk.open() as sixth:
            assert desk.closed(sixth) == 1013
        for row in rows:
            row.__exit__(None, None, None)
        with desk.open() as socket:
            desk.sign_out()
            assert desk.closed(socket) == 1008


def test_end_call_takes_two_seconds_also_when_nothing_can_be_sent(security):  # noqa: F811
    async def scenario():
        calls = Calls([("go_on", "Tell me")], [lambda allegro: allegro.say("Long", 60)])
        await calls.add_voice()
        async with calls.working():
            await calls.start()
            desk, loop = (
                Desk(security[0], CONVERSATIONS, calls=calls.tries),
                asyncio.get_running_loop(),
            )
            path = ADDRESS.removeprefix("wss://management.example.invalid").replace("/7/", "/1/")
            stuck, sent, over = asyncio.Event(), [], {}

            async def blocked(*_):
                stuck.set()
                await asyncio.Event().wait()

            async def send(message):
                sent.append(message)
                if message["type"] == "websocket.send":
                    await blocked()

            async def receive():
                if sent:
                    await asyncio.Event().wait()
                return {"type": "websocket.connect"}

            headers = [
                (name.lower().encode(), value.encode()) for name, value in desk.headers.items()
            ]
            scope = {
                "type": "websocket",
                "scheme": "wss",
                "path": path,
                "query_string": b"",
                "headers": headers,
                "subprotocols": [PROTOCOL],
            }
            listener = asyncio.create_task(desk.app(scope, receive, send))
            # The browser takes nothing any more, and more sound waits for it.
            await stuck.wait()
            await asyncio.sleep(1)
            for side in calls.voices.sessions:
                side.send = side.close = blocked
                abort = partial(over.setdefault, side.id)
                side.transport = SimpleNamespace(abort=lambda abort=abort: abort(loop.time()))
            await asyncio.sleep(0.1)
            begun = loop.time()
            async with asyncio.timeout(2):
                await calls.tries.end(EDITOR, 1)
                await listener
            assert [message["type"] for message in sent][1:] == [
                "websocket.send",
                "websocket.close",
            ]
            assert sent[-1]["code"] == 1000
            await asyncio.sleep(2 - (loop.time() - begun))
            assert set(over) == {"session-caller", "session-allegro"}
            assert max(over.values()) - begun < 2
            assert (await calls.over()).result == "cancelled"

    play(scenario)


def test_a_slow_or_leaving_listener_changes_nothing_in_the_call():
    async def scenario():
        async def held(listening):
            calls = Calls([("go_on", "Tell me"), ("goal_reached", "Thanks")], ["An answer"])
            await calls.add_voice()
            async with calls.working():
                await calls.start()
                with pytest.raises(EvaluationRefused, match="^forbidden$"):
                    calls.tries.listen(NOBODY, "1").__enter__()
                if listening:
                    with calls.tries.listen(TESTER, "1") as left:
                        while await left.get() != LOUD:
                            pass
                    with calls.tries.listen(EDITOR, "1") as slow:
                        found = await calls.over()
                        # The newest second is left, and then the queue says that it is over.
                        assert slow.qsize() == LISTENER_STEPS
                        for _ in range(LISTENER_STEPS):
                            await slow.get()
                        with pytest.raises(asyncio.QueueShutDown):
                            await slow.get()
                else:
                    found = await calls.over()
                with pytest.raises(EvaluationRefused, match="^not_found$"):
                    calls.tries.listen(EDITOR, "1").__enter__()
            return json.dumps(
                [
                    (said.text, (said.stopped_at - said.started_at).total_seconds())
                    for said in found.messages
                ]
            )

        assert await held(listening=True) == await held(listening=False)

    play(scenario)
