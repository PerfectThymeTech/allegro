"""The stored result of one judge for one conversation of an evaluation run."""

from collections.abc import Iterable, Mapping
from typing import Annotated, Any, Final, Literal, Self

from pydantic import AwareDatetime, Field, StringConstraints, model_validator

from management_app.models.capabilities import Identifier
from management_app.models.evaluation import (
    HandoverJudge,
    JudgeSummary,
    SpeechJudgeSummary,
    ToolUseJudge,
    judge_summary,
)
from management_app.models.evaluation_runs import CallerRef, Count, DatasetId, JudgeRef, Stored

Verdict = Literal["pass", "fail", "unsure", "score"]
Cause = Literal[
    "channel",
    "no_expected_agent",
    "no_trace",
    "no_times",
    "no_usable_answer",
    "unavailable",
    "trace_gone",
    "trace_shortened",
    "too_long",
    "refused",
    "call_too_long",
    "agent_silent",
    "sound_gone",
]

NOT_APPLICABLE: Final = frozenset(
    {"channel", "no_expected_agent", "no_trace", "no_times", "call_too_long", "agent_silent"}
)
Reason = Annotated[
    str, StringConstraints(min_length=1, max_length=300, pattern=r"^[^\x00-\x1f\x7f]+$")
]


class CaseRef(Stored):
    dataset_id: DatasetId
    dataset_version: int = Field(ge=1)
    position: Count


class Finding(Stored):
    """What a judge says about a conversation, or why it says nothing."""

    outcome: Verdict | Literal["not_applicable", "error"]
    score: Annotated[int, Field(ge=1, le=5)] | None = None
    turn: Count | None = None
    reason: Reason | None = Field(default=None, repr=False)
    cause: Cause | None = None
    # The deployment that answered; a rule has none.
    model: Annotated[str, StringConstraints(min_length=1, max_length=256)] | None = None

    @model_validator(mode="after")
    def check_outcome(self) -> Self:
        judged = self.outcome not in {"not_applicable", "error"}
        if (self.score is not None) != (self.outcome == "score"):
            raise ValueError("invalid_score")
        if (self.turn is not None) != judged or (self.reason is not None) != judged:
            raise ValueError("invalid_verdict")
        if (self.cause is None) != judged:
            raise ValueError("invalid_cause")
        if not judged and (self.cause in NOT_APPLICABLE) != (self.outcome == "not_applicable"):
            raise ValueError("invalid_cause")
        return self


def misfit(judge: JudgeSummary, *, caller: bool, spoken: bool = False) -> Cause | None:
    """Why a judge can never score this kind of conversation, if it can't."""
    if judge.channels == ("text" if spoken else "voice"):
        return "channel"
    if isinstance(judge, SpeechJudgeSummary):
        return None
    # Nobody says which agent a simulated caller should end with.
    if caller and isinstance(judge, HandoverJudge):
        return "no_expected_agent"
    # The runtime stores the handovers and tool calls of written conversations only.
    if spoken and (isinstance(judge, ToolUseJudge) or "trace" in judge.reads):
        return "no_trace"
    return None


def unjudged_call(summaries: Iterable[Mapping[str, Any]]) -> bool:
    """Whether none of these judges can both block a release and score a call."""
    judges = [judge_summary(summary) for summary in summaries]
    return not any(
        judge.gate and misfit(judge, caller=True, spoken=True) is None for judge in judges
    )


class Result(Finding):
    """It's only ever created. Its ID has the run, the conversation and the judge."""

    record_type: Literal["evaluation-result-v1"] = "evaluation-result-v1"
    run: int = Field(ge=1)
    item: Count
    judge: JudgeRef
    # Either the case or the simulated caller of the conversation.
    case: CaseRef | None = Field(default=None, exclude_if=lambda value: value is None)
    simulated_caller: CallerRef | None = Field(default=None, exclude_if=lambda value: value is None)
    revision_id: Identifier
    revision_number: int = Field(ge=1)
    at: AwareDatetime

    @model_validator(mode="after")
    def check_conversation(self) -> Self:
        if (self.case is None) == (self.simulated_caller is None):
            raise ValueError("invalid_conversation")
        return self

    @property
    def id(self) -> str:
        return result_id(self.run, self.item, self.judge.id)


def result_id(run: int, item: int, judge: str) -> str:
    return f"run-{run}-item-{item}-{judge}"
