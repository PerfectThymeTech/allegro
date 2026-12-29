"""A job that makes spoken cases for one dataset.

The new cases aren't stored: they follow from the dataset version, the choices and their position.
"""

from typing import Annotated, Any, Final, Literal, Self, get_args

from pydantic import AfterValidator, AwareDatetime, Field, model_validator

from management_app.models.evaluation import Clip, Short
from management_app.models.evaluation_runs import DatasetRef, Stored, UserId, UserName

Voice = Literal[
    "Alloy", "Ash", "Ballad", "Coral", "Echo", "Sage", "Shimmer", "Verse", "Marin", "Cedar"
]
VOICES: Final[tuple[Voice, ...]] = get_args(Voice)
# How the spoken words differed from the text. It never quotes either of them.
Difference = Literal["more_words", "fewer_words", "number", "other_words"]
SpeechState = Literal["waiting", "active", "finished", "cancelled", "failed"]
SpeechReason = Literal[
    "unusable_answer",
    "refused",
    "unavailable",
    "too_long",
    "too_large",
    "archived",
    "conflict",
    "time_limit",
    "interrupted",
]
JOB_CASES: Final = 200


def _distinct[Value](values: list[Value]) -> list[Value]:
    if len(set(values)) != len(values):
        raise ValueError("duplicate_value")
    return values


class SpeechChoice(Stored):
    """What the editor chose in the dialog."""

    kind: Literal["speech"] = "speech"
    voices: Annotated[list[Voice], Field(min_length=1), AfterValidator(_distinct)]
    accent: Short | None = Field(default=None, repr=False)


class SpeechJob(SpeechChoice):
    id: str
    record_type: Literal["evaluation-speech-v1"] = "evaluation-speech-v1"
    number: int = Field(ge=1)
    dataset: DatasetRef
    total: int = Field(ge=1, le=JOB_CASES)
    # In the order of the new cases.
    clips: list[Clip] = Field(default_factory=list, max_length=JOB_CASES)
    state: SpeechState = "waiting"
    reason: SpeechReason | None = None
    difference: Difference | None = None
    started_at: AwareDatetime
    started_by: UserId = Field(repr=False)
    started_by_name: UserName = Field(repr=False)
    active_at: AwareDatetime | None = None
    cancelled_at: AwareDatetime | None = None
    cancelled_by: UserId | None = Field(default=None, repr=False)
    cancelled_by_name: UserName | None = Field(default=None, repr=False)
    ended_at: AwareDatetime | None = None
    # The job has ended, its clips are dealt with and its audit records are stored.
    settled: bool = False

    @model_validator(mode="after")
    def check_stored(self) -> Self:
        if self.id != f"speech-{self.number}":
            raise ValueError("invalid_speech_id")
        if (self.reason is not None) != (self.state == "failed"):
            raise ValueError("invalid_speech_reason")
        if (self.ended_at is None) != (self.state in {"waiting", "active"}):
            raise ValueError("invalid_speech_end")
        if len(self.clips) > self.total or (
            self.state == "finished" and len(self.clips) < self.total
        ):
            raise ValueError("invalid_speech_clips")
        return self

    def changed(self, **fields: Any) -> SpeechJob:
        values = {name: getattr(self, name) for name in type(self).model_fields}
        return type(self)(**values | fields)
