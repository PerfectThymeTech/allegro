"""`WS /v1/console/caller-calls/{number}/audio`: listen to a running call of a simulated caller.

Nothing that a listener does reaches the call. No log has the number, the listener or any sound.
"""

import asyncio
from contextlib import suppress
from typing import Final

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from management_app.models.evaluation import EvaluationRefused
from management_app.observability import Telemetry
from management_app.security import IdentityService
from management_app.services.caller_tries import CallerTries
from management_app.services.evaluation import Actor, actor_for
from management_app.services.voice_conversation import Sound

PATH: Final = "/v1/console/caller-calls/{number}/audio"
PROTOCOL: Final = "caller.listen.v1"
CHECK_SECONDS: Final = 5
# A browser that takes nothing for this long is gone.
SEND_SECONDS: Final = 5
OVER, DENIED, FAILED, FULL, UNKNOWN = 1000, 1008, 1011, 1013, 4404
REFUSED: Final = {"busy": FULL, "not_found": UNKNOWN}


def create_router(
    *,
    identity: IdentityService,
    test_role: str,
    tries: CallerTries,
    telemetry: Telemetry,
    check_seconds: float = CHECK_SECONDS,
) -> APIRouter:
    router = APIRouter()

    def allowed(socket: WebSocket) -> Actor:
        """The listener. Unlike in the voice test, one of the two roles is enough."""
        headers = socket.headers
        if (
            socket.scope.get("scheme") != "wss"
            or socket.scope.get("query_string")
            or socket.scope.get("subprotocols") != [PROTOCOL]
            or headers.getlist("origin") != [identity.policy.origin]
            or headers.getlist("authorization")
            or len(headers.getlist("cookie")) != 1
        ):
            raise HTTPException(403, "permission_denied")
        session = identity.browser_session(socket, mutation=False)
        actor = actor_for(session.principal, identity.policy.manager_role, test_role)
        if not (actor.editor or actor.tester):
            raise HTTPException(403, "permission_denied")
        return actor

    async def play(socket: WebSocket, sound: Sound) -> int:
        while True:
            try:
                frame = await sound.get()
            except asyncio.QueueShutDown:
                return OVER
            async with asyncio.timeout(SEND_SECONDS):
                await socket.send_bytes(frame)

    async def cut(sound: Sound) -> int:
        """Somebody ended the call, also while a slow browser still takes the last sound."""
        await sound.cut.wait()
        return OVER

    async def leave(socket: WebSocket) -> int:
        """A listener only listens, so any message ends it, like a closed page."""
        await socket.receive()
        return DENIED

    async def check(socket: WebSocket) -> int:
        while True:
            await asyncio.sleep(check_seconds)
            try:
                allowed(socket)
            except HTTPException:
                return DENIED

    async def relay(socket: WebSocket, sound: Sound) -> int:
        tasks = [
            asyncio.create_task(work)
            for work in (play(socket, sound), cut(sound), leave(socket), check(socket))
        ]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            return done.pop().result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    @router.websocket(PATH)
    async def listen(socket: WebSocket, number: str) -> None:
        try:
            actor = allowed(socket)
        except HTTPException:
            await socket.close(DENIED)
            return
        # A browser learns the reason only from a socket that was accepted.
        await socket.accept(subprotocol=PROTOCOL, headers=[(b"cache-control", b"no-store")])
        code = FAILED
        with telemetry.span("http.request", {"http.method": "WEBSOCKET", "http.route": PATH}):
            try:
                with tries.listen(actor, number) as sound:
                    code = await relay(socket, sound)
            except EvaluationRefused as refusal:
                code = REFUSED.get(refusal.code, DENIED)
            except WebSocketDisconnect:
                code = OVER
            except Exception:
                # The text of an error can hold content, so only the failure is logged.
                telemetry.event("request", "failure")
            finally:
                # Also when the app stops. A page that is gone needs no answer.
                with suppress(Exception):
                    async with asyncio.timeout(1):
                        await socket.close(code)

    return router
