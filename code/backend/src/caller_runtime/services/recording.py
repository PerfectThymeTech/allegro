"""Test-only recording admission. Reservation and release must not perform I/O."""

import secrets
from dataclasses import dataclass
from typing import Protocol

from caller_runtime.domain.conversation import StartPermit, TestSlot


@dataclass(frozen=True, slots=True)
class RecordingStart:
    id: str
    session_id: str
    owner_key: str
    source: str
    run_id: str | None
    revision_id: str
    revision_number: int


class Reservation(Protocol):
    def release(self) -> None: ...


class Recorder(Protocol):
    def reserve(self, start: RecordingStart) -> Reservation | None: ...


@dataclass(frozen=True, slots=True)
class Decision:
    reason: str
    reservation: Reservation | None = None
    recording_id: str | None = None

    def ready(self) -> dict[str, bool | str]:
        if self.recording_id is None:
            return {"active": False}
        return {"active": True, "id": self.recording_id}


@dataclass(frozen=True, slots=True)
class RecordingPolicy:
    enabled: bool = False
    environment: str | None = None
    origin: str | None = None
    recorder: Recorder | None = None

    def refusal(self) -> str | None:
        if self.enabled is not True:
            return "disabled"
        if self.environment != "int":
            return "environment"
        if self.origin != "test":
            return "origin"
        if self.recorder is None:
            return "capacity"
        return None

    def decide(self, permit: StartPermit, slot: TestSlot, revision_number: int) -> Decision | None:
        if not permit.recording_requested:
            return None
        reason = self.refusal()
        if reason is not None:
            return Decision(reason)
        request = permit.recording
        if (
            request is None
            or permit.mode != "speech"
            or slot.mode != "speech"
            or slot.actor_key != permit.actor_key
            or slot.request_id != permit.request_id
        ):
            return Decision("invalid_request")
        prefix = f"r_{request.run_id}_" if request.run_id else "t_"
        try:
            start = RecordingStart(
                id=prefix + secrets.token_hex(16),
                session_id=slot.session_id,
                owner_key=permit.actor_key,
                source=request.source,
                run_id=request.run_id,
                revision_id=slot.revision_id,
                revision_number=revision_number,
            )
            reservation = self.recorder.reserve(start) if self.recorder is not None else None
        except Exception:
            return Decision("capacity")
        if reservation is None:
            return Decision("capacity")
        return Decision("accepted", reservation, start.id)


DISABLED = RecordingPolicy()
