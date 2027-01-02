"""One spoken call of a simulated caller with the agents, from the greeting to its ending.

Both sides are played against one clock in steps of 20 ms, so the kept times are the times at
which each side could be heard. Like the written conversation it knows no page and no storage.
"""

import asyncio
import sys
from array import array
from collections.abc import Awaitable, Callable, Coroutine, Iterator, Set
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import cycle, starmap
from math import inf
from typing import Any, Final, Literal, Protocol, cast

from management_app.adapters.backend_errors import BackendRefusal
from management_app.adapters.caller_voice_client import Choice, Words, audible, samples_of
from management_app.models.evaluation import Caller
from management_app.models.evaluation_runs import CallerEnding, Stretch, TryReason
from management_app.models.test_session import TurnTiming
from management_app.services.caller_background import noise_steps
from management_app.services.evaluation_talk import Ended, Talk

STEP_SECONDS: Final = 0.02
# After a slow moment the call catches up by at most this much, and then goes on later.
LATE_SECONDS: Final = 0.1
# A part ends after this silence, or after the shorter one when another agent goes on. The
# shorter one is also a pause within a part.
SILENCE_SECONDS: Final = 1.0
HANDOVER_SECONDS: Final = 0.3
# Sound this much longer than its words has further words. The voice also pauses within words of
# which more than this is still to be heard.
BEYOND_SECONDS: Final = 0.5
# At the end of a part less is enough, but not less than this.
BEYOND_AT_END_SECONDS: Final = 0.1
# The runtime lets the next agent speak only after a while without words, a little longer than this.
NEXT_AGENT_SECONDS: Final = 0.4
# The caller decides again after this silence of both sides.
QUIET_SECONDS: Final = 15
# The caller interrupts once Allegro has spoken for this long, or at a number.
INTERRUPT_SECONDS: Final = 1.5
# Longer than both attempts of the runtime to give the caller's voice its words, so that a voice
# that stays silent is reported first.
LAST_WORDS_SECONDS: Final = 10
PING_SECONDS: Final = 3
WATCH_SECONDS: Final = 1
LISTENERS: Final = 5
# One second of sound for each listener.
LISTENER_STEPS: Final = 50
# What one turn may tell the caller's side.
HEARD_TEXTS: Final = 64
HEARD_BYTES: Final = 48_000


class Side(Protocol):
    """One voice session, as `CallerVoiceClient` opens it."""

    session_id: str
    agent: str | None
    choices: asyncio.Queue[Choice]
    leaving: bool
    confirmed: bool

    @property
    def sound_left(self) -> bool: ...
    async def read(self) -> str: ...
    def play(self) -> tuple[list[tuple[str, Any]], bytes, int | None]: ...
    async def hear(self, pcm: bytes) -> None: ...
    async def played(self, sequence: int) -> None: ...
    async def send(self, kind: str, **fields: Any) -> None: ...
    async def drop(self, turn: str) -> None: ...
    async def stop(self) -> list[TurnTiming]: ...


@dataclass(slots=True)
class Heard:
    """Sound without a pause, in seconds of the loop, after `before` texts of its part."""

    started: float
    stopped: float
    before: int


@dataclass(slots=True)
class Part:
    """What one side said without a longer pause."""

    speaker: Literal["caller", "agent"]
    agent: str | None
    turn: int
    words: list[str] = field(repr=False)
    stretches: list[Heard] = field(default_factory=list)

    @property
    def started(self) -> float:
        return self.stretches[0].started

    @property
    def stopped(self) -> float:
        return self.stretches[-1].stopped

    @property
    def text(self) -> str:
        return "".join(self.words).strip()

    def words_before(self, heard: Heard) -> int:
        """A text can be a piece of a word, so whole words are counted."""
        return len("".join(self.words[: heard.before]).split())


@dataclass(slots=True)
class Phrase:
    """Words without a pause in their times. `arrived` and `newest` are times of the loop."""

    words: list[Words]
    arrived: float
    newest: float

    @property
    def seconds(self) -> float:
        return self.words[-1].end - self.words[0].start

    def goes_on(self, words: Words) -> bool:
        """The clock of the voice can jump, also back. A long text has pieces with one start."""
        last = self.words[-1]
        pause = words.start - last.end + STEP_SECONDS / 2
        return words.start >= last.start and pause < HANDOVER_SECONDS

    @property
    def complete(self) -> bool:
        text = "".join(words.text for words in self.words)
        return text.rstrip(" \n\"'”“’»«)").endswith((".", "!", "?", "…"))


class KeepPart(Protocol):
    def __call__(
        self,
        turn: int,
        speaker: Literal["caller", "agent"],
        agent: str | None,
        text: str,
        stretches: list[Stretch],
    ) -> Awaitable[None]: ...


def mixed(one: bytes, other: bytes) -> bytes:
    both = zip(samples_of(one), samples_of(other), strict=True)
    samples = array("h", starmap(lambda a, b: max(-32768, min(32767, a + b)), both))
    if sys.byteorder == "big":
        samples.byteswap()
    return samples.tobytes()


class Sound(asyncio.Queue[bytes]):
    """What one listener hears next. It is shut down when the call is over."""

    def __init__(self, steps: int = LISTENER_STEPS) -> None:
        super().__init__(steps)
        # Somebody ended the call, so nothing more is heard, not even what is being sent.
        self.cut = asyncio.Event()


class Listeners:
    """Who hears a call. A slow one loses the oldest sound, so none can hold up the call."""

    def __init__(self) -> None:
        self._open: set[Sound] = set()
        self.over = False

    @contextmanager
    def listen(self) -> Iterator[Sound | None]:
        """The sound from now on, until the queue is shut down; None when it is full."""
        if len(self._open) >= LISTENERS:
            yield None
            return
        sound = Sound()
        self._open.add(sound)
        try:
            yield sound
        finally:
            self._open.discard(sound)

    def step(self, voice: bytes, answer: bytes) -> None:
        if not self._open:
            return
        pcm = mixed(voice, answer)
        for sound in self._open:
            if sound.full():
                sound.get_nowait()
            sound.put_nowait(pcm)

    def end(self, *, cut: bool = False) -> None:
        """The last second is still heard, unless the call was `cut` off."""
        self.over = True
        for sound in self._open:
            sound.shutdown(immediate=cut)
            if cut:
                sound.cut.set()


class Speaker:
    """Cuts what one side says into parts.

    Words arrive a little before their sound, so they wait for it, phrase by phrase. Their times
    only tell pauses and lengths, because their clock isn't the one of the sound.
    """

    def __init__(self, speaker: Literal["caller", "agent"], agent: str | None, now: float) -> None:
        self.speaker, self.agent = speaker, agent
        self.part: Part | None = None
        # When this side was heard last, and when that stretch began.
        self.started = self.stopped = now
        # How many texts the part had then. Those that come in a pause belong to the next sound.
        self._heard = 0
        self._following: str | None = None
        self._after_greeting: str | None = None
        # The phrase that is heard, when its sound began, and those that wait for their sound.
        self._saying: Phrase | None = None
        self._since = now
        self._waiting: list[Phrase] = []
        # The one of them with which the next agent starts, if the words tell it.
        self._next: Phrase | None = None
        self._closed = now

    def step(
        self,
        now: float,
        turn: int,
        found: list[tuple[str, Any]],
        pcm: bytes,
        spoke_at: float = inf,
    ) -> Part | None:
        """Take 20 ms; the part that is complete now, if any.

        `spoke_at` is when the other side began its last turn.
        """
        if turn and self._after_greeting:
            found, self._after_greeting = [("agent", self._after_greeting), *found], None
        if self.part is None and self._waiting:
            since = max(self._waiting[-1].newest, self._closed)
            if now - since > SILENCE_SECONDS:
                self.forget()
        for kind, value in found:
            if kind == "words":
                self._arrive(now, value)
            elif not turn:
                # The runtime hands over once the greeting is written, so before it is heard.
                self._after_greeting = value
            elif self.part is None:
                self.agent = value
            else:
                self._following = value
        loud, done = audible(pcm), None
        quiet = now - self.stopped + STEP_SECONDS / 2
        interrupted = self.part is not None and self.part.turn < turn and self.stopped > spoke_at
        if self.part is not None and not loud and quiet >= SILENCE_SECONDS:
            if interrupted:
                self.forget(self.stopped)
            done = self.end(now)
        elif (
            self.part is not None
            and loud
            and self._following
            and (quiet >= HANDOVER_SECONDS or self._next_starts(now))
        ):
            if interrupted and quiet >= HANDOVER_SECONDS:
                self.forget(self.stopped)
            # What waits is said by the next agent.
            done = self._close(now)
        if loud:
            fresh = self.part is None
            if self.part is None:
                self.part, self._heard = Part(self.speaker, self.agent, turn, []), 0
            if fresh or quiet >= HANDOVER_SECONDS:
                self.part.stretches.append(Heard(now, now, self._heard))
                if self._ends - self.stopped > BEYOND_SECONDS:
                    self._since += now - self.stopped
                else:
                    self._saying = None
                    self._say(now)
                self.started = now
            self.part.stretches[-1].stopped = self.stopped = now + STEP_SECONDS
            beyond = self.stopped - self._ends + STEP_SECONDS / 2
            if beyond >= BEYOND_SECONDS and not self._next_waits:
                self._say(self._ends)
            self._heard = len(self.part.words)
        return done

    def forget(self, until: float = inf) -> None:
        """Its words that arrived up to then and wait for their sound won't be heard."""
        until += STEP_SECONDS / 2
        self._waiting = [phrase for phrase in self._waiting if phrase.arrived > until]
        self._next = None

    def end(self, now: float) -> Part | None:
        """The part that is over, with the words that its sound still had."""
        while self._waiting:
            phrase, beyond = self._waiting[0], self.stopped - self._ends + STEP_SECONDS / 2
            enough = max(BEYOND_AT_END_SECONDS, min(BEYOND_SECONDS, phrase.seconds / 2))
            if phrase.arrived > self.stopped + STEP_SECONDS / 2 or beyond < enough:
                break
            self._say(self._ends)
        return self._close(now)

    @property
    def _ends(self) -> float:
        """When the phrase that is heard should end."""
        return self._since + self._saying.seconds if self._saying else self.stopped

    @property
    def _next_waits(self) -> bool:
        return bool(self._waiting) and self._waiting[0] is self._next

    def _next_starts(self, now: float) -> bool:
        """Whether the sound that goes on is now that of the next agent."""
        if not self._next_waits or self._saying is None:
            return False
        gap = self._waiting[0].words[0].start - self._saying.words[-1].end
        if not -STEP_SECONDS < gap < HANDOVER_SECONDS:
            # The clock jumped, because the sound has no such pause.
            gap = BEYOND_SECONDS
        return now + STEP_SECONDS / 2 >= self._ends + gap

    def _arrive(self, now: float, words: Words) -> None:
        last = self._waiting[-1] if self._waiting else self._saying
        if (
            self.part is not None
            and self._following
            and self._next is None
            and last is not None
            and last.complete
            and now - last.newest + STEP_SECONDS / 2 >= NEXT_AGENT_SECONDS
        ):
            self._next = Phrase([words], now, now)
            self._waiting.append(self._next)
            return
        if last is not None and last.goes_on(words):
            last.words.append(words)
            last.newest = now
            if self.part is not None and last is self._saying:
                self.part.words.append(words.text)
            return
        self._waiting.append(Phrase([words], now, now))
        if self.part is not None and self._saying is None:
            # The words come after the start of their sound.
            self._say(self.started)

    def _say(self, since: float) -> None:
        """The sound of the next phrase, if one waits, began at `since`."""
        if self.part is not None and self._waiting:
            self._saying, self._since = self._waiting.pop(0), since
            self.part.words += [words.text for words in self._saying.words]

    def _close(self, now: float) -> Part | None:
        done, self.part = self.part, None
        self.agent, self._following = self._following or self.agent, None
        self._saying, self._next, self._closed = None, None, now
        return done


class VoiceCall:
    """A call whose two sides are open."""

    def __init__(
        self,
        caller: Caller,
        talk: Talk,
        speaking: Side,
        answering: Side,
        *,
        clock: Callable[[], datetime],
        keep: KeepPart,
        go_on: Callable[[], Awaitable[None]],
        watch: Callable[[], Awaitable[None]],
        closing: Set[str],
        listeners: Listeners | None = None,
    ) -> None:
        self._listeners = listeners or Listeners()
        self._limit, self._talk = caller.limits.turns, talk
        self._speaking, self._answering = speaking, answering
        self._noise = cycle(noise_steps(caller.persona.background))
        self._keep, self._go_on, self._watch, self._closing = keep, go_on, watch, closing
        self._start, self._began = asyncio.get_running_loop().time(), clock()
        self._caller = Speaker("caller", None, self._start)
        self._agent = Speaker("agent", answering.agent or talk.agent, self._start)
        self._over: asyncio.Future[CallerEnding] = asyncio.get_running_loop().create_future()
        self._parts: asyncio.Queue[Part] = asyncio.Queue()
        self._ready, self._spoken = asyncio.Event(), asyncio.Event()
        self._turn = 0
        # Whether either side was heard.
        self._begun = False
        # The caller decided to speak, and its sound hasn't started.
        self._expected = False
        # The turn that isn't an interruption, until its sound starts, and the wish before it.
        self._unheard: tuple[str, bool] | None = None
        # What the caller heard since it was asked last, and until when.
        self._heard: list[str] = []
        # The part that the caller interrupts, and how many of its words it was told already.
        self._told: tuple[Part, int] | None = None
        self._setting, self._wants_to = caller.persona.interruptions, False
        # The answer that was interrupted last; the greeting is the first one.
        self._interrupted = 0
        self._spoke_at = self._start
        self._heard_until = self._asked_until = self._asked_at = self._start
        # The turns that Allegro heard, and the last one in which it was heard itself.
        self._said: set[int] = set()
        self._answered = 0
        # The time to each answer, with its turn, once `hold` has returned.
        self.times: list[tuple[int, TurnTiming]] = []

    @property
    def untimed(self) -> int:
        """The turns whose answer has no time, or that got none."""
        return len(self._said - {turn for turn, _ in self.times})

    async def hold(self) -> CallerEnding:
        """Until the first ending and until `keep` has every part; nothing else goes on after it."""
        works: tuple[Coroutine[Any, Any, None], ...] = (
            self._play(),
            self._decide(),
            self._listen_to_caller(),
            self._listen_to_agents(),
            self._every(PING_SECONDS, self._ping),
            self._every(WATCH_SECONDS, self._watch),
        )
        tasks = [asyncio.create_task(self._guarded(work)) for work in works]
        storing = asyncio.create_task(self._guarded(self._store()))
        try:
            await asyncio.wait({self._over})
            for task in tasks:
                task.cancel()
            self._parts.shutdown()
            # The connection has one reader at a time, and `stop` reads the last time.
            await asyncio.gather(*tasks, return_exceptions=True)
            broke = self._over.exception()
            failed = broke if isinstance(broke, Ended) else None
            if broke is None or failed and (failed.before_words or failed.reason == "time_limit"):
                self._timed(await self._answering.stop())
            if failed and not self._answering.confirmed:
                # Allegro's side failed too, so this isn't a fault of the test alone.
                failed.before_words = False
            await storing
            return await self._over
        finally:
            for task in (*tasks, storing):
                task.cancel()
            await asyncio.gather(*tasks, storing, return_exceptions=True)

    async def _guarded(self, work: Coroutine[Any, Any, None]) -> None:
        try:
            await work
        except Exception as error:
            # The text of an error can hold content, so only the kind of ending goes on.
            ended = error if isinstance(error, Ended) else Ended("failed", "conversation_broke")
            self._end(ended)

    def _end(self, ending: CallerEnding | Ended) -> None:
        """The first ending counts. It waits for nothing, so no other one can come in between."""
        if self._over.done():
            return
        if not isinstance(ending, Ended) or ending.reason == "time_limit":
            # A normal end keeps what was heard of an unfinished part.
            for side in (self._caller, self._agent):
                if part := side.end(asyncio.get_running_loop().time()):
                    self._parts.put_nowait(part)
        if isinstance(ending, Ended):
            self._over.set_exception(ending)
        else:
            self._over.set_result(ending)
        self._listeners.end(cut=isinstance(ending, Ended) and ending.state == "cancelled")

    @staticmethod
    async def _every(seconds: float, work: Callable[[], Awaitable[None]]) -> None:
        while True:
            await asyncio.sleep(seconds)
            await work()

    async def _ping(self) -> None:
        for side in (self._speaking, self._answering):
            await side.send("ping", nonce="call")

    async def _listen_to_caller(self) -> None:
        reason: TryReason = "conversation_broke"
        try:
            if await self._speaking.read() == "time_limit":
                reason = "time_limit"
        except Exception as error:
            # The text of an error can hold content, so only the kind of ending goes on.
            refused = error.reason if isinstance(error, BackendRefusal) else None
            if refused in {"caller_silent", "caller_failed"}:
                reason = cast(TryReason, refused)
        begun = self._begun or self._speaking.sound_left or self._answering.sound_left
        raise Ended("failed", reason, before_words=reason != "time_limit" and not begun)

    async def _listen_to_agents(self) -> None:
        code = await self._answering.read()
        if code not in {"inactivity", "ended_by_server", "time_limit"}:
            raise Ended("failed", "conversation_broke")
        # The runtime said goodbye itself.
        if part := self._agent.part:
            part.agent = next(iter(self._closing), part.agent)
        if code == "time_limit":
            raise Ended("failed", "time_limit")
        self._end("ended_by_agents")

    async def _play(self) -> None:
        loop = asyncio.get_running_loop()
        due = self._start
        while True:
            now = loop.time()
            if now < due:
                await asyncio.sleep(due - now)
            else:
                due = max(due, now - LATE_SECONDS)
            # The call can end during the wait, and then listeners take no more sound.
            if self._over.done():
                return
            if self._talk.left <= 0:
                raise Ended("failed", "time_limit")
            if await self._step(due):
                self._end("ended_by_agents")
            due += STEP_SECONDS

    async def _step(self, now: float) -> bool:
        """Play 20 ms of both sides; True when an agent said goodbye to its end."""
        words, voice, voice_played = self._speaking.play()
        answer, sound, sound_played = self._answering.play()
        # Only what others hear has the noise. Parts, times and turns come from the voice alone.
        noise = next(self._noise, None)
        heard = mixed(voice, noise) if noise else voice
        self._listeners.step(heard, sound)
        # Allegro doesn't hear the last words, so it can't begin an answer to them.
        silence = noise or bytes(len(voice))
        await self._answering.hear(silence if self._speaking.leaving else heard)
        if voice_played is not None:
            await self._speaking.played(voice_played)
        if sound_played is not None:
            await self._answering.played(sound_played)

        times = [value for kind, value in answer if kind == "time"]
        answer = [found for found in answer if found[0] != "time"]
        turn = self._turn + self._expected
        if part := self._caller.step(now, turn, words, voice):
            self._parts.put_nowait(part)
            self._spoken.set()
        if self._expected and self._caller.part is not None:
            self._turn, self._expected, self._unheard = turn, False, None
            self._spoke_at = self._caller.part.started
            if not self._speaking.leaving:
                self._said.add(turn)
        part = self._agent.step(now, self._turn, answer, sound, self._spoke_at)
        self._talk.agent = self._agent.agent
        self._begun = self._begun or bool(self._caller.part or self._agent.part)
        if self._agent.part is not None:
            self._answered = self._agent.part.turn
        self._timed(times)
        if part is not None:
            self._parts.put_nowait(part)
            self._heard_until = part.stopped
            if part.turn < self._turn and part.stopped > self._spoke_at:
                self._interrupted = part.turn + 1
            if text := self._untold(part):
                self._heard.append(text)
            if part.agent in self._closing:
                return True
        if self._agent.part is not None and self._unheard is not None:
            # Allegro goes on, so the caller listens to the end and then decides again.
            (dropped, self._wants_to), self._unheard = self._unheard, None
            self._expected = False
            self._caller.forget()
            await self._speaking.drop(dropped)
        if self._caller_is_next(now) or self._caller_interrupts(now):
            self._ready.set()
        return False

    def _timed(self, times: list[TurnTiming]) -> None:
        """Give each time its turn. The greeting is no answer, so it takes none."""
        for timing in times:
            # The time of an answer without a handover, or right after a remark, can come only
            # when the caller speaks again. It then belongs to the turn before, also while the
            # rest of an interrupted answer is still heard.
            current = timing.delegated and self._agent.started > self._spoke_at
            turn = self._turn if current else self._answered
            if turn in self._said and timing.total_ms is not None:
                self.times.append((turn, timing))

    def _caller_is_next(self, now: float) -> bool:
        if self._caller.part or self._agent.part or self._speaking.sound_left:
            return False
        quiet_since = max(self._caller.stopped, self._agent.stopped, self._asked_at)
        if now - quiet_since >= QUIET_SECONDS:
            return True
        answered = self._heard_until > max(self._caller.stopped, self._asked_until)
        return answered and not self._expected

    def _caller_interrupts(self, now: float) -> bool:
        part, answer = self._agent.part, self._turn + 1
        if (
            part is None
            or self._caller.part
            or self._expected
            or part.turn < self._turn
            or self._turn >= self._limit
            or part.agent in self._closing
            or (self._told and self._told[0] is part)
        ):
            return False
        long_enough = now - part.started >= INTERRUPT_SECONDS
        match self._setting:
            case "None":
                return False
            case "Once, during amounts":
                if self._interrupted or answer == 1:
                    return False
                number = any(letter.isdecimal() for letter in part.text)
                return number or (long_enough and answer >= 3)
            case "Often":
                return long_enough and answer - self._interrupted >= 2
            case _:
                return long_enough and self._wants_to

    def _untold(self, part: Part) -> str:
        """What the caller doesn't know yet of a part that it interrupted."""
        told = self._told[1] if self._told and self._told[0] is part else 0
        return "".join(part.words[told:]).strip()

    async def _decide(self) -> None:
        number = 0
        while True:
            self._ready.clear()
            await self._ready.wait()
            await self._go_on()
            number += 1
            self._spoken.clear()
            choice = await self._ask(number)
            if choice is None or choice.next == "wait":
                continue
            if choice.next != "go_on":
                self._expected = True
                if not await self._last_words():
                    continue
                self._end(choice.next)
                return
            # The caller was asked once more, so a goal that it just reached wins over the limit.
            if self._turn >= self._limit:
                self._end("turn_limit")
                return
            self._expected = True

    async def _ask(self, number: int) -> Choice | None:
        """What the caller does next; None when Allegro went on before the caller had decided."""
        heard: list[str] = []
        size = 0
        part = self._agent.part
        interrupting = part is not None and self._caller_interrupts(
            asyncio.get_running_loop().time()
        )
        if part is not None and interrupting:
            self._heard += [part.text] if part.text else []
            self._told = part, len(part.words)
        for text in reversed(self._heard[-HEARD_TEXTS:]):
            size += len(text.encode("utf-8"))
            if size > HEARD_BYTES:
                break
            heard.insert(0, text)
        self._heard, self._asked_until = [], self._heard_until
        turn = f"turn-{number}"
        self._unheard = None if interrupting else (turn, self._wants_to)
        await self._speaking.send("turn", id=turn, heard=heard, interrupting=interrupting)
        choice = await self._speaking.choices.get()
        self._asked_at = asyncio.get_running_loop().time()
        self._ready.clear()
        if not interrupting and self._unheard is None:
            return None
        self._wants_to = choice.interrupt_next
        if choice.next == "wait":
            self._unheard = None
        return choice

    async def _last_words(self) -> bool:
        """Until the caller said them, or didn't begin to; False when Allegro went on first."""
        loop = asyncio.get_running_loop()
        begin_by = loop.time() + LAST_WORDS_SECONDS
        while not self._spoken.is_set():
            if not self._expected and self._caller.part is None:
                return False
            if self._expected and not self._speaking.sound_left and loop.time() > begin_by:
                return True
            await asyncio.sleep(STEP_SECONDS)
        return True

    async def _store(self) -> None:
        """Beside the clock, so that slow storage delays neither the sound nor the end."""
        while True:
            part = await self._parts.get()
            if part.text:
                stretches = [
                    Stretch(
                        started_at=self._at(heard.started),
                        stopped_at=self._at(heard.stopped),
                        words=part.words_before(heard),
                    )
                    for heard in part.stretches
                ]
                await self._keep(part.turn, part.speaker, part.agent, part.text, stretches)

    def _at(self, moment: float) -> datetime:
        return self._began + timedelta(seconds=moment - self._start)
