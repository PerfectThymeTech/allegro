"""What a notification holds: its type, a few labels and who may see it, never any content."""

from typing import Annotated, Any, Final, Literal, NotRequired, Self, TypedDict

from pydantic import AfterValidator, AwareDatetime, Field, StringConstraints, model_validator

from management_app.models.capabilities import ConfigurationModel

type Role = Literal["editor", "tester", "approver"]
type EventType = Literal[
    "revision-published", "review-requested", "draft-approved", "draft-rejected"
]

EVENTS_OWNER: Final = "events"


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("invalid_person")
    return value


EventId = Annotated[str, StringConstraints(pattern=r"^[a-z-]{1,64}:[A-Za-z0-9_-]{1,96}$")]


class NewEvent(TypedDict):
    """What another feature passes to `Notifications.send`."""

    type: EventType
    subject: str
    audience: list[Role]
    revision: NotRequired[int]
    draft: NotRequired[str]
    person: str
    exceptFor: NotRequired[str]
    onlyFor: NotRequired[str]


Account = Annotated[str, StringConstraints(min_length=1, max_length=256)]

# The fields of each type besides the common ones.
FIELDS: Final[dict[EventType, set[str]]] = {
    "revision-published": {"revision"},
    "review-requested": {"draft", "exceptFor"},
    "draft-approved": {"draft", "onlyFor"},
    "draft-rejected": {"draft", "onlyFor"},
}
REVIEW_TEXTS: Final[dict[EventType, tuple[str, str]]] = {
    "review-requested": ("Review requested", "Requested by"),
    "draft-approved": ("Draft approved", "Approved by"),
    "draft-rejected": ("Draft rejected", "Rejected by"),
}


class Event(ConfigurationModel):
    id: EventId
    owner: Literal["events"] = EVENTS_OWNER
    type: EventType
    audience: list[Role] = Field(min_length=1, max_length=2)
    at: AwareDatetime
    revision: int | None = Field(default=None, ge=1)
    draft: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    person: Annotated[str, StringConstraints(max_length=256), AfterValidator(_printable)] = Field(
        repr=False
    )
    # Account IDs that narrow the audience. They never leave the server.
    exceptFor: Account | None = Field(default=None, repr=False)
    onlyFor: Account | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def check_event(self) -> Self:
        if len(set(self.audience)) != len(self.audience):
            raise ValueError("repeated_audience")
        if not self.id.startswith(f"{self.type}:"):
            raise ValueError("invalid_event_id")
        optional = ("revision", "draft", "exceptFor", "onlyFor")
        if {name for name in optional if getattr(self, name) is not None} != FIELDS[self.type]:
            raise ValueError("invalid_event_fields")
        return self


class Reading(ConfigurationModel):
    id: Literal["reading"] = "reading"
    owner: str = Field(pattern=r"^person:.{1,256}$", repr=False)
    read: dict[EventId, AwareDatetime]


def row(event: Event, *, editor: bool, unread: bool) -> dict[str, Any]:
    """The fixed text of an event for one reader. A new type adds its template here."""
    if event.type == "revision-published":
        title, action = f"R{event.revision} published", "Published by"
        # Testers can't open Releases.
        href = f"/releases?revision={event.revision}" if editor else "/"
    else:
        title, action = REVIEW_TEXTS[event.type]
        href = f"/releases?draft={event.draft}"
    return {
        "id": event.id,
        "title": title,
        "detail": f"{action} {event.person or 'a colleague'}",
        "icon": "i-release",
        "at": event.model_dump(mode="json")["at"],
        "href": href,
        "unread": unread,
    }
