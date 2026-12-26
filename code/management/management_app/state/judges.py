"""Judges state: read on the server for editors and testers.

The typed text stays in this state. No message, log or record repeats it.
"""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import reflex as rx
from fastapi import FastAPI, HTTPException, Request
from reflex_base.registry import RegistrationContext

from management_app.models.evaluation import EvaluationRefused
from management_app.page_registry import Badge
from management_app.services.evaluation import Actor, EvaluationService, actor_for

SECONDS = 10
TYPES = {"model": "Asks a model", "correct_handover": "Rule", "tool_use": "Rule"}
SCALES = {"pass_fail": "Pass or fail", "one_to_five": "1 to 5"}
READS = {"transcript": "Transcript", "trace": "Trace", "case": "Case"}
APPLIES_TO = {"datasets": "Datasets", "callers": "Simulated callers", "both": "Both"}
CHANNELS = {"voice": "Voice", "text": "Text", "both": "Both"}

# The number of judges at the last read in this process. The navigation shows it.
_last_read: int | None = None


def judges_badge(_principal: object) -> Badge | None:
    if _last_read is None:
        return None
    return Badge(str(_last_read), "default", f"{_last_read} judge{'' if _last_read == 1 else 's'}")


def _app_state() -> Any:
    api = RegistrationContext.ensure_context().app.api_transformer
    if not isinstance(api, FastAPI):
        raise RuntimeError("judges_unavailable")
    return api.state


def _actor(state: Any, session: Any, *, mutation: bool) -> Actor:
    """The signed-in user, checked again on every event."""
    guard, test_role = state.overview_services.guard, state.overview_services.test_role
    headers = guard.request_headers(session.session_id, session.client_token, mutation=mutation)
    request = Request(
        {
            "type": "http",
            "headers": [
                (name.lower().encode("ascii"), value.encode("ascii"))
                for name, value in headers.items()
            ],
        }
    )
    identity = guard.identity
    principal = identity.browser_session(request, mutation=mutation).principal
    actor = actor_for(principal, identity.policy.manager_role, test_role)
    if not (actor.editor or actor.tester):
        raise EvaluationRefused("forbidden")
    return actor


def _service(state: Any) -> EvaluationService | None:
    return getattr(state, "evaluation", None)


def _read_failure(error: Exception) -> str:
    if isinstance(error, EvaluationRefused) and error.code == "forbidden":
        return "Only editors and testers can see judges."
    if isinstance(error, HTTPException) and error.status_code == 401:
        return "Your session has ended. Sign in again to see the judges."
    return "The judges can't be read right now. Try again."


class JudgesState(rx.State):
    status: str = "loading"
    error: str = ""
    can_edit: bool = False
    rows: list[dict[str, Any]] = []
    selected: str = ""
    version: int = 0
    saved: dict[str, Any] = {}
    unknown_link: bool = False
    # A new value makes the page read the session again, so the navigation shows the new number.
    count: str = ""

    @rx.var
    def gating(self) -> str:
        number = sum(1 for row in self.rows if row["gate"])
        return f"{number} of {len(self.rows)} can block a release"

    @rx.var
    def texts(self) -> dict[str, str]:
        """The selected judge in words."""
        judge = self.saved
        if not judge:
            return {}
        handovers = judge.get("maxHandovers", 0)
        rules = {
            "correct_handover": (
                f"Passes with at most {handovers} handover{'' if handovers == 1 else 's'}."
            ),
            "tool_use": "Passes when only assigned tools were called and no call failed.",
        }
        return {
            "type": TYPES[judge["type"]],
            "rule": rules.get(judge["type"], ""),
            "scale": SCALES[judge["scale"]],
            "reads": ", ".join(label for key, label in READS.items() if key in judge["reads"]),
            "appliesTo": APPLIES_TO[judge["appliesTo"]],
            "channels": CHANNELS[judge["channels"]],
            "gate": (
                "A release is blocked when fewer than "
                f"{judge['gateThreshold']}% of conversations pass."
                if judge["gate"]
                else "Advisory. It never blocks a release."
            ),
        }

    def _link(self) -> str:
        return str(self.router.url.query_parameters.get("judge", ""))

    def _clear(self) -> None:
        self.selected, self.version, self.saved, self.unknown_link = "", 0, {}, False

    async def _read_rows(self, service: EvaluationService, actor: Actor) -> None:
        global _last_read
        rows = [
            {"id": item.id, "typeLabel": TYPES[item.summary["type"]]}
            | {key: item.summary[key] for key in ("name", "type", "scale", "gate")}
            for item in await service.items(actor, "judge")
        ]
        self.rows = sorted(rows, key=lambda row: (row["name"].casefold(), row["id"]))
        _last_read = len(rows)
        self.count = str(_last_read)

    async def _read_judge(self, service: EvaluationService, actor: Actor, item_id: str) -> None:
        found = await service.read(actor, "judge", item_id)
        self.selected, self.version = item_id, found.info.version
        self.saved = found.content

    @rx.event
    async def load(self) -> AsyncIterator[None]:
        """Read the list and the judge in the address, or the first one without a link."""
        self.status, self.error = "loading", ""
        yield
        try:
            state = _app_state()
            actor = _actor(state, self.router.session, mutation=False)
            self.can_edit = actor.editor
            service = _service(state)
            if service is None:
                self._clear()
                self.rows, self.status = [], "missing"
                return
            async with asyncio.timeout(SECONDS):
                await self._read_rows(service, actor)
                known = [row["id"] for row in self.rows]
                link = self._link()
                wanted = link or (known[0] if known else "")
                self._clear()
                if wanted in known:
                    await self._read_judge(service, actor, wanted)
                else:
                    self.unknown_link = bool(link)
            self.status = "ready"
        except Exception as error:
            self._clear()
            if not isinstance(error, TimeoutError):
                self.rows = []
            self.status, self.error = "failed", _read_failure(error)

    @rx.event
    def select(self, item_id: str) -> Any:
        # The address decides what is shown, so a click and a link take the same path.
        return rx.redirect(f"/judges?judge={item_id}", replace=True)
