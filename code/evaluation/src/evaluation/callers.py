"""Validate inert simulated caller inputs separately from server-owned review state."""

from typing import Annotated, Literal, TypedDict

from pydantic import Field, TypeAdapter

from evaluation.policy import Document
from evaluation.validation import Id, Refusal, Version, text, validate


class Persona(TypedDict):
    language: str
    accent: str
    background: str
    mood: str
    interruptions: str


class Pin(TypedDict):
    id: Id
    version: Version


class Caller(TypedDict):
    name: str
    summary: str
    channelPlan: Literal["voice", "text", "voice_then_text"]
    instructions: str
    persona: Persona
    minutes: Annotated[int, Field(gt=0)]
    turns: Annotated[int, Field(gt=0)]
    criteria: list[str]
    judges: list[Pin]


CALLER = TypeAdapter(Caller)


def validate_caller(body: Document, *, partial: bool = False) -> None:
    validate(CALLER, body, partial=partial)
    for field in ("name", "summary", "instructions"):
        if field in body:
            text(
                body[field],
                field,
                name=field == "name",
                limit=4096 if field == "instructions" else None,
            )
    for key, value in body.get("persona", {}).items():
        text(value, f"persona.{key}")
    criteria = body.get("criteria", [])
    if len(criteria) > 10:
        raise Refusal("limit_exceeded", "criteria")
    for index, criterion in enumerate(criteria):
        path = f"criteria[{index}]"
        if len(text(criterion, path)) > 200:
            raise Refusal("limit_exceeded", path)
    pins = body.get("judges", [])
    if len({(p["id"], p["version"]) for p in pins}) != len(pins):
        raise Refusal("invalid_text", "judges")


def review_state(origin: str | None) -> Literal["ready", "needs_review"]:
    if origin is None:
        return "ready"
    if origin in ("session", "recording"):
        return "needs_review"
    raise Refusal("unverified_origin")
