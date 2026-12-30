"""Formats and limits of the made-up callers, datasets and judges that evaluations use.

Every refusal carries field paths and fixed codes, never the submitted text. Stored content is
checked against the same models when it is read.
"""

from collections.abc import Mapping
from typing import Annotated, Any, Literal, get_args
from uuid import uuid4

from pydantic import (
    AfterValidator,
    Field,
    StringConstraints,
    TypeAdapter,
    ValidationError,
    ValidationInfo,
    field_validator,
)
from pydantic_core import ErrorDetails, PydanticCustomError

from management_app.models.capabilities import ConfigurationModel, Name
from management_app.models.test_session import Language

Kind = Literal["caller", "dataset", "judge"]
KINDS: tuple[Kind, ...] = get_args(Kind)
ITEM_LIMITS: dict[Kind, int] = {"caller": 200, "dataset": 100, "judge": 50}
VERSION_BYTES = 1_000_000
ITEM_ID = r"^(caller|dataset|judge)-[0-9a-f]{32}$"
CLIP_MS = 600_000
# Left out of lists, because only one opened version needs them. The `*Summary` models lack them.
LONG_FIELDS = {"instructions", "rubric", "cases"}

RefusalCode = Literal[
    "forbidden",
    "invalid",
    "not_found",
    "conflict",
    "archived",
    "limit_reached",
    "audit_pending",
    "busy",
    "time_limit",
    "unavailable",
]
Problem = tuple[str, str]


class EvaluationRefused(Exception):
    """A fixed code and, for `invalid`, pairs of field path and code."""

    def __init__(self, code: RefusalCode, problems: tuple[Problem, ...] = ()) -> None:
        super().__init__(code)
        self.code: RefusalCode = code
        self.problems = problems


class EvaluationDamaged(EvaluationRefused):
    """The storage answered, but with a document that can't be read. Trying again won't help."""

    def __init__(self) -> None:
        super().__init__("unavailable")


def _long_text(limit: int) -> AfterValidator:
    def check(value: str) -> str:
        if not value.strip():
            raise PydanticCustomError("too_short", "too_short")
        if len(value.encode()) > limit:
            raise PydanticCustomError("too_long", "too_long")
        return value

    return AfterValidator(check)


def _distinct(values: list[str]) -> list[str]:
    if len(set(values)) != len(values):
        raise PydanticCustomError("duplicate", "duplicate")
    return values


Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Outcome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Turn = Annotated[str, _long_text(4096)]
JudgeId = Annotated[str, StringConstraints(pattern=r"^judge-[0-9a-f]{32}$")]
Channel = Literal["voice", "text", "both"]


def is_text_channel(channel: object) -> bool:
    return channel in ("text", "both")


class Persona(ConfigurationModel):
    language_accent: Short = Field(alias="languageAccent")
    background: Short
    mood: Short
    interruptions: Short
    # The expected language of a call; without it the settings of the workflow decide.
    language: Language | None = Field(default=None, exclude_if=lambda value: value is None)

    @field_validator("language")
    @classmethod
    def _named(cls, value: str | None) -> str:
        if value is None:
            raise PydanticCustomError("invalid", "invalid")
        return value


# Common answers for a persona. Any other text is fine too.
PERSONA_SUGGESTIONS = {
    "languageAccent": (
        "English, neutral",
        "English, Scottish",
        "English, Indian",
        "German, neutral",
    ),
    "background": ("Quiet", "Train, light noise", "Street", "Busy office"),
    "mood": ("Neutral", "Impatient", "Worried", "Friendly"),
    "interruptions": ("None", "Once, during amounts", "Often"),
}


class CallLimits(ConfigurationModel):
    minutes: int = Field(ge=1, le=10)
    turns: int = Field(ge=1, le=50)


class CallerSummary(ConfigurationModel):
    name: Name
    summary: Short
    channel: Channel
    persona: Persona
    limits: CallLimits
    success_criteria: list[Short] = Field(alias="successCriteria", min_length=1, max_length=10)
    judges: Annotated[
        list[JudgeId],
        Field(min_length=1, max_length=ITEM_LIMITS["judge"]),
        AfterValidator(_distinct),
    ]


class Caller(CallerSummary):
    instructions: Annotated[str, _long_text(4096)]


class Clip(ConfigurationModel):
    """The audio of a case. The server makes every field, never the browser."""

    id: Annotated[str, StringConstraints(pattern=r"^clip-[0-9a-f]{32}$")]
    duration_ms: int = Field(alias="durationMs", ge=1, le=CLIP_MS)
    digest: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class Case(ConfigurationModel):
    name: Name
    scenario: Short
    channel: Channel
    turns: list[Turn] = Field(min_length=1, max_length=50)
    expected_outcome: Outcome = Field(alias="expectedOutcome")
    expected_agent: Name | None = Field(default=None, alias="expectedAgent")
    # With a clip the turns are its transcript. Left out without one, so that cases stored
    # before keep their form.
    clip: Clip | None = Field(default=None, exclude_if=lambda value: value is None)
    # Made from another spoken case, so nothing is made from it. Left out for all other cases.
    variant: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)

    @field_validator("clip")
    @classmethod
    def check_channel(cls, clip: Clip | None, info: ValidationInfo) -> Clip | None:
        if clip is not None and info.data.get("channel", "voice") != "voice":
            raise PydanticCustomError("not_allowed", "not_allowed")
        return clip

    @field_validator("variant")
    @classmethod
    def check_variant(cls, variant: bool | None, info: ValidationInfo) -> bool | None:
        if variant is not None and info.data.get("clip") is None:
            raise PydanticCustomError("not_allowed", "not_allowed")
        return variant


class DatasetSummary(ConfigurationModel):
    name: Name
    source: Literal["synthetic", "simulated_callers", "chats"]
    intended_use: Literal["quality_gate", "judges", "exploratory"] = Field(alias="intendedUse")
    made_up: Literal[True] = Field(alias="madeUp")


class Dataset(DatasetSummary):
    cases: list[Case] = Field(max_length=200)


class _Judge(ConfigurationModel):
    name: Name
    scale: Literal["pass_fail", "one_to_five"]
    reads: Annotated[
        list[Literal["transcript", "trace", "case"]], Field(min_length=1), AfterValidator(_distinct)
    ]
    applies_to: Literal["datasets", "callers", "both"] = Field(alias="appliesTo")
    channels: Channel
    gate: bool
    gate_threshold: int = Field(default=95, alias="gateThreshold", ge=80, le=100)
    unsure_to_people: bool = Field(alias="unsureToPeople")

    @property
    def needs_case(self) -> bool:
        """Whether it compares a conversation with what a case expects."""
        return "case" in self.reads


class ModelJudgeSummary(_Judge):
    type: Literal["model"]
    model: Name


class ModelJudge(ModelJudgeSummary):
    rubric: Annotated[str, _long_text(8192)]


class HandoverJudge(_Judge):
    type: Literal["correct_handover"]
    max_handovers: int = Field(alias="maxHandovers", ge=0, le=10)

    @property
    def needs_case(self) -> bool:
        return True


class ToolUseJudge(_Judge):
    type: Literal["tool_use"]
    # Written only when it is off, so that judges stored without it keep their form.
    failed_calls_fail: bool = Field(
        default=True, alias="failedCallsFail", exclude_if=lambda value: value
    )

    @property
    def needs_case(self) -> bool:
        """It lists the case among what it reads, but compares only with the revision."""
        return False


class SpeechJudgeSummary(ConfigurationModel):
    """It listens to the agent in calls of simulated callers and only advises."""

    type: Literal["speech_tone"]
    name: Name
    scale: Literal["one_to_five"]
    applies_to: Literal["callers"] = Field(alias="appliesTo")
    channels: Literal["voice"]
    gate: Literal[False]


class SpeechJudge(SpeechJudgeSummary):
    rubric: Annotated[str, _long_text(8192)]


Limit = Annotated[int, Field(ge=100, le=30_000, multiple_of=100)]


class TurnTakingJudge(_Judge):
    """Compares the times of a caller's voice call with limits in milliseconds."""

    type: Literal["turn_taking"]
    scale: Literal["pass_fail"]
    applies_to: Literal["callers"] = Field(alias="appliesTo")
    channels: Literal["voice"]
    answer_ms: Limit = Field(alias="answerMs")
    stop_ms: Limit = Field(alias="stopMs")
    overlap_ms: Limit = Field(alias="overlapMs")
    restart_fails: bool = Field(alias="restartFails")


# Each group of judge types has its one name here.
RuleJudge = HandoverJudge | ToolUseJudge | TurnTakingJudge
# The judges that read a conversation. The speech judge gets none of its words.
ReadingJudge = ModelJudge | RuleJudge
Judge = Annotated[ReadingJudge | SpeechJudge, Field(discriminator="type")]
JudgeSummary = ModelJudgeSummary | RuleJudge | SpeechJudgeSummary
Content = Caller | Dataset | ReadingJudge | SpeechJudge
_FORMATS: dict[Kind, TypeAdapter[Any]] = {
    "caller": TypeAdapter(Caller),
    "dataset": TypeAdapter(Dataset),
    "judge": TypeAdapter(Judge),
}
_SUMMARIES: dict[Kind, TypeAdapter[Any]] = {
    "caller": TypeAdapter(CallerSummary),
    "dataset": TypeAdapter(DatasetSummary),
    "judge": TypeAdapter(Annotated[JudgeSummary, Field(discriminator="type")]),
}
_CODES = {
    "missing": "missing",
    "union_tag_not_found": "missing",
    "extra_forbidden": "unknown",
    "string_too_short": "too_short",
    "too_short": "too_short",
    "string_too_long": "too_long",
    "too_long": "too_long",
    "greater_than_equal": "out_of_range",
    "less_than_equal": "out_of_range",
    "literal_error": "not_allowed",
    "union_tag_invalid": "not_allowed",
    "not_allowed": "not_allowed",
    "duplicate": "duplicate",
}


def _problem(kind: Kind, error: ErrorDetails) -> Problem:
    code = _CODES.get(error["type"], "invalid")
    if error["type"].startswith("union_tag"):
        return "type", code
    # Pydantic puts the chosen judge type in front of the field.
    path = error["loc"][1:] if kind == "judge" else error["loc"]
    if code == "unknown":
        path = path[:-1]  # The last part is a name that the sender chose.
    return ".".join(map(str, path)), code


def parse(kind: Kind, content: object) -> Content:
    try:
        parsed: Content = _FORMATS[kind].validate_python(content)
        return parsed
    except ValidationError as error:
        details = error.errors(include_url=False, include_context=False, include_input=False)
        problems = tuple(dict.fromkeys(_problem(kind, detail) for detail in details))
    raise EvaluationRefused("invalid", problems)


def dump(content: ConfigurationModel) -> dict[str, Any]:
    return content.model_dump(mode="json", by_alias=True)


def summary(content: Content) -> dict[str, Any]:
    return {key: value for key, value in dump(content).items() if key not in LONG_FIELDS}


def parse_summary(kind: Kind, value: object) -> dict[str, Any]:
    return dump(_SUMMARIES[kind].validate_python(value))


def judge_summary(value: Mapping[str, Any]) -> JudgeSummary:
    """The settings of a judge, by its stored summary."""
    judge: JudgeSummary = _SUMMARIES["judge"].validate_python(value)
    return judge


def judge_order(name: str, item_id: str) -> tuple[str, str]:
    return name.casefold(), item_id


def judge_fits(judge: Mapping[str, Any], channel: str) -> bool:
    """Whether a judge, by its stored summary, can score a caller on this channel."""
    return judge["appliesTo"] in ("callers", "both") and judge["channels"] in (channel, "both")


def case_count(content: Content) -> int:
    return len(content.cases) if isinstance(content, Dataset) else 0


def new_item_id(kind: Kind) -> str:
    return f"{kind}-{uuid4().hex}"
