"""Datasets page state: made-up test cases, read through the evaluation service.

The person and their roles come from the session on every event, so a role that ends stops
working at once. Names and case text never reach a log.
"""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import reflex as rx
from fastapi import FastAPI, HTTPException, Request
from reflex_base.registry import RegistrationContext

from management_app.models.evaluation import EvaluationRefused
from management_app.services.evaluation import Actor, EvaluationService, FullVersion, actor_for
from management_app.state.overview import OverviewServices

Document = dict[str, Any]
ALL = "all"
SOURCES = {"synthetic": "Synthetic", "simulated_callers": "Simulated callers", "chats": "Chats"}
USES = {"quality_gate": "Quality gate", "judges": "Judges", "exploratory": "Exploratory"}
CHANNELS = {"voice": "Voice", "text": "Text", "both": "Voice and text"}
READ_SECONDS = 2
NO_ACCESS = "You can't read datasets any more. Sign in again, or ask an administrator for access."

# The number that the navigation shows: the last one this app instance read.
_last_count: int | None = None


def dataset_count() -> int | None:
    return _last_count


def _counted(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


class DatasetsState(rx.State):
    available: bool = True
    loading: bool = True
    error: str = ""
    source: str = ALL
    rows: list[Document] = []
    total: str = ""
    count: int = -1
    unknown_link: bool = False
    selected: str = ""
    details: Document = {}
    detail_loading: bool = False
    detail_error: str = ""
    read_only: bool = True
    agents: list[str] = []
    _items: list[Document] = []
    # None until the live revision was read, so that the page never claims an agent is gone.
    _live_agents: list[str] | None = None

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

    def _actor(self) -> Actor:
        services, session = self._services(), self.router.session
        identity = services.guard.identity
        headers = services.guard.request_headers(
            session.session_id, session.client_token, mutation=False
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
        principal = identity.browser_session(request, mutation=False).principal
        actor = actor_for(principal, identity.policy.manager_role, services.test_role)
        if not (actor.editor or actor.tester):
            raise EvaluationRefused("forbidden")
        return actor

    def _evaluation(self) -> EvaluationService | None:
        service = getattr(self._app(), "evaluation", None)
        return service if isinstance(service, EvaluationService) else None

    def _clear(self) -> None:
        self.rows, self.total, self._items = [], "", []
        self.selected, self.details, self.detail_error = "", {}, ""
        self.agents, self._live_agents, self.read_only = [], None, True
        self.unknown_link = self.loading = self.detail_loading = False

    def _refused(self, error: Exception) -> bool:
        """Clear the page if the person may not read any more."""
        refused = isinstance(error, HTTPException) or (
            isinstance(error, EvaluationRefused) and error.code == "forbidden"
        )
        if refused:
            self._clear()
            self.error = NO_ACCESS
        return refused

    @rx.event
    async def load(self) -> AsyncIterator[Any]:
        self._clear()
        self.available, self.error, self.source, self.loading = True, "", ALL, True
        yield
        try:
            await self._read_list()
        except Exception as error:
            if not self._refused(error):
                self.error = "Datasets can't be read right now."
        finally:
            self.loading = False
        if self.error or not self.available:
            return
        linked = self.router.url.query_parameters.get("dataset", "")
        self.unknown_link = linked != "" and not self._listed(linked)
        self.selected = "" if self.unknown_link else linked
        if not self.unknown_link:
            self._keep_or_move_selection()
        yield [DatasetsState.load_details, DatasetsState.load_agents]

    async def _read_list(self) -> None:
        global _last_count
        actor, service = self._actor(), self._evaluation()
        if service is None:
            self.available = False
            return
        found = await service.items(actor, "dataset")
        self._items = [
            {
                "id": item.id,
                "name": item.summary["name"],
                "source": item.summary["source"],
                "sourceLabel": SOURCES[item.summary["source"]],
                "cases": item.cases,
                "version": item.version,
                "use": USES[item.summary["intendedUse"]],
                "changedAt": item.changed_at.isoformat(),
            }
            for item in found
        ]
        _last_count = self.count = len(found)
        self._show_rows()

    def _show_rows(self) -> None:
        self.rows = [row for row in self._items if self.source in (ALL, row["source"])]
        cases = sum(row["cases"] for row in self.rows)
        self.total = f"{_counted(len(self.rows), 'dataset')} · {_counted(cases, 'case')}"

    def _listed(self, item_id: str) -> bool:
        return any(row["id"] == item_id for row in self.rows)

    def _keep_or_move_selection(self) -> None:
        if not self._listed(self.selected):
            self.selected = self.rows[0]["id"] if self.rows else ""

    @rx.event
    def choose_source(self, source: str) -> Any:
        if source != ALL and source not in SOURCES:
            return None
        self.source = source
        self._show_rows()
        before = self.selected
        self._keep_or_move_selection()
        return None if self.selected == before else self._open_selected()

    @rx.event
    def select(self, item_id: str) -> Any:
        if not self._listed(item_id):
            return None
        self.selected = item_id
        return self._open_selected()

    def _open_selected(self) -> Any:
        self.unknown_link = False
        self.details, self.detail_loading = {}, self.selected != ""
        return DatasetsState.load_details

    # One client's events run in order, and this reads the current selection when it starts.
    @rx.event
    async def load_details(self) -> AsyncIterator[None]:
        self.details, self.detail_error = {}, ""
        self.detail_loading = self.selected != ""
        yield
        try:
            actor, service = self._actor(), self._evaluation()
            if self.selected and service is not None:
                self._show(actor, await service.read(actor, "dataset", self.selected))
        except Exception as error:
            if not self._refused(error):
                self.detail_error = "This dataset can't be read right now."
        finally:
            self.detail_loading = False

    def _show(self, actor: Actor, found: FullVersion) -> None:
        content = found.content
        self.read_only = not actor.editor
        self.details = {
            "name": content["name"],
            "source": SOURCES[content["source"]],
            "use": USES[content["intendedUse"]],
            "version": found.info.version,
            "cases": [
                case
                | {
                    "key": str(index),
                    "channel": CHANNELS[case["channel"]],
                    "turnCount": _counted(len(case["turns"]), "turn"),
                    "expectedAgent": case["expectedAgent"] or "",
                    "agentMissing": False,
                }
                for index, case in enumerate(content["cases"])
            ],
        }
        self._note_missing_agents()

    def _note_missing_agents(self) -> None:
        live = self._live_agents
        if live is None or not self.details:
            return
        cases = [
            case | {"agentMissing": case["expectedAgent"] not in ("", *live)}
            for case in self.details["cases"]
        ]
        self.details = self.details | {"cases": cases}

    @rx.event
    async def load_agents(self) -> None:
        """Read the agents of the live revision; without them the page works as before."""
        self.agents, self._live_agents = [], None
        try:
            actor = self._actor()
            async with asyncio.timeout(READ_SECONDS):
                publication = await self._services().read_active()
            if publication is not None:
                self._live_agents = [agent["name"] for agent in publication[0]["agents"]]
                self.agents = self._live_agents if actor.editor else []
        except Exception as error:
            self._refused(error)
        self._note_missing_agents()
