"""Formats, states and limits of evaluation runs, their items and the stored answers.

A run holds the state of all its items, so every change is one write and its counts always match.
Items name the case or the simulated caller they belong to, but hold none of its text.
"""

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import timedelta
from itertools import pairwise
from typing import Annotated, Any, Final, Literal, Self

from pydantic import (
    AliasChoices,
    AwareDatetime,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel

from management_app.models.answer_limits import AnswerLimits
from management_app.models.capabilities import ConfigurationModel, Identifier
from management_app.models.recording import RecordingId, RunId
from management_app.models.test_session import Milliseconds
from management_app.targets import MIN_ANSWERS, MIN_VOICE_TURNS

RunState = Literal["waiting", "active", "finished", "cancelled", "stopped"]
RunReason = Literal["revision_changed", "no_item_started", "copy_expired"]
ItemState = Literal["waiting", "running", "finished", "failed", "cancelled"]
ItemReason = Literal["refused", "conversation_broke", "time_limit", "interrupted", "not_stored"]
# The page that a run belongs to. Only Quality runs count for the gate.
RunPurpose = Literal["quality", "single"]
TryReason = ItemReason | Literal["caller_failed", "caller_silent"]
CallerEnding = Literal["goal_reached", "gave_up", "turn_limit", "minute_limit", "ended_by_agents"]

# One active run and five that wait.
OPEN_RUNS: Final = 6
RUN_ITEMS: Final = 200
RUNNING_ITEMS: Final = 3
# The calls of a run decide how long it takes.
RUN_CALLS: Final = 20
# The most calls that a run holds at the same time. Stored runs can have more after it changed.
CALLS_AT_ONCE: Final = 2
# The times that a call keeps; a turn can have more than one answer.
MAX_ANSWERS: Final = 100
LISTED_RUNS: Final = 50
ITEM_TIME: Final = timedelta(minutes=10)
NO_START_TIME: Final = timedelta(minutes=60)

COPY_ID: Final = re.compile(r"test-copy-[0-9a-f]{32}")

UserId = Annotated[str, StringConstraints(min_length=1, max_length=256)]
UserName = Annotated[str, StringConstraints(max_length=256)]
Count = Annotated[int, Field(ge=0)]


class Stored(ConfigurationModel):
    model_config = ConfigDict(alias_generator=to_camel)


DatasetId = Annotated[str, StringConstraints(pattern=r"^dataset-[0-9a-f]{32}$")]


class DatasetRef(Stored):
    id: DatasetId
    version: int = Field(ge=1)


class JudgeRef(Stored):
    id: Annotated[str, StringConstraints(pattern=r"^judge-[0-9a-f]{32}$")]
    version: int = Field(ge=1)


class CallerRef(Stored):
    id: Annotated[str, StringConstraints(pattern=r"^caller-[0-9a-f]{32}$")]
    version: int = Field(ge=1)


class RunCaller(CallerRef):
    """A simulated caller of a run, with its judges when the run started."""

    name: str = Field(max_length=256)
    judges: list[JudgeRef] = Field(max_length=50)


class LiveRevision(Stored):
    id: Identifier
    number: int = Field(ge=1)


class RunTool(Stored):
    """A read-only action, by its name for the model and by the one for people."""

    name: Annotated[str, StringConstraints(pattern=r"^public_[0-9a-f]{32}$")]
    label: str = Field(repr=False)


class RunAgent(Stored):
    id: Identifier
    name: str = Field(repr=False)
    role: str
    tools: list[RunTool]


class RunDraft(Stored):
    """The frozen copy that a run tests, with what its scores still need once it is deleted."""

    fingerprint: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    expires_at: AwareDatetime
    agents: list[RunAgent] = Field(repr=False)


class RunItem(Stored):
    """One case; `position` counts within the run and `case` within the dataset, from 0."""

    position: Count
    dataset_id: str
    dataset_version: int = Field(ge=1)
    case: Count
    state: ItemState = "waiting"
    reason: ItemReason | None = None
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    caller: str | None = None
    conversation_id: str | None = None


class AnswerTime(Stored):
    """How long the caller waited for one answer, after their last word of a turn."""

    turn: int = Field(ge=1, le=50)
    answer_ms: Milliseconds
    # Until the first sound, a remark or the answer; None if the runtime doesn't tell it.
    first_sound_ms: Milliseconds | None = None
    # At least one handover of the turn was applied.
    handover: bool
    # The runtime didn't know exactly when the caller stopped.
    estimated: bool

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.first_sound_ms is not None and self.first_sound_ms > self.answer_ms:
            raise ValueError("invalid_answer_time")
        return self


Answers = Annotated[list[AnswerTime], Field(max_length=MAX_ANSWERS)]


class Timed(Stored):
    """A conversation with the times to its answers, once it has ended and only for a call.

    One from before these times has none, and keeps its form.
    """

    answers: Answers | None = Field(default=None, exclude_if=lambda value: value is None)
    # The turns whose answer has no time, or that got none.
    untimed: Annotated[int, Field(ge=0, le=50)] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def check_answers(self) -> Self:
        timed = self.answers is not None
        call = getattr(self, "channel", None) == "voice" and getattr(self, "ended_at", None)
        if timed != (self.untimed is not None) or (timed and not call):
            raise ValueError("invalid_answer_times")
        return self


class CallerItem(Timed):
    """One conversation of a simulated caller; `caller` is the technical caller, as for a case."""

    position: Count
    simulated_caller: CallerRef
    state: ItemState = "waiting"
    reason: TryReason | None = None
    ending: CallerEnding | None = None
    # How many messages are stored, set at the end.
    messages: Count = 0
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    caller: str | None = None
    conversation_id: str | None = None
    # Left out for a written conversation, so that those stored before keep their form.
    channel: Literal["voice"] | None = Field(default=None, exclude_if=lambda value: value is None)
    recording: RecordingId | None = Field(default=None, exclude_if=lambda value: value is None)
    # The caller's side failed before the first word, so the call gets or had a second start.
    started_twice: bool = Field(default=False, exclude_if=lambda value: not value)


class Counts(Stored):
    waiting: Count
    running: Count
    finished: Count
    failed: Count
    cancelled: Count

    @classmethod
    def of(cls, items: Sequence[RunItem | CallerItem | TryItem]) -> Self:
        found = Counter(item.state for item in items)
        return cls(**{state: found[state] for state in cls.model_fields})  # type: ignore[index]


class RunInfo(Stored):
    """What a list of runs shows. It has the starter's name, but nobody's ID."""

    number: int = Field(ge=1)
    state: RunState
    reason: RunReason | None = None
    revision_id: Identifier
    revision_number: int = Field(ge=1)
    datasets: list[DatasetRef] = Field(max_length=RUN_ITEMS)
    started_at: AwareDatetime
    started_by_name: UserName = Field(repr=False)
    active_at: AwareDatetime | None = None
    cancelled_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    counts: Counts


class RunDetails(RunInfo):
    items: list[RunItem | CallerItem] = Field(min_length=1, max_length=RUN_ITEMS)
    # How many calls its starter chose to hold at the same time. Runs without it held one.
    calls_at_once: int | None = Field(default=None, ge=1, exclude_if=lambda value: value is None)


class AnswerGroup(Stored):
    """The times to the answers of a run, either with a handover or without one."""

    count: Count
    # Half and 90 % of the answers keep these times; None with too few answers.
    half_ms: Milliseconds | None = Field(default=None, exclude_if=lambda value: value is None)
    most_ms: Milliseconds | None = Field(default=None, exclude_if=lambda value: value is None)
    # The position of the conversation with the slowest answer.
    slowest: Count | None = Field(default=None, exclude_if=lambda value: value is None)
    slowest_ms: Milliseconds | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def check_values(self) -> Self:
        shares = [value for value in (self.half_ms, self.most_ms) if value is not None]
        slowest = [value for value in (self.slowest, self.slowest_ms) if value is not None]
        if (
            len(shares) != (2 if self.count >= MIN_ANSWERS else 0)
            or len(slowest) != (2 if self.count else 0)
            or shares + slowest[1:] != sorted(shares + slowest[1:])
        ):
            raise ValueError("invalid_run_figures")
        return self


class RunAnswers(Stored):
    """The times to the answers of all finished calls of a run."""

    handover: AnswerGroup
    direct: AnswerGroup
    # Turns that Allegro heard, but whose answer has no time.
    untimed: Count
    # Answers for which the end of the caller's words was only estimated.
    estimated: Count

    @model_validator(mode="after")
    def check_estimated(self) -> Self:
        if self.estimated > self.handover.count + self.direct.count:
            raise ValueError("invalid_run_figures")
        return self


class RunFigures(Stored):
    """What later runs are compared with, so that nobody reads the conversations again."""

    # As the page shows it; None if no conversation counts.
    pass_rate: int | None = Field(ge=0, le=100)
    # 95 % of the voice turns are faster; None with too few of them.
    response_ms: Count | None
    voice_turns: Count
    # Left out for a run from before the time to the answer, or without calls.
    answers: RunAnswers | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def check_turns(self) -> Self:
        if (self.response_ms is not None) != (self.voice_turns >= MIN_VOICE_TURNS):
            raise ValueError("invalid_run_figures")
        return self


class Run(RunDetails):
    id: str
    record_type: Literal["evaluation-run-v1"] = "evaluation-run-v1"
    started_by: UserId = Field(repr=False)
    cancelled_by: UserId | None = Field(default=None, repr=False)
    last_item_started_at: AwareDatetime | None = None
    # The run has ended and both of its audit records are stored.
    settled: bool = False
    # Left out when the run has none, so that runs stored before keep their form.
    callers: list[RunCaller] | None = Field(
        default=None, min_length=1, max_length=RUN_ITEMS, exclude_if=lambda value: value is None
    )
    # Every judge of datasets when the run started. Cases of a run without this field aren't scored.
    judges: list[JudgeRef] | None = Field(
        default=None, min_length=1, max_length=50, exclude_if=lambda value: value is None
    )
    # `quality` for everything on the Quality page, `single` for one case of a dataset. Older
    # Quality runs were stored with `quality: true` instead.
    purpose: RunPurpose | None = Field(
        default=None,
        validation_alias=AliasChoices("purpose", "quality"),
        exclude_if=lambda value: value is None,
    )
    # Only its starter reads a run on a draft. `revision_id` is the ID of the copy then.
    draft: RunDraft | None = Field(default=None, exclude_if=lambda value: value is None)
    # Every result exists.
    judged_at: AwareDatetime | None = Field(default=None, exclude_if=lambda value: value is None)
    figures: RunFigures | None = Field(default=None, exclude_if=lambda value: value is None)
    # The ID that its recordings share, only if whoever started this run chose to record its calls.
    recordings: RunId | None = Field(default=None, exclude_if=lambda value: value is None)
    # The limits for the time to the answer at the start, only for a Quality run with calls.
    limits: AnswerLimits | None = Field(default=None, exclude_if=lambda value: value is None)

    @field_validator("purpose", mode="before")
    @classmethod
    def read_old_mark(cls, stored: Any) -> Any:
        return "quality" if stored is True else stored

    @property
    def quality(self) -> bool:
        return self.purpose == "quality"

    @model_validator(mode="after")
    def check_stored(self) -> Self:
        if self.id != f"run-{self.number}":
            raise ValueError("invalid_run_id")
        if [item.position for item in self.items] != list(range(len(self.items))):
            raise ValueError("invalid_item_positions")
        if self.counts != Counts.of(self.items):
            raise ValueError("invalid_run_counts")
        if (self.reason is not None) != (self.state == "stopped"):
            raise ValueError("invalid_run_reason")
        if any((item.reason is not None) != (item.state == "failed") for item in self.items):
            raise ValueError("invalid_item_reason")
        if self.ended_at is not None and (
            self.state in {"waiting", "active"} or self.counts.waiting or self.counts.running
        ):
            raise ValueError("invalid_run_end")
        if self.judged_at is not None and (
            (self.judges is None and self.callers is None) or self.ended_at is None
        ):
            raise ValueError("invalid_run_judging")
        if self.figures is not None and (
            not self.quality or self.state != "finished" or self.judged_at is None
        ):
            raise ValueError("invalid_run_figures")
        if not self.datasets and self.callers is None:
            raise ValueError("invalid_run_parts")
        if (self.draft is not None) != bool(COPY_ID.fullmatch(self.revision_id)) or (
            self.draft is not None and self.purpose is None
        ):
            raise ValueError("invalid_run_draft")
        if self.purpose == "single" and (
            len(self.items) != 1 or len(self.datasets) != 1 or self.callers is not None
        ):
            raise ValueError("invalid_single_run")
        callers = {(caller.id, caller.version) for caller in self.callers or []}
        for item in self.items:
            if isinstance(item, CallerItem):
                if (item.simulated_caller.id, item.simulated_caller.version) not in callers:
                    raise ValueError("invalid_item_caller")
                if (item.ending is not None) != (item.state == "finished"):
                    raise ValueError("invalid_ending")
                check_recording(item.recording, self.recordings if item.channel else None)
        calls = self.quality and any(
            isinstance(item, CallerItem) and item.channel for item in self.items
        )
        if self.recordings is not None and not calls:
            raise ValueError("invalid_recordings")
        if self.limits is not None and not calls:
            raise ValueError("invalid_run_limits")
        if self.calls_at_once is not None and not calls:
            raise ValueError("invalid_calls_at_once")
        return self

    def judges_of(self, item: RunItem | CallerItem) -> list[JudgeRef]:
        """The judges that score this conversation."""
        if isinstance(item, CallerItem):
            wanted = item.simulated_caller.id
            return next(caller.judges for caller in self.callers or [] if caller.id == wanted)
        return self.judges or []

    def changed(self, **fields: Any) -> Run:
        """The checked run after a change, with counts that match its items."""
        values = {name: getattr(self, name) for name in type(self).model_fields} | fields
        return type(self)(**values | {"counts": Counts.of(values["items"])})


class Answer(Stored):
    """What the assistant said in one turn; turn 0 is the greeting. It's only ever created."""

    record_type: Literal["evaluation-answer-v1"] = "evaluation-answer-v1"
    run: int = Field(ge=1)
    item: Count
    turn: Count
    at: AwareDatetime
    texts: list[str] = Field(repr=False)


def check_recording(recording: str | None, recordings: str | None) -> None:
    """A result only names a recording of its own call or run."""
    if recording is not None and (
        recordings is None or not recording.startswith(f"r_{recordings}_")
    ):
        raise ValueError("invalid_recording")


class TryItem(Timed):
    """The conversation of a simulated caller; `caller` is the technical caller, as in a run."""

    position: Literal[0] = 0
    simulated_caller: CallerRef
    state: Literal["running", "finished", "failed", "cancelled"] = "running"
    reason: TryReason | None = None
    ending: CallerEnding | None = None
    messages: Count = 0
    started_at: AwareDatetime
    ended_at: AwareDatetime | None = None
    caller: str
    conversation_id: str | None = None
    # Left out for a written conversation, so that those stored before keep their form.
    channel: Literal["voice"] | None = Field(default=None, exclude_if=lambda value: value is None)
    recording: RecordingId | None = Field(default=None, exclude_if=lambda value: value is None)


class CallerTry(Stored):
    """One conversation of a simulated caller: a run with one item and its own kind of ID."""

    id: str
    record_type: Literal["evaluation-try-v1"] = "evaluation-try-v1"
    number: int = Field(ge=1)
    state: Literal["active", "finished", "cancelled", "stopped"] = "active"
    reason: Literal["revision_changed"] | None = None
    revision_id: Identifier
    revision_number: int = Field(ge=1)
    datasets: list[DatasetRef] = Field(default_factory=list, max_length=0)
    started_at: AwareDatetime
    started_by: UserId = Field(repr=False)
    started_by_name: UserName = Field(repr=False)
    active_at: AwareDatetime
    cancelled_at: AwareDatetime | None = None
    cancelled_by: UserId | None = Field(default=None, repr=False)
    ended_at: AwareDatetime | None = None
    counts: Counts
    items: list[TryItem] = Field(min_length=1, max_length=1)
    # The ID of its recordings, only if whoever started this call chose to record it.
    recordings: RunId | None = Field(default=None, exclude_if=lambda value: value is None)
    # The try has ended and both of its audit records are stored.
    settled: bool = False

    @property
    def item(self) -> TryItem:
        return self.items[0]

    @model_validator(mode="after")
    def check_stored(self) -> Self:
        if self.id != f"try-{self.number}":
            raise ValueError("invalid_try_id")
        if self.counts != Counts.of(self.items):
            raise ValueError("invalid_try_counts")
        if (self.reason is not None) != (self.state == "stopped"):
            raise ValueError("invalid_try_reason")
        item = self.item
        if (item.ending is not None) != (item.state == "finished"):
            raise ValueError("invalid_ending")
        if (item.reason is not None) != (item.state == "failed"):
            raise ValueError("invalid_item_reason")
        running = [item.state == "running", self.state == "active", self.ended_at is None]
        if len(set(running)) != 1:
            raise ValueError("invalid_try_end")
        if self.recordings is not None and item.channel != "voice":
            raise ValueError("invalid_recordings")
        check_recording(item.recording, self.recordings)
        return self

    def changed(self, **fields: Any) -> CallerTry:
        """The checked try after a change of the try or, by `item`, of its conversation."""
        items = [self.item.model_copy(update=fields.pop("item", {}))]
        values = {name: getattr(self, name) for name in type(self).model_fields}
        return type(self)(**values | {"items": items, "counts": Counts.of(items)} | fields)


class Stretch(Stored):
    """From when until when a side was heard, and how many words of its part came before."""

    started_at: AwareDatetime
    stopped_at: AwareDatetime
    words: Count


class Message(Stored):
    """One message of a simulated conversation; `turn` 0 is the greeting. It's only ever created."""

    record_type: Literal["evaluation-message-v1"] = "evaluation-message-v1"
    run: int = Field(ge=1)
    item: Count = 0
    position: Count
    turn: Count
    speaker: Literal["caller", "agent"]
    agent_name: str | None = None
    text: str = Field(repr=False)
    at: AwareDatetime
    # When this side started and stopped to speak; only in a call.
    started_at: AwareDatetime | None = Field(default=None, exclude_if=lambda value: value is None)
    stopped_at: AwareDatetime | None = Field(default=None, exclude_if=lambda value: value is None)
    # The part without its pauses. Calls from before the turn-taking check have none.
    stretches: list[Stretch] | None = Field(
        default=None, min_length=1, max_length=3000, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def check_stretches(self) -> Self:
        if self.stretches is None:
            return self
        times = [at for part in self.stretches for at in (part.started_at, part.stopped_at)]
        words = [*(part.words for part in self.stretches), len(self.text.split())]
        if (times[0], times[-1], words[0]) != (self.started_at, self.stopped_at, 0):
            raise ValueError("invalid_stretches")
        if any(later <= earlier for earlier, later in pairwise(times)) or words != sorted(words):
            raise ValueError("invalid_stretches")
        return self

    @model_validator(mode="after")
    def check_times(self) -> Self:
        if self.started_at is None and self.stopped_at is None:
            return self
        if self.started_at is None or self.stopped_at is None:
            raise ValueError("invalid_times")
        if self.at != self.started_at or self.stopped_at <= self.started_at:
            raise ValueError("invalid_times")
        return self


def as_spoken(messages: Iterable[Message]) -> list[Message]:
    """The parts of a call by turn and by when they began. They are stored when they end."""
    return sorted(messages, key=lambda said: (said.turn, said.at, said.position))


class CallerTurn(ConfigurationModel):
    """What the runtime answers for a caller: its next message and what comes next."""

    message: str = Field(max_length=1000, repr=False)
    next: Literal["go_on", "goal_reached", "gave_up"]
    model: str = Field(min_length=1)

    @model_validator(mode="after")
    def says_something_to_go_on(self) -> Self:
        if self.next == "go_on" and not self.message.strip():
            raise ValueError("empty_message")
        return self
