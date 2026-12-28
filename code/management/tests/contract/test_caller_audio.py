"""`WS /v1/console/caller-calls/{number}/audio`: who may listen to a call, and what they hear."""

import asyncio
import json
import struct
import time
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
from management_app.services.caller_tries import CallerTries
from management_app.services.voice_conversation import LISTENER_STEPS, LISTENERS, Listeners
from tests.integration.test_evaluation_runs import EDITOR, NOBODY, TESTER, play
from tests.integration.test_voice_calls import Calls
from tests.unit.test_security import ORIGIN, security, signing_key  # noqa: F401
from tests.voice_double import LOUD

ADDRESS = "wss://management.example.invalid/v1/console/caller-calls/7/audio"
MANAGER, CONVERSATIONS = "Configuration.Manager", "Conversation.Tester"


def sound(*samples):
    return struct.pack("<2h", *samples) * 240


class Desk:
    """The socket of the app in front of one running call, number 7."""

    def __init__(self, identity, *roles):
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
        app = FastAPI()
        app.include_router(
            create_router(
                identity=identity,
                test_role=CONVERSATIONS,
                tries=tries,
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
def test_one_of_the_two_roles_hears_both_sides_until_the_call_is_over(security, role):  # noqa: F811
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
