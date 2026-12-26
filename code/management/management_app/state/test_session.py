"""Test Lab state: the voice choice and the facts of the running test.

The browser receives only what its role may see: `LabServices` leaves out the published voice for
a tester without the editor role, instead of the page hiding it. The choice lives in this
page's state alone, so it never reaches the configuration, another session or a caller.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, NamedTuple, TypedDict, cast

import reflex as rx
from fastapi import FastAPI, HTTPException, Request
from reflex.event import EventSpec
from reflex_base.registry import RegistrationContext

from management_app.reflex_security import ReflexEventGuard
from management_app.state.settings import voice_cards
from management_app.state.test_console import TestConsoleState

READ_SECONDS = 10
# Not a voice id: a colon is outside the pattern of `VoiceId`.
PUBLISHED = ":published"


class Voice(TypedDict):
    id: str
    name: str
    details: str
    default: bool


class VoiceGroup(TypedDict):
    language: str
    voices: list[Voice]


class LabView(NamedTuple):
    """What one role may see. An empty `own_voice` means the page says only "Published voice"."""

    editor: bool
    published: bool = False
    voices: list[VoiceGroup] | None = None
    own_voice: str = ""


def voice_groups(cards: list[dict[str, Any]]) -> list[VoiceGroup]:
    groups: dict[str, list[Voice]] = {}
    for card in cards:
        groups.setdefault(card["language"], []).append(
            Voice(
                id=card["id"], name=card["name"], details=card["details"], default=card["default"]
            )
        )
    return [VoiceGroup(language=language, voices=voices) for language, voices in groups.items()]


@dataclass(frozen=True, slots=True)
class LabServices:
    guard: ReflexEventGuard = field(repr=False)
    test_role: str | None
    read_active: Callable[[], Awaitable[tuple[dict[str, Any], str] | None]] = field(repr=False)
    fetch_status: Callable[[], Awaitable[dict[str, Any]]] | None = field(default=None, repr=False)

    def editor(self, sid: str, token: str) -> bool:
        """Whether the signed-in user is an editor; refuses anyone who may not test."""
        identity = self.guard.identity
        headers = self.guard.request_headers(sid, token, mutation=False)
        request = Request(
            {
                "type": "http",
                "headers": [
                    (name.lower().encode("ascii"), value.encode("ascii"))
                    for name, value in headers.items()
                ],
            }
        )
        roles = identity.browser_session(request, mutation=False).principal.roles
        if identity.policy.manager_role in roles:
            return True
        if self.test_role is None or self.test_role not in roles:
            raise HTTPException(403, "permission_denied")
        return False

    async def _status(self) -> dict[str, Any] | None:
        if self.fetch_status is None:
            return None
        try:
            async with asyncio.timeout(READ_SECONDS):
                return await self.fetch_status()
        except Exception:
            return None

    async def _active(self) -> dict[str, Any] | None:
        try:
            async with asyncio.timeout(READ_SECONDS):
                publication = await self.read_active()
        except Exception:
            return None
        return publication[0] if publication is not None else None

    async def view(self, sid: str, token: str) -> LabView:
        self.editor(sid, token)
        active, status = await asyncio.gather(self._active(), self._status())
        # Read the role again: it can change while the reads are under way.
        editor = self.editor(sid, token)
        own_voice, voices = "", None
        if status is not None:
            catalog = status["supportedVoices"]
            if editor and active is not None:
                stored = (active.get("conversationSettings") or {}).get("voice")
                own_voice = stored or status["defaults"].get("voice") or ""
                if own_voice not in {voice["id"] for voice in catalog}:
                    own_voice = ""
            voices = voice_groups(voice_cards(catalog, own_voice))
        return LabView(editor, active is not None, voices, own_voice)


class TestSessionState(TestConsoleState):
    voices: list[VoiceGroup] = []
    own_voice: str = ""
    # The voice picked for this test, or nothing for the voice of the published revision.
    picked: str = ""
    voice_problem: str = "Reading the voices…"
    restart_open: bool = False
    # Counts confirmed restarts; the page's script stops the session once for each.
    restarts: int = 0
    _pending: str = ""
    _editor: bool = False
    _reads: int = 0

    def _lab(self) -> LabServices:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "lab_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, LabServices):
            raise RuntimeError("test_lab_unavailable")
        return services

    def _role(self) -> bool:
        session = self.router.session
        return self._lab().editor(session.session_id, session.client_token)

    def _find(self, voice: str) -> Voice | None:
        return next(
            (item for group in self.voices for item in group["voices"] if item["id"] == voice), None
        )

    @rx.var
    def voice_value(self) -> str:
        return self.picked or self.own_voice or PUBLISHED

    @rx.var
    def voice_name(self) -> str:
        voice = self._find(self.picked or self.own_voice)
        return voice["name"] if voice else "Published voice"

    @rx.var
    def voice_disabled(self) -> str:
        """Why the voice can't be changed now, or nothing."""
        if self.status in {"permission", "starting"}:
            return "The session is starting. Change the voice when it is live."
        if self.status in {"stopping", "cleanup_pending"}:
            return "The session is stopping. Change the voice when it has ended."
        return self.voice_problem

    def _apply(self, view: LabView) -> None:
        self._editor = view.editor
        self.voices = view.voices or []
        self.own_voice = view.own_voice
        if self._find(self.picked) is None or self.picked == self.own_voice:
            # Without a catalog the service can't check a voice, and would refuse the test.
            self.picked = ""
        if not view.published:
            self.voice_problem = "No published revision could be read."
        elif not self.voices:
            self.voice_problem = "Voices can't be read. Tests use the published voice."
        else:
            self.voice_problem = ""

    def _clear(self) -> None:
        self.restart_open = False
        self._pending = self.picked = ""
        self._apply(LabView(editor=False))

    @rx.event
    def enter(self) -> EventSpec:
        self.picked = self._pending = ""
        self.restart_open = False
        return cast(EventSpec, TestSessionState.load())

    # In the background, so that a slow read cannot hold up the controls of a test.
    @rx.event(background=True)
    async def load(self) -> None:
        async with self:
            self._reads += 1
            read = self._reads
            session = self.router.session
        try:
            view = await self._lab().view(session.session_id, session.client_token)
        except Exception:
            view = None
        async with self:
            if read != self._reads:
                return
            if view is None:
                self._clear()
            else:
                self._apply(view)

    @rx.event
    def follow(self) -> EventSpec | None:
        """After each change of the test: read again when its end or a changed role asks for it."""
        try:
            editor = self._role()
        except Exception:
            self._clear()
            return None
        if self.status != "ready":
            self.restart_open = False
        if self.status == "ended" or editor != self._editor:
            return cast(EventSpec, TestSessionState.load())
        return None

    @rx.event
    def pick(self, value: str) -> EventSpec | None:
        try:
            editor = self._role()
        except Exception:
            self._clear()
            return None
        if editor != self._editor:
            return cast(EventSpec, TestSessionState.load())
        voice = "" if value in {PUBLISHED, self.own_voice} else value
        if self.voice_disabled or (voice and self._find(voice) is None):
            return None
        if self.status == "ready" and self.mode == "speech":
            if voice != (self.metadata.get("voice") or ""):
                self._pending = voice
                self.restart_open = True
                return None
        self.picked = voice
        return None

    @rx.event
    def confirm_restart(self) -> None:
        if not self.restart_open:
            return
        self.restart_open = False
        self.picked = self._pending
        self.restarts += 1

    @rx.event
    def cancel_restart(self) -> None:
        self.restart_open = False
