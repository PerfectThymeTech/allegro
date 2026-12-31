"""Where the time of a turn went: moments in memory, turned into phases when the turn ends.

One collector belongs to one conversation. The conversation service and the endpoints report
moments; the collector logs one `test.turn` entry per turn and, for a client that asked, keeps
the content of one `turn.timing` event until `take`. It holds ids and times only, never what was
said, prompts, tool arguments or results, and does no I/O besides that log entry.

Voice positions (`end_ms`, `offset_ms`) are on the voice service's timeline. The message with the
least delay places that timeline on the runtime's clock: its start is the smallest arrival time
minus position so far.

Voice audio has no name, so a pause of `PAUSE_SECONDS` separates one line from the next. Only the
first audio of a line can start an answer. For a line that is never an answer (the greeting, a
remark, a progress update, the line after a failure, the late answer to an interrupted turn) the
collector is told that it comes, and leaves out the next line that starts.

The first sentence of an answer can be spoken while the agent still writes. Its first word is only
noted: a tool or a handover takes it back, and it counts once the agent has finished.
"""

import asyncio
import json
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

# Speech that began before the answer was handed over ends with a pause at least this long.
PAUSE_SECONDS = 0.2
MAX_PHASES = 32
MAX_BYTES = 4096
MAX_MS = 3_600_000
MAX_LOG_SECONDS = 600.0
# Far more lines than one wait can have. Older ones began before the caller's last words.
MAX_SOUNDS = 64

Reason = Literal["completed", "interrupted", "failed"]


class TurnLog(Protocol):
    def __call__(self, outcome: str, reason: str, **values: bool | float) -> None: ...


def loop_time() -> float:
    return asyncio.get_running_loop().time()


@dataclass(slots=True)
class CallerWords:
    """The caller's last words: where they ended on the timeline and when they arrived."""

    end_ms: float | None
    arrived: float

    def extend(self, end_ms: float, arrived: float) -> None:
        self.end_ms = end_ms if self.end_ms is None else max(self.end_ms, end_ms)
        self.arrived = arrived


@dataclass(slots=True)
class PossibleAnswer:
    """Audible speech that could be the answer to caller words."""

    received: float
    sent: float | None = None


@dataclass(slots=True)
class ToolCall:
    tool_id: str
    started: float
    ended: float
    completed: bool


@dataclass(slots=True)
class AgentRun:
    agent_id: str
    started: float
    tools: list[ToolCall] = field(default_factory=list)


@dataclass(slots=True)
class Turn:
    task_id: str | None = None
    delegated: bool = True
    interrupted: bool = False
    estimated: bool = False
    started: float = 0.0
    accepted: float | None = None
    # Voice: when the answer went to the voice service, or an undelegated answer came from it.
    handed_over: float | None = None
    ended: float | None = None
    runs: list[AgentRun] = field(default_factory=list)
    handovers: list[dict[str, str]] = field(default_factory=list)
    steps: int = 0
    allowed: float = 0.0
    # Voice: when the agent had finished the answer.
    written: float | None = None
    # Voice: the first sentence went out before that; the rest went out, how long it had waited
    # since it was written, and its words were heard; the longest silence before that.
    early: bool = False
    rest: bool = False
    rest_wait: float | None = None
    begun: bool = False
    pause: float | None = None
    # Text: the first text of the step in progress.
    reply: float | None = None
    # Voice: the delegation's position and the caller's words up to it.
    offset_ms: float = -1.0
    caller: CallerWords | None = None
    # Voice: the answer's first audible frame, and the first one after the handover if speech
    # was still playing.
    first: float | None = None
    playing: PossibleAnswer | None = None
    # Voice: speech between the caller's words and the delegation, with those words.
    remark: tuple[PossibleAnswer, CallerWords] | None = None


class TurnTiming:
    def __init__(
        self,
        mode: Literal["text", "speech"],
        *,
        log: TurnLog,
        allowed: tuple[float, int] = (0, 0),
        timed: Callable[[int, bool], None] | None = None,
    ) -> None:
        self.mode, self._log = mode, log
        # Receives the wait and whether it's estimated, for each completed turn.
        self._timed = timed
        self.clock: Callable[[], float] = loop_time
        # Whether the client asked for `turn.timing` events.
        self.asked = False
        # The limits in force: seconds and model steps of one work item.
        self._allowed = allowed
        self._events: list[dict[str, Any]] = []
        self._turn: Turn | None = None
        self._closed = False
        self._generation: int | None = None
        self._origin: float | None = None
        # Words that began by here belong to a turn that has already ended.
        self._ended_ms = -1.0
        self._caller: CallerWords | None = None
        self._answer: PossibleAnswer | None = None
        # Audible speech that began while no caller words were waiting: words can arrive after it.
        self._speech: PossibleAnswer | None = None
        # The next line isn't an answer: it starts after a pause or with the next audible frame.
        self._other_line: Literal["after_pause", "next_audio"] | None = None
        # Interrupted turns: only their answers can still come late.
        self._interrupted: set[str] = set()
        self._audible_at = float("-inf")
        # Every line that started, a remark too: the first one that is sent after the caller
        # stopped is the first sound of the turn.
        self._sounds: deque[PossibleAnswer] = deque(maxlen=MAX_SOUNDS)

    def take(self) -> list[dict[str, Any]]:
        """The content of the events due now, oldest first."""
        events, self._events = self._events, []
        return events

    # Work, for both kinds of turn. A turn that has ended ignores its remaining moments.

    def _current(self, task_id: str) -> Turn | None:
        turn = self._turn
        return turn if turn is not None and turn.task_id == task_id else None

    def step(self, task_id: str, agent_id: str) -> None:
        """A model step of this agent starts; steps in a row by one agent form one run."""
        turn = self._current(task_id)
        if turn is None:
            return
        turn.reply = None
        if not turn.runs or turn.runs[-1].agent_id != agent_id:
            turn.runs.append(AgentRun(agent_id, self.clock()))

    def tool(self, task_id: str, tool_id: str, started: float, *, completed: bool) -> None:
        turn = self._current(task_id)
        if turn is not None and turn.runs:
            turn.runs[-1].tools.append(ToolCall(tool_id, started, self.clock(), completed))

    def handover(self, task_id: str, source: str, destination: str, result: str) -> None:
        turn = self._current(task_id)
        if turn is not None:
            turn.handovers.append({"from": source, "to": destination, "result": result})

    def used(self, task_id: str, steps: int) -> None:
        turn = self._current(task_id)
        if turn is not None:
            turn.steps = steps

    def failed(self, task_id: str | None = None) -> None:
        """This work item failed, or the newest one did before it ran."""
        turn = self._turn if task_id is None else self._current(task_id)
        if turn is not None and not (turn.early and self._answered(turn)):
            self._end(turn, "failed")

    # Text.

    def text_received(self, at: float) -> None:
        """An admitted request with a message is a turn that began when the request arrived."""
        self._turn = Turn(started=at, allowed=self._allowed[0])

    def accepted(self, task_id: str, allowed: float | None = None) -> None:
        if self._turn is not None:
            self._turn.task_id, self._turn.accepted = task_id, self.clock()
            if allowed is not None:
                self._turn.allowed = allowed

    def reply(self, task_id: str) -> None:
        turn = self._current(task_id)
        if turn is not None and turn.reply is None:
            turn.reply = self.clock()

    def completed(self, task_id: str) -> None:
        turn = self._current(task_id)
        if turn is not None:
            turn.ended = self.clock()
            self._end(turn, "completed")

    # Voice.

    def _place(self, generation: int, position_ms: float, arrived: float) -> None:
        if generation != self._generation:
            # A new voice connection has its own timeline; older positions mean nothing on it.
            self._generation, self._origin, self._ended_ms = generation, None, -1.0
            self._audible_at = float("-inf")
            turn = self._turn
            for words in (self._caller, turn.caller if turn is not None else None):
                if words is not None:
                    words.end_ms = None
            if turn is not None:
                turn.offset_ms, turn.remark = -1.0, None
        origin = arrived - position_ms / 1000
        self._origin = origin if self._origin is None else min(self._origin, origin)

    def _after(self, start_ms: float, answer: PossibleAnswer) -> bool:
        """Whether words that begin here were spoken after this speech began."""
        return self._origin is not None and self._origin + start_ms / 1000 > answer.received

    def caller_words(self, start_ms: float, end_ms: float, *, generation: int) -> None:
        """Words the runtime accepted as caller speech, sorted by position, not by arrival."""
        if self._closed:
            return
        now = self.clock()
        self._place(generation, end_ms, now)
        if start_ms <= self._ended_ms:
            return
        turn = self._turn
        if turn is not None and start_ms <= turn.offset_ms:
            if turn.remark is not None and self._after(start_ms, turn.remark[0]):
                (answer, words), turn.remark, turn.caller = turn.remark, None, None
                self._undelegated(answer, words)
            if turn.caller is None:
                turn.caller = CallerWords(end_ms, now)
            else:
                turn.caller.extend(end_ms, now)
            return
        if turn is not None:
            self._interrupt(turn)
        elif self._answer is None and self._caller is None and self._speech is not None:
            if not self._after(start_ms, self._speech):
                self._answer = self._speech
        self._speech = None
        if self._answer is not None and self._after(start_ms, self._answer):
            answer, self._answer = self._answer, None
            if self._caller is not None:
                self._undelegated(answer, self._caller)
                self._caller = None
        if self._caller is None:
            self._caller = CallerWords(end_ms, now)
        else:
            self._caller.extend(end_ms, now)

    def delegated(
        self,
        task_id: str,
        *,
        offset_ms: float,
        arrived: float,
        generation: int,
        allowed: float | None = None,
    ) -> None:
        """The runtime accepted a delegation from the voice service."""
        if self._closed:
            return
        self._place(generation, offset_ms, arrived)
        if self._turn is not None:
            self._interrupt(self._turn)
        # A new delegation can cancel an interrupted answer, but not a sent fallback line.
        if self._other_line == "after_pause":
            self._other_line = None
        turn = Turn(
            task_id=task_id,
            accepted=self.clock(),
            offset_ms=offset_ms,
            caller=self._caller,
            allowed=self._allowed[0] if allowed is None else allowed,
        )
        if self._answer is not None and self._caller is not None:
            # A remark such as "one moment", unless words spoken after it still arrive.
            words = CallerWords(self._caller.end_ms, self._caller.arrived)
            turn.remark = self._answer, words
        self._turn, self._caller, self._answer, self._speech = turn, None, None, None

    def written(self, task_id: str) -> None:
        """The agent has finished the answer."""
        turn = self._current(task_id)
        if turn is not None:
            turn.written = self.clock()

    def taken_back(self, task_id: str) -> None:
        """A tool or a handover follows the first sentence, so it wasn't the answer."""
        turn = self._current(task_id)
        if turn is not None and turn.early:
            turn.early = False
            turn.handed_over = turn.first = turn.ended = turn.playing = None

    def handed_over(self, task_id: str, *, early: bool = False, fallback: bool = False) -> None:
        """A part of an answer or the fixed failure line goes to the voice service. `early` marks
        the first sentence of an answer that the agent still writes."""
        turn = self._current(task_id)
        if fallback:
            # It can follow other speech without a pause.
            self._other_line = "next_audio"
        elif turn is None:
            # Later parts of an answer that was heard follow it and hide nothing.
            if task_id in self._interrupted:
                self.other_line()
        elif turn.handed_over is None:
            turn.handed_over, turn.early = self.clock(), early
            # A remark that is still unspoken gives way to the answer.
            if self._other_line == "after_pause":
                self._other_line = None
        elif turn.early and not early:
            if not turn.rest and turn.written is not None:
                turn.rest_wait = self.clock() - turn.written
            turn.rest = True

    def rest_begun(self, task_id: str) -> None:
        """Words of the rest were heard. They can arrive before their sound, so the turn ends with
        the next one."""
        turn = self._current(task_id)
        if turn is not None and turn.rest:
            turn.begun = True

    def other_line(self) -> None:
        """The voice service gets a line that answers nothing: greeting, remark or update."""
        if self._other_line is None:
            self._other_line = "after_pause"

    def audio_received(self) -> float:
        """An audible frame came from the voice service; its time identifies it in `audio_sent`."""
        now = self.clock()
        silence = now - self._audible_at
        paused = silence >= PAUSE_SECONDS
        self._audible_at = now
        turn = self._turn
        if self._closed:
            return now
        if paused:
            self._sounds.append(PossibleAnswer(now))
        if self._other_line == "next_audio" or (self._other_line is not None and paused):
            self._other_line = None
        elif turn is not None:
            if turn.rest and (turn.first is not None or turn.playing is not None):
                if paused:
                    # A shorter one can be a breath inside the first sentence.
                    turn.pause = max(turn.pause or 0.0, silence)
                if turn.begun:
                    self._answered(turn)
            elif turn.handed_over is not None and turn.first is None:
                if paused:
                    turn.first = now
                elif turn.playing is None:
                    turn.playing = PossibleAnswer(now)
        elif paused:
            if self._caller is None:
                self._speech = PossibleAnswer(now)
            elif self._answer is None:
                self._answer = PossibleAnswer(now)
        return now

    def audio_sent(self, received: float) -> None:
        """The audible frame that arrived at `received` goes to the client."""
        turn = self._turn
        heard = [self._answer, self._speech, *self._sounds]
        if turn is not None:
            heard += [turn.playing, turn.remark[0] if turn.remark is not None else None]
        for speech in heard:
            if speech is not None and speech.received == received and speech.sent is None:
                speech.sent = self.clock()
        if turn is not None and turn.first == received:
            turn.ended = self.clock()
            if not turn.early or turn.begun:
                self._answered(turn)

    def _answered(self, turn: Turn) -> bool:
        """Complete a turn whose answer was written and heard. If the answer followed other speech
        without a pause, its start is an estimate."""
        if turn.early and turn.written is None:
            return False
        if turn.ended is None:
            if turn.first is not None or turn.playing is None or turn.playing.sent is None:
                return False
            turn.ended, turn.estimated = turn.playing.sent, True
        self._end(turn, "completed")
        return True

    def _interrupt(self, turn: Turn) -> None:
        if self._answered(turn):
            return
        turn.interrupted = True
        if turn.task_id is not None:
            self._interrupted.add(turn.task_id)
        self._end(turn, "interrupted")
        if turn.handed_over is not None and turn.first is None:
            self.other_line()

    def _undelegated(self, answer: PossibleAnswer, words: CallerWords) -> None:
        """The voice service answered these words itself."""
        turn = Turn(delegated=False, caller=words, allowed=self._allowed[0])
        turn.handed_over, turn.ended = answer.received, answer.sent
        turn.interrupted = answer.sent is None
        self._report(turn, "interrupted" if turn.interrupted else "completed")

    def finish(self) -> None:
        """The goodbye begins or the conversation ends. Later moments don't count."""
        if self._closed:
            return
        self._closed = True
        turn, answer = self._turn, self._answer
        if turn is not None:
            if not self._answered(turn):
                self._end(turn, "failed")
        elif answer is not None and self._caller is not None:
            if answer.sent is not None:
                self._undelegated(answer, self._caller)
        self._caller = self._answer = self._speech = None
        self._sounds.clear()

    # Reporting.

    def _end(self, turn: Turn, reason: Reason) -> None:
        self._turn = None
        if reason != "completed":
            # A first sentence that was heard isn't an answer; the time runs until now.
            turn.ended = None
        self._ended_ms = max(self._ended_ms, turn.offset_ms)
        self._report(turn, reason)

    def _start(self, turn: Turn, end: float) -> None:
        """Set when a voice turn starts: caller stops, but never after "end of turn" ends."""
        known = turn.handed_over if turn.accepted is None else turn.accepted
        limit = end if known is None else known
        words = turn.caller
        if words is not None and words.end_ms is not None and self._origin is not None:
            turn.started = self._origin + words.end_ms / 1000
        else:
            turn.estimated = True
            turn.started = limit if turn.delegated or words is None else words.arrived
        if turn.started > limit:
            turn.started, turn.estimated = limit, True

    def _first_sound(self, turn: Turn, end: float) -> float:
        """When the caller heard something first, which is the answer if nothing came before it."""
        sent = [sound.sent for sound in self._sounds if sound.sent is not None]
        # Sounds after this turn can already belong to the next one.
        self._sounds = deque(
            (sound for sound in self._sounds if sound.received > end), maxlen=MAX_SOUNDS
        )
        return min((moment for moment in sent if turn.started <= moment <= end), default=end)

    def _report(self, turn: Turn, reason: Reason) -> None:
        end = self.clock() if turn.ended is None else turn.ended
        if self.mode == "speech":
            self._start(turn, end)

        def at(moment: float) -> int:
            # Rounded before durations are computed, so the phases add up exactly.
            return min(MAX_MS, max(0, round((moment - turn.started) * 1000)))

        def phase(
            kind: str, start: float, stop: float, name: str | None = None, ok: bool | None = None
        ) -> dict[str, Any]:
            begin = at(start)
            return {
                "kind": kind,
                "id": name,
                "startMs": begin,
                "durationMs": max(0, at(stop) - begin),
                "ok": ok,
            }

        phases: list[dict[str, Any]] = []
        accepted = end if turn.accepted is None else turn.accepted
        done = reason == "completed"
        if self.mode == "text":
            answered = end if turn.reply is None else turn.reply
            phases.append(phase("received", turn.started, accepted))
            if turn.accepted is not None:
                first = turn.runs[0].started if turn.runs else answered
                phases.append(phase("delegated", accepted, first))
            answer = phase("reply", answered, end)
        else:
            answered = end if turn.handed_over is None else turn.handed_over
            phases.append(
                phase("end_of_turn", turn.started, accepted if turn.delegated else answered)
            )
            if turn.delegated:
                phases.append(phase("agents", accepted, answered))
            answer = phase("speech_starts", answered, end)
        start_ms = phases[0]["durationMs"]
        if self.mode == "text" and len(phases) == 2:
            start_ms += phases[1]["durationMs"]
        stops = [run.started for run in turn.runs[1:]] + [answered]
        for run, stop in zip(turn.runs, stops, strict=False):
            phases.append(phase("agent", run.started, stop, run.agent_id))
            phases.extend(
                phase("tool", call.started, min(call.ended, stop), call.tool_id, call.completed)
                for call in run.tools
            )
        if done:
            phases.append(answer)
        total, used = at(end), max(0, at(answered if self.mode == "speech" else end) - at(accepted))
        answer_ms = answer["durationMs"]
        agents_ms = max(0, total - start_ms - answer_ms) if turn.delegated else 0

        def seconds(milliseconds: int) -> float:
            return min(MAX_LOG_SECONDS, milliseconds / 1000)

        fields: dict[str, bool | float] = {
            "handover": any(handover["result"] == "applied" for handover in turn.handovers)
        }
        if self.mode == "speech":
            fields["early"] = turn.early
            if turn.written is not None:
                fields["written_seconds"] = seconds(at(turn.written))
            if turn.rest_wait is not None:
                fields["rest_wait_seconds"] = seconds(round(turn.rest_wait * 1000))
            if turn.pause is not None:
                fields["pause_seconds"] = seconds(round(turn.pause * 1000))
        self._log(
            "failure" if reason == "failed" else "success",
            reason,
            turn_seconds=seconds(total),
            delegated=turn.delegated,
            estimated=turn.estimated,
            start_seconds=seconds(start_ms),
            agents_seconds=seconds(agents_ms),
            answer_seconds=seconds(answer_ms),
            **fields,
        )
        if self._timed and reason == "completed":
            self._timed(total, turn.estimated)
        spoken: dict[str, int | None] = {}
        if self.mode == "speech":
            heard = at(self._first_sound(turn, end)) if done else None
            spoken = {"firstSoundMs": heard}
        if not self.asked or reason == "failed":
            return
        self._events.append(
            bounded(
                {
                    "mode": self.mode,
                    "messageId": turn.task_id if self.mode == "text" else None,
                    "delegated": turn.delegated,
                    "interrupted": turn.interrupted,
                    "estimated": turn.estimated,
                    "truncated": False,
                    "totalMs": None if turn.interrupted else total,
                    **spoken,
                    "phases": phases,
                    "handovers": turn.handovers,
                    "limits": {
                        "usedMs": used if turn.delegated else 0,
                        "allowedMs": min(MAX_MS, max(0, round(turn.allowed * 1000))),
                        "usedSteps": turn.steps,
                        "allowedSteps": self._allowed[1],
                    },
                }
            )
        )


def bounded(timing: dict[str, Any]) -> dict[str, Any]:
    """Drop the last tool calls, then the last handovers, until the event fits its limits."""
    phases, handovers = timing["phases"], timing["handovers"]
    while (
        len(phases) > MAX_PHASES
        or len(json.dumps(timing, separators=(",", ":")).encode()) > MAX_BYTES
    ):
        tools = [index for index, phase in enumerate(phases) if phase["kind"] == "tool"]
        if tools:
            del phases[tools[-1]]
        elif handovers:
            handovers.pop()
        else:
            break
        timing["truncated"] = True
    return timing
