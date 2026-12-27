"""The form of a test case, shared by every page that adds one to a dataset.

The person and their roles come from the session on every event, so a role that ends stops
working at once. Names and case text never reach a log.
"""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

import reflex as rx
from fastapi import FastAPI, Request
from reflex_base.registry import RegistrationContext

from management_app.models.evaluation import EvaluationRefused, Problem, RefusalCode
from management_app.observability import Telemetry
from management_app.services.evaluation import Actor, EvaluationService, actor_for
from management_app.state.datasets_audio import UNUSABLE
from management_app.state.overview import OverviewServices

Document = dict[str, Any]
MAX_SUGGESTIONS = 50
CHANNELS = {"voice": "Voice", "text": "Text", "both": "Voice and text"}
UNCLEAR = (
    "It's unclear whether this was saved. Try again: the same change is never saved twice. "
    "Until then the text can't be changed."
)
REFUSALS: dict[RefusalCode, str] = {
    "forbidden": "You can't change datasets any more. Ask an administrator for access.",
    "not_found": "This dataset doesn't exist any more. Choose another one.",
    "archived": "This dataset was archived in the meantime. Choose another one.",
    "limit_reached": "There is no room for another dataset. Ask an administrator to make room.",
    "audit_pending": "An earlier change to this dataset is still being recorded. "
    "Try again in a moment.",
}
CASE_FIELDS = {
    "name": "name",
    "scenario": "scenario",
    "channel": "channel",
    "turns": "turns",
    "expectedOutcome": "outcome",
    "expectedAgent": "agent",
}
LIMITS = {
    "name": "128 characters",
    "scenario": "200 characters",
    "turns": "50 turns of 4,096 bytes each",
    "outcome": "1,000 characters",
}


def _reason(field: str, code: str, turn: str = "") -> str:
    if turn:
        return f"Turn {int(turn) + 1}: {_reason(field, code)}"
    if code in ("missing", "too_short"):
        return "Fill this in."
    if code == "too_long" and field in LIMITS:
        return f"Use at most {LIMITS[field]}."
    if field == "clip":
        return UNUSABLE
    if code == "secret":
        return "This looks like a password or key. Use made-up text."
    return "This value isn't allowed."


def explain(
    problems: Sequence[Problem], fields: Mapping[str, str], prefix: str = ""
) -> tuple[dict[str, str], str]:
    """The reason at each field below the prefix, and the notice for all other problems."""
    found: dict[str, str] = {}
    notice = ""
    for path, code in problems:
        key, _, rest = path.removeprefix(prefix).partition(".")
        if path.startswith(prefix) and key in fields:
            found.setdefault(fields[key], _reason(fields[key], code, rest))
        elif (path, code) == ("cases", "too_long"):
            notice = "Nothing was saved. A dataset holds at most 200 cases and 1 MB."
        else:
            notice = "Nothing was saved. Another case has a value that isn't allowed."
    return found, notice


def spellings(scenarios: Mapping[str, Sequence[str]]) -> dict[str, str]:
    """The shown spelling of each scenario: the most common one, else the first in the alphabet."""
    found: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for names in scenarios.values():
        for name in names:
            found[name.casefold()][name] += 1
    return {key: min(names, key=lambda name: (-names[name], name)) for key, names in found.items()}


class CaseForm(rx.State, mixin=True):
    form: dict[str, str] = {}
    edits: dict[str, int] = {}
    problems: dict[str, str] = {}
    agents: list[str] = []
    unclear: bool = False
    # The shown spelling of each scenario, by its name in lower case.
    _known_scenarios: dict[str, str] = {}

    def _app(self) -> Any:
        api = RegistrationContext.ensure_context().app.api_transformer
        if not isinstance(api, FastAPI):
            raise RuntimeError("datasets_unavailable")
        return api.state

    def _services(self) -> OverviewServices:
        services = getattr(self._app(), "overview_services", None)
        if not isinstance(services, OverviewServices):
            raise RuntimeError("datasets_unavailable")
        return services

    def _actor(self, *, mutation: bool = False) -> Actor:
        services, session = self._services(), self.router.session
        identity = services.guard.identity
        headers = services.guard.request_headers(
            session.session_id, session.client_token, mutation=mutation
        )
        request = Request(
            {
                "type": "http",
                "headers": [
                    (name.lower().encode("ascii"), value.encode("ascii"))
                    for name, value in headers.items()
                ],
            }
        )
        principal = identity.browser_session(request, mutation=mutation).principal
        actor = actor_for(principal, identity.policy.manager_role, services.test_role)
        if not (actor.editor or actor.tester):
            raise EvaluationRefused("forbidden")
        return actor

    def _evaluation(self) -> EvaluationService | None:
        service = getattr(self._app(), "evaluation", None)
        return service if isinstance(service, EvaluationService) else None

    async def _agent_choices(self, expected: set[str]) -> tuple[list[str], set[str]] | None:
        """The agents of the live revision and the expected ones it lacks; None if unreadable."""
        session = self.router.session
        try:
            return await self._services().dataset_agents(
                session.session_id, session.client_token, expected
            )
        except RuntimeError, TimeoutError:
            telemetry = getattr(self._app(), "telemetry", None)
            if isinstance(telemetry, Telemetry):
                telemetry.event("configuration", "failure")
            return None

    async def _read_agents(self, expected: set[str]) -> set[str] | None:
        """The expected agents that aren't in the live revision; None if it can't be read."""
        found = await self._agent_choices(expected)
        if found is None:
            return None
        self.agents, missing = found
        return missing

    @rx.var
    def scenario_suggestions(self) -> list[str]:
        """The known scenarios that contain the text typed in the case form."""
        if "scenario" not in self.form:
            return []
        typed = self.form["scenario"].strip().casefold()
        known = sorted(self._known_scenarios.items())
        return [name for key, name in known if typed in key][:MAX_SUGGESTIONS]

    def _known_scenario(self, typed: str) -> str:
        """The shown spelling of a known scenario, else the typed text."""
        return self._known_scenarios.get(typed.strip().casefold(), typed)

    @rx.event
    def fill_in(self, field: str, value: str, edit_id: int = 0, reset_id: int = 0) -> None:
        if self.unclear or field not in self.edits:
            return
        if field == "agent" and value not in ("", *self.agents):
            return
        self.form = self.form | {field: value}
        self.edits = self.edits | {field: edit_id}

    def _case(self) -> Document:
        """The case that the form holds."""
        case: Document = {key: self.form[field] for key, field in CASE_FIELDS.items()}
        case["scenario"] = self._known_scenario(case["scenario"])
        turns = [line.strip() for line in self.form["turns"].split("\n") if line.strip()]
        return case | {"turns": turns, "expectedAgent": self.form["agent"] or None}

    def _case_reason(self, path: str, code: str) -> str:
        """What the case form says about this path of a case."""
        key, _, turn = path.partition(".")
        return _reason(CASE_FIELDS[key], code, turn)
