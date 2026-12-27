"""Formats, states and limits of evaluation runs, their items and the stored answers.

A run holds the state of all its items, so every change is one write and its counts always match.
Items name the case they belong to, but hold none of its text.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import timedelta
from typing import Annotated, Any, Final, Literal, Self

from pydantic import AwareDatetime, ConfigDict, Field, StringConstraints, model_validator
from pydantic.alias_generators import to_camel

from management_app.models.capabilities import ConfigurationModel, Identifier

RunState = Literal["waiting", "active", "finished", "cancelled", "stopped"]
RunReason = Literal["revision_changed", "no_item_started"]
ItemState = Literal["waiting", "running", "finished", "failed", "cancelled"]
ItemReason = Literal["refused", "conversation_broke", "time_limit", "interrupted", "not_stored"]

# One active run and five that wait.
OPEN_RUNS: Final = 6
RUN_ITEMS: Final = 200
RUNNING_ITEMS: Final = 3
LISTED_RUNS: Final = 50
ITEM_TIME: Final = timedelta(minutes=10)
NO_START_TIME: Final = timedelta(minutes=60)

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


class LiveRevision(Stored):
    id: Identifier
    number: int = Field(ge=1)


class RunItem(Stored):
    """One conversation; `position` counts within the run and `case` within the dataset, from 0."""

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


class Counts(Stored):
    waiting: Count
    running: Count
    finished: Count
    failed: Count
    cancelled: Count

    @classmethod
    def of(cls, items: Sequence[RunItem]) -> Self:
        found = Counter(item.state for item in items)
        return cls(**{state: found[state] for state in cls.model_fields})  # type: ignore[index]


class RunInfo(Stored):
    """What a list of runs shows. It has the starter's name, but nobody's ID."""

    number: int = Field(ge=1)
    state: RunState
    reason: RunReason | None = None
    revision_id: Identifier
    revision_number: int = Field(ge=1)
    datasets: list[DatasetRef] = Field(min_length=1, max_length=RUN_ITEMS)
    started_at: AwareDatetime
    started_by_name: UserName = Field(repr=False)
    active_at: AwareDatetime | None = None
    cancelled_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    counts: Counts


class RunDetails(RunInfo):
    items: list[RunItem] = Field(min_length=1, max_length=RUN_ITEMS)


class Run(RunDetails):
    id: str
    record_type: Literal["evaluation-run-v1"] = "evaluation-run-v1"
    started_by: UserId = Field(repr=False)
    cancelled_by: UserId | None = Field(default=None, repr=False)
    last_item_started_at: AwareDatetime | None = None
    # The run has ended and both of its audit records are stored.
    settled: bool = False
    # Every judge of datasets when the run started. A run without this field isn't scored.
    judges: list[JudgeRef] | None = Field(
        default=None, min_length=1, max_length=50, exclude_if=lambda value: value is None
    )
    # Every result exists.
    judged_at: AwareDatetime | None = Field(default=None, exclude_if=lambda value: value is None)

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
        if self.judged_at is not None and (self.judges is None or self.ended_at is None):
            raise ValueError("invalid_run_judging")
        return self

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
