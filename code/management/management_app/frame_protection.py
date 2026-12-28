"""Forbids other pages to show the console in a frame, in every HTTP response (feature 486)."""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class FrameProtection:
    """The outermost layer of the app, so files, errors and redirects pass it too."""

    def __init__(self, app: ASGIApp) -> None:
        self.__wrapped__ = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def protected(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(raw=message.setdefault("headers", []))
                # Browsers apply every policy, so one that the response has already stays as it is.
                headers.append("Content-Security-Policy", "frame-ancestors 'none'")
                headers["X-Frame-Options"] = "DENY"
            await send(message)

        await self.__wrapped__(scope, receive, protected if scope["type"] == "http" else send)
