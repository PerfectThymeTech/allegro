"""Validate human ratings against immutable judge scales and predecessor records."""

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Annotated, Literal, NotRequired, TypedDict
from uuid import uuid4

from pydantic import Field, TypeAdapter

from evaluation.policy import Actor, Document
from evaluation.validation import Id, Refusal, Version, text, validate

# The run owner resolves visibility for this actor and returns the effective classification.
type RunResolver = Callable[[Actor, str, str], Awaitable[str | None]]


class CaseTarget(TypedDict):
    datasetId: Id
    version: Version
    caseId: Id


class RunTarget(TypedDict):
    runId: Id
    itemId: Id


class RatingInput(TypedDict):
    judgeId: Id
    judgeVersion: Version
    criterion: str
    target: CaseTarget | RunTarget
    verdict: NotRequired[Literal["pass", "fail"]]
    score: NotRequired[Annotated[int, Field(ge=1, le=5)]]
    supersedes: NotRequired[Id]


RATING = TypeAdapter(RatingInput)
TARGET: TypeAdapter[CaseTarget | RunTarget] = TypeAdapter(CaseTarget | RunTarget)


def validate_input(body: Document) -> None:
    try:
        validate(RATING, body)
    except Refusal as error:
        path = "target" if error.path.startswith("target.") else error.path
        raise Refusal("invalid_rating", path) from None
    text(body["criterion"], "criterion")
    if ("score" in body) == ("verdict" in body):
        raise Refusal("invalid_rating", "score")


def make_rating(
    body: Document, scale: str, rater: str, now: datetime, previous: Document | None
) -> Document:
    field = "score" if "score" in body else "verdict"
    if scale != ("one_to_five" if field == "score" else "pass_fail"):
        raise Refusal("invalid_rating", field)
    if "supersedes" in body and (
        previous is None
        or previous["id"] != body["supersedes"]
        or previous["rater"] != rater
        or previous["target"] != body["target"]
        or previous["criterion"] != body["criterion"]
    ):
        raise Refusal("invalid_rating", "supersedes")
    return {**body, "id": uuid4().hex, "rater": rater, "time": now.isoformat()}
