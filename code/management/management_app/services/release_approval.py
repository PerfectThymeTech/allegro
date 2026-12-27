"""Approval by a second person: what it covers, what ends it, and what its readers see.

An approval counts for exactly the content the approver saw: the digest covers the draft, its base
and its graph. Nothing here reads or writes storage. A rejection's reason is content: never log it.
"""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from management_app.models.capabilities import ConfigurationModel
from management_app.services.configuration_publication import (
    UNSTORABLE,
    ConfigurationRejected,
    plain_note,
)
from management_app.services.configuration_validation import ConfigurationValidator, encoded

type Document = dict[str, Any]
type Decision = Literal["approve", "reject"]

REASON_LIMIT = 500
BLANK = dict.fromkeys(("state", "title", "text", "who", "at", "reason"), "")
NOT_NEEDED = "This environment needs no approval."
WORDS = {
    "none": ("Not requested", "Someone other than the author must approve this draft."),
    "requested": ("Waiting for approval", "Any change to the draft ends the request."),
    "approved": ("Approved", "Any change to the draft ends the approval."),
    "rejected": ("Rejected", "Change the draft or ask again."),
    "ended": ("Approval needed again", ""),
}
OPEN = frozenset({"requested", "approved"})


@dataclass(frozen=True, slots=True)
class ApprovalPolicy:
    """Whether this environment requires an approval, and the app role that may give one."""

    required: bool = False
    role: str | None = None

    def __post_init__(self) -> None:
        if self.required and not self.role:
            raise ValueError("approval_needs_role")


NO_APPROVAL = ApprovalPolicy()


class Ended(ConfigurationModel):
    what: Literal["request", "approval"]
    by: Literal["edit", "update"]


class Approval(ConfigurationModel):
    """The latest request for a draft and what became of it, stored with the draft."""

    state: Literal["requested", "approved", "rejected", "ended"]
    request: Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}-[0-9a-f]{32}$")]
    requestedAt: datetime
    content: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    decidedBy: str | None = Field(default=None, max_length=256)
    decidedAt: datetime | None = None
    reason: str | None = Field(default=None, min_length=1, max_length=REASON_LIMIT, repr=False)
    ended: Ended | None = None

    @model_validator(mode="after")
    def check_state(self) -> Self:
        decided = self.state in {"approved", "rejected"} or (
            self.ended is not None and self.ended.what == "approval"
        )
        if (
            (self.decidedBy is not None) != decided
            or (self.decidedAt is not None) != decided
            or (self.ended is not None) != (self.state == "ended")
            or (self.reason is not None and self.state != "rejected")
        ):
            raise ValueError("invalid_approval")
        return self

    def document(self) -> Document:
        return self.model_dump(mode="json", exclude_none=True)


def content_digest(draft_id: str, base_id: str, base_etag: str, graph: Document) -> str:
    return hashlib.sha256(encoded([draft_id, base_id, base_etag, graph])).hexdigest()


def requested(operation: str, now: datetime, content: str) -> Approval:
    return Approval(state="requested", request=operation, requestedAt=now, content=content)


def decided(
    approval: Approval, decision: Decision, name: str, now: datetime, reason: str
) -> Approval:
    return Approval(
        state="approved" if decision == "approve" else "rejected",
        request=approval.request,
        requestedAt=approval.requestedAt,
        content=approval.content,
        decidedBy=name,
        decidedAt=now,
        reason=reason or None,
    )


def after_change(approval: Approval, content: str, *, updated: bool) -> Approval:
    """A request or an approval ends with the content it was for; a rejection stays readable."""
    if approval.state not in OPEN or approval.content == content:
        return approval
    ended = Ended(
        what="request" if approval.state == "requested" else "approval",
        by="update" if updated else "edit",
    )
    return approval.model_copy(update={"state": "ended", "ended": ended})


def ended_operation(operation: str) -> str:
    """The identity of the lost approval's own audit record, fixed by the change that caused it."""
    return operation[:11] + hashlib.sha256(encoded(["ended", operation])).hexdigest()[:32]


def checked_reason(validator: ConfigurationValidator, reason: str) -> str:
    """The reason as it is stored. A refusal names the rule only, never the text."""
    reason = plain_note(reason)
    detector = validator.detector
    issues = detector.text(reason, "reason")
    if len(reason) > REASON_LIMIT:
        issues.append(detector.issue("reason", "configuration_text_too_large", "text_limit"))
    if UNSTORABLE.search(reason):
        issues.append(detector.issue("reason", "invalid_configuration", "schema"))
    if issues:
        raise ConfigurationRejected(issues)
    return reason


def status(approval: Approval | None, *, operation: str | None = None) -> Document:
    """What editors see. Only someone who may decide now gets the request and an operation."""
    if approval is None:
        return {"required": True, "state": "none"}
    answer = {"required": True} | approval.document()
    del answer["content"]
    request = answer.pop("request")
    return answer | ({"request": request, "operation": operation} if operation else {})


def described(answer: Document | None) -> dict[str, str]:
    """An answer in words for the page. Without one, this environment needs no approval."""
    if answer is None:
        return BLANK | {"state": "free", "title": "Not needed", "text": NOT_NEEDED}
    state, ended = answer["state"], answer.get("ended") or {}
    title, text = WORDS[state]
    if ended:
        change = "was updated to live" if ended["by"] == "update" else "changed"
        text = f"The draft {change}, so the {ended['what']} ended. A new review is needed."
    # A lost approval keeps its name and time; a request that ended had no decision.
    decided = state in {"approved", "rejected"} or ended.get("what") == "approval"
    return {
        "state": state,
        "title": title,
        "text": text,
        "who": (answer.get("decidedBy") or "Name not recorded") if decided else "",
        "at": (answer.get("decidedAt") if decided else answer.get("requestedAt")) or "",
        "reason": answer.get("reason") or "",
    }
