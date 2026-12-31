"""The Last conversation panel on the Simulated callers page: start, follow and end one try.

The messages stay in this state and go to nobody but the reader. No log repeats them.
"""

import asyncio
from datetime import UTC, datetime
from typing import Any, Literal

import reflex as rx
from fastapi import HTTPException
from reflex.istate.data import SessionData

from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import Message
from management_app.services.caller_tries import Conversation
from management_app.services.formatted_text import to_tree
from management_app.state import callers
from management_app.state.answer_times import waits_of
from management_app.state.callers import SECONDS, CallersState

# The greeting takes at most a minute. The service then says so itself.
START_SECONDS = 75
# So long after its end, a recording may still be on its way to the storage.
STORING_SECONDS = 60
SAVE_FIRST = "Save the caller first."
ONE_CHANNEL = "This caller uses voice and text. Choose one of them and save first."
STILL_READING = "The last conversation is still being read. Try again in a moment."
CALLING = "The caller and Allegro are speaking with each other."
# How a conversation ended: in one word, and as a sentence.
RESULTS = {
    "running": ("Running", "The caller and Allegro are writing to each other."),
    "goal_reached": ("Goal reached", "The caller reached its goal."),
    "gave_up": ("Gave up", "The caller gave up."),
    "minute_limit": ("Time is up", "It ended at the caller's limit of minutes."),
    "turn_limit": ("No turns left", "It ended at the caller's limit of turns."),
    "ended_by_agents": ("Ended by Allegro", "Allegro ended the conversation."),
    "cancelled": ("Ended by hand", "An editor ended the conversation."),
    "revision_changed": ("Ended early", "It ended because another version went live."),
    "error": ("Error", "It ended with an error. Nothing is repeated by itself."),
    "caller_silent": (
        "Error",
        "The simulated caller's voice stayed silent. This isn't a fault of Allegro.",
    ),
}
REFUSED_START = {
    "forbidden": "Only editors can start a conversation.",
    "not_found": "This caller doesn't exist any more.",
    "archived": "This caller was archived.",
    "conflict": "This caller changed in the meantime. Reload the page to see what is stored.",
    "invalid": ONE_CHANNEL,
    "busy": "All test slots are in use. Try again in a minute.",
}
REFUSED_END = {
    "forbidden": "Only editors can end a conversation.",
    "unavailable": "The conversation has stopped, but its end isn't stored yet.",
}
FAILED_START = "The conversation couldn't be started. Nothing is repeated by itself."
FAILED_END = "The conversation couldn't be ended. Try again."
FAILED_READ = "The conversation can't be read right now."
SIGN_IN = "Your session has ended. Sign in again."


def why(error: Exception, known: dict[str, str], otherwise: str) -> str:
    if isinstance(error, HTTPException) and error.status_code == 401:
        return SIGN_IN
    code = error.code if isinstance(error, EvaluationRefused) else ""
    return known.get(code, otherwise)


def ending_of(ending: str | None, reason: str | None) -> tuple[str, str]:
    """How a conversation of a run ended, in one word and as a sentence."""
    failed = "caller_silent" if reason == "caller_silent" else "error"
    return RESULTS[ending or (failed if reason else "cancelled")]


def shown_messages(messages: list[Message], *, spoken: bool = False) -> list[dict[str, Any]]:
    """What the page shows of the messages of a conversation, from old to new.

    Only what an agent wrote is formatted, as in Test Lab.
    """
    return [
        {
            "position": str(message.position),
            "speaker": message.speaker,
            "name": "Caller" if message.speaker == "caller" else message.agent_name or "Allegro",
            "text": message.text,
            "tree": None if spoken or message.speaker == "caller" else to_tree(message.text),
            "at": message.at.isoformat(),
        }
        for message in messages
    ]


def storing(ended: datetime | None) -> str:
    """How many seconds a recording may still take until it is stored."""
    if ended is None:
        return "0"
    age = (datetime.now(UTC) - ended).total_seconds()
    return str(round(min(STORING_SECONDS, max(0.0, STORING_SECONDS - age))))


def _length(talk: Conversation) -> str:
    seconds = max(0, int(((talk.ended_at or datetime.now(UTC)) - talk.started_at).total_seconds()))
    return f"{seconds // 60}:{seconds % 60:02}"


def _shown(talk: Conversation, *, editor: bool) -> dict[str, Any]:
    agents = [message.agent_name for message in talk.messages if message.speaker == "agent"]
    label, sentence = RESULTS[talk.result]
    return {
        "number": talk.number,
        "result": talk.result,
        "label": label,
        "sentence": CALLING if talk.spoken and talk.result == "running" else sentence,
        "channel": "voice" if talk.spoken else "text",
        "agent": talk.answering or (agents[-1] if agents else None) or "Allegro",
        "length": _length(talk),
        "version": f"Version {talk.version}",
        "revision": f"R{talk.revision_number}",
        "by": talk.started_by_name if editor else "",
        "started": talk.started_at.isoformat(),
        "recorded": "yes" if talk.recorded else "",
        "recording": talk.recording or "",
        "deletable": talk.deletable or "",
        "left": storing(talk.ended_at),
        "messages": shown_messages(talk.messages, spoken=talk.spoken),
    } | (waits_of(talk.answers) if talk.spoken and talk.ended_at else {})


class CallerTryState(CallersState):
    # The choice for the next call. It is off again after each start.
    record: bool = False
    _recordable: bool = False
    # The caller that everything below is about, so that a late answer never shows with another.
    _about: str = ""
    _talk: dict[str, Any] = {}
    _known: bool = False
    _unread: str = ""
    _refused: str = ""
    _doing: str = ""
    # The try that this page saw running. Its last messages are announced too.
    _followed: int = 0
    # While someone listens, a screen reader doesn't talk over the call.
    _listening: bool = False
    # A read that began later is newer, also when it answers first.
    _asked: int = 0
    _answered: int = 0

    @rx.var
    def panel(self) -> dict[str, str]:
        """What the panel says about the chosen caller, without the messages."""
        refused = self._refused
        if not self.selected or self._about != self.selected:
            return {"state": "loading", "refused": refused if refused == STILL_READING else ""}
        if refused in {SAVE_FIRST, ONE_CHANNEL} and refused != self._not_ready():
            refused = ""
        talk = self._talk
        if self._doing == "start":
            state = "starting"
        elif talk:
            state = "running" if talk["result"] == "running" else "ended"
        else:
            state = "none" if self._known else "loading"
        shown = {key: value for key, value in talk.items() if isinstance(value, str)}
        followed = talk and talk["number"] == self._followed and not self._listening
        calling = state == "running" and talk["channel"] == "voice"
        return shown | {
            "state": state,
            "announce": "polite" if followed else "off",
            "sound": f"/v1/console/caller-calls/{talk['number']}/audio" if calling else "",
            "refused": refused,
            "unread": self._unread,
        }

    @rx.var
    def messages(self) -> list[dict[str, Any]]:
        return list(self._talk.get("messages", ())) if self._about == self.selected else []

    @rx.var
    def busy(self) -> bool:
        return self._about == self.selected and self._doing != ""

    @rx.var
    def action(self) -> str:
        """What the button does now. It stays the same button, so that it keeps the focus."""
        return "end" if self.panel["state"] == "running" else "start"

    @rx.var
    def action_label(self) -> str:
        if self.action == "end":
            return "End call" if self.panel["channel"] == "voice" else "End conversation"
        again = self.panel.get("refused") or self.panel.get("result") in {
            "error",
            "caller_silent",
        }
        return "Try again" if again else "Try one call"

    @rx.var
    def spoken(self) -> bool:
        """Whether the panel is about a voice call: the shown one, or else the next one."""
        channel = self.panel.get("channel") or (self.draft or {}).get("channel")
        return channel == "voice"

    @rx.var
    def offers_recording(self) -> bool:
        waits = self.panel["state"] not in {"starting", "running"}
        channel = (self.draft or {}).get("channel")
        return self._recordable and self.can_edit and waits and channel == "voice"

    @rx.var
    def only_text(self) -> bool:
        """Whether the next or the running call leaves nothing but its transcript."""
        chosen = self.record or self.panel.get("recorded")
        return self.spoken and self.panel["state"] != "ended" and not chosen

    @rx.var
    def off(self) -> str:
        """Why no conversation can start. One that runs can always be ended."""
        return "" if self.action == "end" else self._not_ready()

    def _not_ready(self) -> str:
        if not self.draft:
            return ""
        if self.draft["channel"] == "both":
            return ONE_CHANNEL
        return SAVE_FIRST if self.dirty or not self.version else ""

    @rx.event(background=True)
    async def open_panel(self, caller: str) -> None:
        async with self:
            if caller != self.selected:
                # Another caller took its place. Its own event follows.
                return
            self._about, self._talk = caller, {}
            # A caller that isn't stored yet has no conversation.
            self._known = not self.version
            self._unread, self._refused, self._doing, self._followed = "", "", "", 0
            self._listening = False
            self.record = self._recordable = False
            session, editor = self.router.session, self.can_edit
        await _read(self)
        recordable = editor and await _recordable(session)
        async with self:
            if self._about == caller:
                self._recordable = recordable

    @rx.event
    def choose_recording(self, on: bool) -> None:
        self.record = on

    @rx.event
    def listen(self, on: bool) -> None:
        """The switch plays the sound in the browser; the page only stays quiet meanwhile."""
        self._listening = on

    @rx.event(background=True)
    async def read_again(self) -> None:
        await _read(self)

    @rx.event(background=True)
    async def act(self, action: Literal["start", "end"]) -> None:
        """Start or end, whichever the button said when it was pressed."""
        async with self:
            caller, version, number = self.selected, self.version, self._talk.get("number", 0)
            if self._about != caller:
                self._refused = STILL_READING
                return
            if self._doing:
                return
            if action == "start" and self.off:
                self._refused = self.off
                return
            # A choice that isn't offered any more doesn't count.
            record = self.record and self.offers_recording
            self._doing, self._refused = action, ""
            session = self.router.session
        refused = ""
        try:
            state = callers._app_state()
            actor = callers._actor(state, session, mutation=True)
            async with asyncio.timeout(START_SECONDS if action == "start" else SECONDS):
                if action == "start":
                    await state.caller_tries.start(actor, caller, version, record=record)
                else:
                    await state.caller_tries.end(actor, number)
        except Exception as error:
            refused = (
                why(error, REFUSED_START, FAILED_START)
                if action == "start"
                else why(error, REFUSED_END, FAILED_END)
            )
        await _read(self)
        async with self:
            if self._about == caller and self._doing == action:
                self._doing, self._refused = "", refused
                if action == "start":
                    self.record = False


async def _recordable(session: SessionData) -> bool:
    """Whether the next call can be recorded. Without an answer, the page doesn't offer it."""
    try:
        state = callers._app_state()
        actor = callers._actor(state, session, mutation=False)
        async with asyncio.timeout(SECONDS):
            possible: bool = await state.caller_tries.recordable(actor)
        return possible
    except Exception:
        return False


async def _last(session: SessionData, caller: str) -> dict[str, Any]:
    state = callers._app_state()
    actor = callers._actor(state, session, mutation=False)
    async with asyncio.timeout(SECONDS):
        talk: Conversation | None = await state.caller_tries.last(actor, caller)
    return _shown(talk, editor=actor.editor) if talk else {}


async def _read(page: CallerTryState) -> None:
    """Read the last conversation of the caller that the page shows."""
    async with page:
        caller, session = page.selected, page.router.session
        if not page.version or page._about != caller:
            return
        page._asked += 1
        number = page._asked
    talk: dict[str, Any] = {}
    unread, denied = "", False
    try:
        talk = await _last(session, caller)
    except Exception as error:
        unread = why(error, {}, FAILED_READ)
        denied = unread == SIGN_IN or getattr(error, "code", "") == "forbidden"
    async with page:
        if page._about != caller or number < page._answered:
            return
        page._answered, page._unread = number, unread
        if denied:
            page._talk, page._known = {}, False
        elif not unread:
            page._talk, page._known = talk, True
            if talk and talk["result"] == "running":
                page._followed = talk["number"]
