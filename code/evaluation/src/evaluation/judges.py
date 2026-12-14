"""Validate inert judge definitions and pinned references without invoking a model."""

from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import Field, TypeAdapter

from evaluation.policy import Document
from evaluation.validation import Id, Refusal, text, validate


class Model(TypedDict):
    deployment: Id
    version: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")]


class Judge(TypedDict):
    name: str
    type: Literal["llm", "code_check", "audio_check", "audio_judge", "human_rating"]
    scale: Literal["pass_fail", "one_to_five"]
    rubric: str
    model: NotRequired[Model]
    inputs: list[Literal["transcript", "trace", "case"]]
    scope: list[Literal["datasets", "callers"]]
    channels: list[Literal["voice", "text"]]
    gating: bool
    gateThreshold: Annotated[float, Field(ge=80, le=100)]
    unsureToHuman: bool


JUDGE = TypeAdapter(Judge)
MODEL_TYPES = {"llm", "audio_judge"}


def validate_judge(body: Document, *, partial: bool = False) -> None:
    validate(JUDGE, body, partial=partial)
    if "name" in body:
        text(body["name"], "name", name=True)
    if "rubric" in body:
        text(body["rubric"], "rubric", limit=8192)
    for field in ("inputs", "scope", "channels"):
        if field in body and (not body[field] or len(set(body[field])) != len(body[field])):
            raise Refusal("invalid_text", field)
    if "model" in body:
        if "type" in body and body["type"] not in MODEL_TYPES:
            raise Refusal("invalid_text", "model")
        if body["model"]["version"].lower() in {"latest", "default", "auto"}:
            raise Refusal("invalid_text", "model.version")
    elif not partial and body["type"] in MODEL_TYPES:
        raise Refusal("invalid_text", "model")
