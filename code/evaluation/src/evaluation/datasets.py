"""Strict dataset admission against a reviewed, environment-specific catalogue."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Literal, NotRequired, TypedDict

from pydantic import TypeAdapter

from evaluation.policy import Document
from evaluation.validation import Id, Refusal, Version, identifier, text, validate

MAX_CASES = 2000
CONTENT_FIELDS = ("name", "expectedResult", "turns", "transcript")
STRUCTURED_FIELDS = ("scenarioTag", "channel", "expectedTarget")


@dataclass(frozen=True, slots=True)
class Catalogue:
    version: str
    scenarios: frozenset[str]
    targets: frozenset[tuple[str, str]]


class Dataset(TypedDict):
    name: str
    source: Literal[
        "synthetic_speech", "recorded_calls", "simulated_callers", "chats", "human_ratings"
    ]
    classification: Literal["none", "synthetic", "real"]
    use: Literal["quality_gate", "exploratory", "judge_calibration"]
    cases: list[object]


class Fresh(TypedDict):
    kind: Literal["fresh_upload"]


class PinnedCopy(TypedDict):
    kind: Literal["pinned_case_copy"]
    datasetId: Id
    version: Version
    caseId: Id


class TrustedSource(TypedDict):
    kind: Literal["trusted_source_reference"]
    sourceType: Id
    sourceId: Id
    attestation: str


class Target(TypedDict):
    kind: Literal["agent", "community"]
    id: Id


class Case(TypedDict):
    name: str
    expectedResult: str
    expectedTarget: Target
    scenarioTag: Id
    channel: Literal["voice", "text"]
    turns: NotRequired[list[object]]
    transcript: NotRequired[list[object]]


DATASET = TypeAdapter(Dataset)
ORIGIN = TypeAdapter(Fresh | PinnedCopy | TrustedSource)
CASE = TypeAdapter(Case)


def origin_of(value: object) -> Document:
    if not isinstance(value, dict):
        raise Refusal("unverified_origin", "origin")
    try:
        validate(ORIGIN, value)
    except Refusal:
        raise Refusal("unverified_origin", "origin") from None
    return value


def require_policy(entry: Document, policy: str) -> None:
    levels = ("none", "synthetic", "real")
    if levels.index(entry.get("sourcePolicy", "none")) > levels.index(policy):
        raise Refusal("classification_downgrade", "classification")


def deadline(entry: Document) -> datetime:
    return datetime.fromisoformat(entry["firstStoredAt"]) + timedelta(days=89)


def require_active(entry: Document, real: bool, now: datetime, path: str = "") -> None:
    if real and "firstStoredAt" in entry and now >= deadline(entry):
        raise Refusal("dataset_case_expired", path)


def verify_content(binding: Document, changes: Document | bytes, now: str) -> None:
    if isinstance(changes, bytes):
        digest = binding.get("audioSha256")
        raw = changes
    else:
        digest = binding["sha256"]
        raw = json.dumps(changes, sort_keys=True, separators=(",", ":")).encode()
        if (changes.get("channel") == "voice") != ("audioSha256" in binding):
            raise Refusal("unverified_origin", "origin")
    if (
        datetime.fromisoformat(now).timestamp() >= binding["exp"]
        or sha256(raw).hexdigest() != digest
    ):
        raise Refusal("unverified_origin", "origin")


def validate_dataset(body: Document, *, partial: bool, manifest: bool) -> None:
    validate(DATASET, body, partial=partial)
    if "name" in body:
        text(body["name"], "name", name=True)
    if body.get("source") == "recorded_calls" and body.get("classification") != "real":
        raise Refusal("recorded_calls_require_real", "classification")
    cases = body.get("cases", [])
    if len(cases) > MAX_CASES:
        raise Refusal("limit_exceeded", "cases")
    seen = set()
    for index, item in enumerate(cases):
        path = f"cases[{index}]"
        if manifest:
            case_id = identifier(item, path)
        elif isinstance(item, dict) and set(item) == {"id"}:
            case_id = identifier(item["id"], path + ".id")
        elif isinstance(item, dict) and "origin" in item:
            continue
        else:
            raise Refusal("unverified_origin", path + ".origin")
        if case_id in seen:
            raise Refusal("invalid_text", path)
        seen.add(case_id)


def _conversation(field: str, turns: object) -> None:
    code = "transcript_incomplete" if field == "transcript" else "invalid_text"
    if not isinstance(turns, list) or not turns:
        raise Refusal(code, field)
    size = 0
    for index, turn in enumerate(turns):
        path = f"{field}[{index}]"
        if (
            not isinstance(turn, dict)
            or set(turn) != {"speaker", "text"}
            or turn["speaker"] not in ("caller", "agent")
        ):
            raise Refusal(code, path)
        try:
            size += len(text(turn["text"], path + ".text").encode())
        except Refusal:
            raise Refusal(code, path + ".text") from None
        if size > 65_536:
            raise Refusal("limit_exceeded", field)


def validate_case(
    case: Document, catalogue: Catalogue, *, partial: bool = False, audio: bool = False
) -> None:
    for field in ("turns", "transcript"):
        if field in case:
            _conversation(field, case[field])
    validate(CASE, case, partial=partial)
    for field, limit in (("name", 256), ("expectedResult", 4096)):
        if field in case:
            text(case[field], field, name=field == "name", limit=limit)
    if "scenarioTag" in case and case["scenarioTag"] not in catalogue.scenarios:
        raise Refusal("unknown_scenario_code", "scenarioTag")
    if "expectedTarget" in case:
        target = case["expectedTarget"]
        if (target["kind"], target["id"]) not in catalogue.targets:
            raise Refusal("unknown_target", "expectedTarget.id")
    voice = case.get("channel") == "voice" or audio or "transcript" in case
    if voice and ("turns" in case or case.get("channel") == "text"):
        raise Refusal("invalid_text", "channel")
    if partial:
        return
    if voice and not audio:
        raise Refusal("audio_required", "audio")
    if voice and "transcript" not in case:
        raise Refusal("transcript_required", "transcript")
    if not voice and "turns" not in case:
        raise Refusal("invalid_text", "turns")
