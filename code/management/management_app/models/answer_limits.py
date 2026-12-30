"""The limits for the time to the answer, which an editor sets for the runs of Quality."""

from typing import Annotated, Any, Final, Self

from pydantic import ConfigDict, Field, ValidationError, model_validator
from pydantic.alias_generators import to_camel

from management_app.models.capabilities import ConfigurationModel
from management_app.models.evaluation import EvaluationRefused

LimitMs = Annotated[int, Field(ge=500, le=60_000, multiple_of=100)]
# The limits of a group: half of its answers, and 90 % of them, which can't be the lower one.
GROUPS: Final = (("handoverHalfMs", "handoverMostMs"), ("directHalfMs", "directMostMs"))
_CODES = {
    "missing": "missing",
    "greater_than_equal": "out_of_range",
    "less_than_equal": "out_of_range",
    "multiple_of": "out_of_range",
}


class LimitValues(ConfigurationModel):
    """The four limits in milliseconds and whether a missed one blocks a release."""

    model_config = ConfigDict(alias_generator=to_camel)
    handover_half_ms: LimitMs
    handover_most_ms: LimitMs
    direct_half_ms: LimitMs
    direct_most_ms: LimitMs
    blocks: bool

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if (
            self.handover_most_ms < self.handover_half_ms
            or self.direct_most_ms < self.direct_half_ms
        ):
            raise ValueError("invalid_order")
        return self


class AnswerLimits(LimitValues):
    """The limits with their version. Version 0 are the suggested ones, which nobody has saved."""

    version: int = Field(ge=0)


SUGGESTED: Final = AnswerLimits(
    handover_half_ms=4000,
    handover_most_ms=6000,
    direct_half_ms=2500,
    direct_most_ms=4000,
    blocks=False,
    version=0,
)


def parse_limits(content: object) -> LimitValues:
    """The values that an editor sent, or a refusal that names each wrong field, never its value."""
    try:
        return LimitValues.model_validate(content)
    except ValidationError as error:
        details = error.errors(include_url=False, include_context=False, include_input=False)
    problems = []
    for detail in details:
        if detail["type"] == "extra_forbidden":
            problems.append(("", "unknown"))
        elif detail["loc"]:
            problems.append((str(detail["loc"][0]), _CODES.get(detail["type"], "invalid")))
        elif detail["type"] == "value_error":
            problems += _below(content)
        else:
            problems.append(("", "invalid"))
    raise EvaluationRefused("invalid", tuple(dict.fromkeys(problems)))


def _below(content: Any) -> list[tuple[str, str]]:
    """The limits for 90 % that are below the one for half; every single value is valid here."""
    return [(most, "too_low") for half, most in GROUPS if content[most] < content[half]]
