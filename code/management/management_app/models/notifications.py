"""What a notification holds: its type, a few labels and who may see it, never any content."""

from typing import Annotated, Any, Final, Literal, Self, TypedDict

from pydantic import AfterValidator, AwareDatetime, Field, StringConstraints, model_validator

from management_app.models.capabilities import ConfigurationModel

type Role = Literal["editor", "tester"]

EVENTS_OWNER: Final = "events"


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("invalid_person")
    return value


EventId = Annotated[str, StringConstraints(pattern=r"^[a-z-]{1,64}:[A-Za-z0-9_-]{1,96}$")]


class NewEvent(TypedDict):
    """What another feature passes to `Notifications.send`."""

    type: Literal["revision-published"]
    subject: str
    audience: list[Role]
    revision: int
    person: str


class Event(ConfigurationModel):
    id: EventId
    owner: Literal["events"] = EVENTS_OWNER
    type: Literal["revision-published"]
    audience: list[Role] = Field(min_length=1, max_length=2)
    at: AwareDatetime
    revision: int = Field(ge=1)
    person: Annotated[str, StringConstraints(max_length=256), AfterValidator(_printable)] = Field(
        repr=False
    )

    @model_validator(mode="after")
    def check_event(self) -> Self:
        if len(set(self.audience)) != len(self.audience):
            raise ValueError("repeated_audience")
        if not self.id.startswith(f"{self.type}:"):
            raise ValueError("invalid_event_id")
        return self


class Reading(ConfigurationModel):
    id: Literal["reading"] = "reading"
    owner: str = Field(pattern=r"^person:.{1,256}$", repr=False)
    read: dict[EventId, AwareDatetime]


def row(event: Event, *, editor: bool, unread: bool) -> dict[str, Any]:
    """The fixed text of an event for one reader. A new type adds its template here."""
    return {
        "id": event.id,
        "title": f"R{event.revision} published",
        "detail": f"Published by {event.person or 'a colleague'}",
        "icon": "i-release",
        "at": event.model_dump(mode="json")["at"],
        # Testers can't open Releases.
        "href": f"/releases?revision={event.revision}" if editor else "/",
        "unread": unread,
    }
